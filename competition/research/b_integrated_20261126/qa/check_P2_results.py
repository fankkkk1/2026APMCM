"""Independent full-budget fits, keys/metrics, final bundle and summary checks."""
from pathlib import Path
from datetime import datetime,timezone
import ast,sys,json,hashlib,time,importlib.util
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'p2_result_v1';F=S/'results/full_v1';CQC=S/'results/full_qc_v1';D=R/'competition/research/b_deep5h_20261126'
start=time.perf_counter();inputs={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bd(p):inputs[str(p.relative_to(R))]=sha(p);return p
def js(p):return json.loads(bd(p).read_text(encoding='utf8'))
def rd(p):return pd.read_csv(bd(p),float_precision='round_trip')
assert js(O/'author_entry_checks.json')['status']=='PASS_FULL_ENTRY_REPLAY'
gate=js(Q/'P1.json');assert gate['status']=='PASS'
for row in gate['source_snapshots']+gate['inherited_source_snapshots']:assert sha(bd(R/row['path']))==row['sha256']
run=js(F/'run.json');assert run['status']=='complete'and run['source_sha256']==sha(S/'src/integrated_q3.py')
for f in F.iterdir():
 if f.is_file():bd(f)
for name in ['predictions.csv','per_heat_metrics.csv','macro_metrics.csv']:
 a=rd(F/name);b=rd(CQC/name);pd.testing.assert_frame_equal(a,b,check_exact=True)
choices=js(F/'choices.json');assert choices==js(CQC/'choices.json')and len(choices)==13
sys.path.insert(0,str(S/'src'));spec=importlib.util.spec_from_file_location('qa_full_integrated',S/'src/integrated_q3.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
# Reuse only our independent raw-feature definitions, not author model functions.
qa_src=bd(Q/'check_P1_independent.py');tree=ast.parse(qa_src.read_text(encoding='utf8'))
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in ['med5','em','metric']]
assert len(nodes)==3;exec(compile(ast.Module(body=nodes,type_ignores=[]),str(qa_src),'exec'),globals())
heats=[];parts={k:[]for k in ['oxygen','contrasts6','C_brightness5','fusion_brightness6']};ys=[];gs=[];ts=[];Cs=[];keeps=[];early=[];onsets=[]
for row in js(R/'competition/data/derived/B_2026_updated_20261126/index.json'):
 p=bd(R/row['path']);assert sha(p)==row['sha256']
 with np.load(p)as z:h={k:z[k].copy()for k in z.files}
 h['heat']=row['heat'];heats.append(h);s=h['intensity'];w=h['wavelength_nm'];t=h['time_s'];C=h['oxygen_m3'];N=len(t)
 bins=np.digitize(w,np.arange(350.,1007.,16.))-1
 boxes=med5(np.column_stack([s[:,bins==b].mean(axis=1)for b in range(41)]));ell=np.log(np.maximum(boxes.mean(axis=1),1.));b20=em(ell,20)
 light=np.column_stack([em(ell,4),b20,em(ell,60),b20-np.maximum.accumulate(b20)]).astype(np.float32)
 local=med5(np.column_stack([s[:,(w>=a)&(w<=b)].mean(axis=1)for a,b in [(763,772),(586,592),(900,1000),(780,800),(600,620),(450,550)]]));local=np.log(np.maximum(local,1.))
 z=np.column_stack([local[:,0]-local[:,3],local[:,1]-local[:,4],local[:,2]-local[:,5]])
 contrast=np.column_stack([em(z,4),em(z,20)]).astype(np.float32)
 before=np.maximum(np.arange(N)-20,0);span=t-t[before];q=np.divide(C-C[before],span,out=np.zeros_like(C),where=span>0)
 c=(C[:,None]/1000).astype(np.float32);proc=np.column_stack([C/1000,q/10]).astype(np.float32)
 banks=dict(oxygen=c,contrasts6=contrast,C_brightness5=np.column_stack([c,light]),fusion_brightness6=np.column_stack([light,proc]))
 authored=m.features(h);ad=dict(C=C,x93=authored['optical93'],proc16=authored['fusion93_process16'][:,93:]);actual=m.matrices(ad)
 for name,v in banks.items():assert np.array_equal(v,actual[name]);parts[name].append(v)
 ys.append(np.column_stack([h['co2_m3_s'],h['co_m3_s']]));gs.append(np.repeat(h['heat'],N));ts.append(t);Cs.append(C)
 cutoff={'6C02057':376.,'6C02059':717.5}.get(h['heat'],float('inf'));keeps.append(t<cutoff)
 use=t<=10;early.append(float(np.linalg.lstsq(np.column_stack([np.ones(use.sum()),t[use]]),C[use],rcond=None)[0][1]));onsets.append(float(t[np.flatnonzero(h['co2_m3_s']>=1)[0]]))
x={k:np.concatenate(v)for k,v in parts.items()};y=np.concatenate(ys);g=np.concatenate(gs);t=np.concatenate(ts);C=np.concatenate(Cs);keep=np.concatenate(keeps)
assert len(t)==13589 and keep.sum()==13446
pars=dict(max_iter=150,learning_rate=.05,max_leaf_nodes=7,min_samples_leaf=50,l2_regularization=1.,early_stopping=False,random_state=20261126);assert pars==run['config']
fit_count=0;maximum_fit_difference=0.;selection_checks=[];prediction_frames=[];final_models={}
def predict(name,a,v,retain=False):
 global fit_count
 p=np.empty((len(v),2));models=[]
 for j in range(2):
  model=HistGradientBoostingRegressor(**pars);model.fit(x[name][a],y[a,j],sample_weight=None);p[:,j]=model.predict(x[name][v]);models.append(model);fit_count+=1
 return (p,models)if retain else p
def select(indices,record):
 oof={name:np.full((len(indices),2),np.nan)for name in ['oxygen','C_brightness5','fusion_brightness6']};folds=[]
 for a,v in GroupKFold(3).split(indices,groups=g[indices]):
  A=indices[a];V=indices[v];assert not set(g[A])&set(g[V])
  for name in oof:oof[name][v]=predict(name,A,V)
  folds.append(dict(training_heats=list(np.unique(g[A])),validation_heats=list(np.unique(g[V])),training_rows=len(A),validation_rows=len(V)))
 assert folds==record['inner_folds']and list(np.unique(g[indices]))==record['source_heats']and len(indices)==record['source_rows']
 base=metric(y[indices],oof['oxygen'],g[indices]);np.testing.assert_allclose(base,record['baseline_rmse_CO2_CO'],rtol=1e-12,atol=1e-12);assert np.all(base>0)
 trials=[]
 for name in ['C_brightness5','fusion_brightness6']:
  loss=metric(y[indices],oof[name],g[indices]);relative=loss/base;J=float(relative.mean());old=next(v for v in record['trials']if v['model']==name)
  np.testing.assert_allclose(loss,old['rmse_CO2_CO'],rtol=1e-12,atol=1e-12);np.testing.assert_allclose(relative,old['relative_CO2_CO'],rtol=1e-12,atol=1e-12);assert abs(J-old['J'])<1e-12
  trials.append((name,J,x[name].shape[1]))
 low=min(v[1]for v in trials);choice=min([v for v in trials if v[1]<=low+1e-12],key=lambda v:(v[2],v[0]))[0];assert choice==record['selected']
 selection_checks.append(dict(protocol=record['protocol'],held=record.get('held'),selected=choice,independent_trials=trials,inner_groups=folds))
 return choice
def add(protocol,name,indices,p):
 for j,gas in enumerate(['CO2','CO']):prediction_frames.append(pd.DataFrame(dict(protocol=protocol,model=name,heat=g[indices],gas=gas,target_time_s=t[indices],truth=y[indices,j],origin_time_s=t[indices],origin_C_m3=C[indices],prediction_raw=p[:,j],prediction=np.maximum(p[:,j],0),quality_keep=keep[indices])))
with threadpool_limits(limits=4):
 for held in np.unique(g):
  train=np.flatnonzero(g!=held);test=np.flatnonzero(g==held);record=next(r for r in choices if r['protocol']=='full_H0'and r['held']==held);choice=select(train,record)
  for name in x:
   p=predict(name,train,test);add('full_H0',name,test,p)
   if name==choice:add('full_H0','selected_fusion',test,p.copy())
 for source,target in [('6B','6C'),('6C','6B')]:
  train=np.flatnonzero(np.char.startswith(g,source)&(t>=60));test=np.flatnonzero(np.char.startswith(g,target)&(t>=60));protocol=source+'_to_'+target
  record=next(r for r in choices if r['protocol']==protocol);assert not set(g[train])&set(g[test])and set(record['target_heats'])==set(g[test]);choice=select(train,record)
  for name in x:
   p=predict(name,train,test);add(protocol,name,test,p)
   if name==choice:add(protocol,'selected_fusion',test,p.copy())
 allrows=np.arange(len(t));record=next(r for r in choices if r['protocol']=='all_ten_for_new_heat');final=select(allrows,record)
 bundle=joblib.load(bd(F/'new_heat_models.joblib'));qc_bundle=joblib.load(bd(CQC/'new_heat_models.joblib'))
 assert final==bundle['selected_fusion']==qc_bundle['selected_fusion']==run['chosen_for_new_heat']
 assert bundle['selection']=={k:v for k,v in record.items()if k!='protocol'}
 assert set(bundle['models'])==set(qc_bundle['models'])=={'oxygen','contrasts6',final}
 assert bundle['gas_order']==['CO2','CO']and bundle['parameters']==pars and bundle['H_s']==0
 bundle_differences=[]
 for name in ['oxygen','contrasts6',final]:
  p,models=predict(name,allrows,allrows,True);final_models[name]=models
  for j in range(2):
   authored=bundle['models'][name][j].predict(x[name]);replayed=qc_bundle['models'][name][j].predict(x[name]);err=float(np.max(abs(p[:,j]-authored)));assert err==0 and np.array_equal(authored,replayed)
   bundle_differences.append(dict(model=name,gas=['CO2','CO'][j],max_difference=err))
# No training accuracy is computed or reported for the final all-data fits.
new=pd.concat(prediction_frames,ignore_index=True);saved=rd(F/'predictions.csv');keys=['protocol','model','heat','gas','target_time_s']
assert len(new)==len(saved)==259780 and not saved.duplicated(keys).any()
a=new.sort_values(keys).reset_index(drop=True);b=saved.sort_values(keys).reset_index(drop=True)
pd.testing.assert_frame_equal(a,b[new.columns],check_dtype=False,check_exact=False,rtol=0,atol=1e-10)
maximum_fit_difference=float(np.max(abs(a.prediction_raw-b.prediction_raw)));assert maximum_fit_difference==0
rows=[]
for ident,z in saved.groupby(['study','protocol','model','horizon_s','heat','gas']):
 for ev,mask in [('full',np.ones(len(z),bool)),('quality_masked',z.quality_keep.to_numpy(bool))]:
  v=z.loc[mask].sort_values('target_time_s');yy=v.truth.to_numpy();pp=v.prediction.to_numpy();e=pp-yy;dt=np.diff(v.target_time_s);valid=abs(dt-.5)<1e-9
  ov=float(np.sum((yy[1:]+yy[:-1])[valid]*dt[valid]/2));pv=float(np.sum((pp[1:]+pp[:-1])[valid]*dt[valid]/2));sst=float(np.sum((yy-yy.mean())**2))
  rows.append(dict(zip(['study','protocol','model','horizon_s','heat','gas'],ident))|dict(evaluation=ev,n=len(v),rmse=float(np.sqrt(np.mean(e*e))),mae=float(abs(e).mean()),r2=1-float(e@e)/sst,observed_volume_m3=ov,predicted_volume_m3=pv,absolute_relative_volume_error=abs(pv-ov)/ov))
scores=pd.DataFrame(rows);scorekeys=['study','protocol','model','horizon_s','heat','gas','evaluation'];expected=rd(F/'per_heat_metrics.csv')
pd.testing.assert_frame_equal(scores.sort_values(scorekeys).reset_index(drop=True)[expected.columns],expected.sort_values(scorekeys).reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-9)
macro=scores.groupby(['study','protocol','model','horizon_s','evaluation','gas'],as_index=False).agg(rmse=('rmse','mean'),mae=('mae','mean'),r2=('r2','mean'),worst_rmse=('rmse','max'),volume_error=('absolute_relative_volume_error','mean'),heats=('heat','nunique'),n=('n','sum'))
mk=['study','protocol','model','horizon_s','evaluation','gas'];expected=rd(F/'macro_metrics.csv')
pd.testing.assert_frame_equal(macro.sort_values(mk).reset_index(drop=True)[expected.columns],expected.sort_values(mk).reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-9)
scores.to_csv(O/'per_heat_recomputed.csv',index=False);macro.to_csv(O/'macro_recomputed.csv',index=False)
# Independently join saved old anchors; every declared key must be represented.
wanted=['oxygen','contrasts6','fusion_brightness6'];oldpath=bd(D/'results/ablation_v1/predictions.csv');oldparts=[]
for chunk in pd.read_csv(oldpath,chunksize=100000,float_precision='round_trip'):
 take=(chunk.protocol=='full_H0')&chunk.model.isin(wanted)
 if take.any():oldparts.append(chunk.loc[take])
old=pd.concat(oldparts,ignore_index=True)
compare=saved[(saved.protocol=='full_H0')&saved.model.isin(wanted)].merge(old,on=keys,how='outer',validate='one_to_one',indicator=True,suffixes=('_new','_old'))
assert len(compare)==81534 and compare._merge.eq('both').all()
for k in ['truth','prediction_raw','prediction']:assert float(np.max(abs(compare[k+'_new']-compare[k+'_old'])))==0
# Summaries use verified fixed sources; they confer no new estimator validation.
summary=S/'results/summary_v1';sr=js(summary/'summary.json');assert sr['status']=='PASS_AUTHOR_SUMMARY'and sr['final_input']==final
for r in sr['inputs']:assert sha(bd(R/r['path']))==r['sha256']
oldmacro=rd(D/'results/ablation_v1/macro_metrics.csv');old95=oldmacro[(oldmacro.protocol=='full_H0')&(oldmacro.model=='fusion95')]
allmacro=pd.concat([rd(F/'macro_metrics.csv'),old95],ignore_index=True)
def checktable(name,df):
 saved=rd(summary/name);pd.testing.assert_frame_equal(saved,df[saved.columns].reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-9)
checktable('all_macro_metrics.csv',allmacro);primary=allmacro[(allmacro.protocol=='full_H0')&(allmacro.evaluation=='full')];checktable('primary_metrics.csv',primary)
pp=rd(F/'per_heat_metrics.csv');pp=pp[(pp.protocol=='full_H0')&(pp.evaluation=='full')];checktable('primary_per_heat.csv',pp)
paired=[]
for gas in ['CO2','CO']:
 z=pp[pp.gas==gas].pivot(index='heat',columns='model',values='rmse')
 for name in ['C_brightness5','fusion_brightness6','selected_fusion','contrasts6']:
  delta=z[name]-z.oxygen;paired.append(dict(gas=gas,model=name,lower_rmse_heats=int((delta<0).sum()),equal_heats=int((delta==0).sum()),higher_rmse_heats=int((delta>0).sum()),mean_paired_rmse_change=float(delta.mean()),worst_paired_rmse_change=float(delta.max())))
checktable('paired_oxygen_comparison.csv',pd.DataFrame(paired));checktable('selected_inputs.csv',pd.DataFrame([dict(protocol=r['protocol'],held=r.get('held','all_sources'),selected=r['selected'])for r in choices]))
corr=rd(R/'competition/results/b_full10_20261126/oxygen_gas_correlations.csv');corr=corr[corr.evaluation=='full'];cr=corr.groupby('variable').agg(pearson_min=('pearson','min'),pearson_max=('pearson','max'),spearman_min=('spearman','min'),spearman_max=('spearman','max')).reset_index();checktable('q2_relationship_ranges.csv',cr)
cont=rd(R/'competition/results/b_full10_20261126/continuous_signals_10heats.csv');totals=cont.loc[cont.groupby('heat').time_s.idxmax()].sort_values('heat')[['heat','time_s','C_m3','G_co2_m3','G_co_m3']].copy();totals['CO_share_of_two_gases']=totals.G_co_m3/(totals.G_co_m3+totals.G_co2_m3);checktable('q2_totals_by_heat.csv',totals)
inv=1/np.array(early);kon=float(inv@onsets/(inv@inv));q=np.array([2.,2.4,3.,4.,5.,6.5,7.2,9.,12.]);checktable('q2_apparent_delay_scenarios.csv',pd.DataFrame(dict(q_early_m3_s=q,tau_apparent_s=kon/q,outside_observed_early_flow_span=(q<min(early))|(q>max(early)))))
integrity=js(summary/'inherited_integrity.json');assert integrity['status']=='PASS'
for mp,base in [(R/'competition/results/b_full10_20261126/delivery_manifest.json',R),(D/'research_manifest.json',D)]:
 for row in js(mp)['artifacts']:assert sha(base/row['path'])==row['sha256']
assert sha(S/'src/integrated_q3.py')==gate['source_snapshots'][0]['sha256']
result=dict(status='PASS_INDEPENDENT_FULL_RESULTS',created_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start,
 direct_full_budget_single_gas_fits=fit_count,prediction_rows=len(saved),per_heat_metric_rows=len(scores),macro_metric_rows=len(macro),
 maximum_direct_prediction_difference=maximum_fit_difference,raw_full_feature_banks='Exactfloat32equalityforalltenheats',
 selection_checks=selection_checks,final_input=final,all_data_model_prediction_differences=bundle_differences,
 old_anchor_prediction_rows=81534,old_anchor_maximum_difference=0.,summary_csv_tables_checked=8,old_frozen_artifacts_unchanged=2827,
 author_entry=js(O/'author_entry_checks.json'),inputs=[dict(path=k,sha256=v)for k,v in inputs.items()],
 limits=['Theall-datafinalmodelswerecomparedbypredictionequalityonly;theirtrainingaccuracywasnotcomputedorreinterpretedasvalidation.',
 'These are developmental low-dimensional results; inheritedQ1/Q2figureswerenotredrawnandfinalintegratedreport/PDFstillrequiresseparatereview.'])
(O/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in result.items()if k not in ['inputs','selection_checks','author_entry']},ensure_ascii=False,indent=2))
