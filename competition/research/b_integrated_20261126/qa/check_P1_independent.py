"""Independent real-prefix P1 replay and numerical/reference checks only."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib,subprocess,time,importlib.util
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'p1_independent_v1';O.mkdir(exist_ok=False)
SRC=S/'src/integrated_q3.py';start=time.perf_counter();inputs={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bd(p):inputs[str(p.relative_to(R))]=sha(p);return p
def js(p):return json.loads(bd(p).read_text(encoding='utf8'))
source_before=sha(bd(SRC));m1=js(Q/'M1.json');assert m1['status']=='PASS'
for x in m1['input_snapshots']:assert sha(bd(R/x['path']))==x['sha256']
frozen=[]
for p,base,count in [(R/'competition/results/b_full10_20261126/delivery_manifest.json',R,462),(R/'competition/research/b_deep5h_20261126/research_manifest.json',R/'competition/research/b_deep5h_20261126',2365)]:
 d=js(p);assert len(d['artifacts'])==count
 for row in d['artifacts']:
  f=base/row['path'];assert sha(f)==row['sha256'];frozen.append((f,row['sha256']))
command=[sys.executable,'-B','-X','utf8',str(SRC),'minimal','--output','minimal_qc_v1']
run=subprocess.run(command,cwd=R,capture_output=True,text=True,encoding='utf8')
(O/'author_entry.stdout.txt').write_text(run.stdout,encoding='utf8');(O/'author_entry.stderr.txt').write_text(run.stderr,encoding='utf8');assert run.returncode==0,run.stderr
out=S/'results/minimal_qc_v1';saved=js(out/'checks.json');choices=js(out/'choices.json')
assert saved['status']=='PASS_AUTHOR_MINIMAL'and saved['rows']==1444 and saved['heats']==4 and saved['max_iter']==20
for name in ['predictions.csv','per_heat_metrics.csv','macro_metrics.csv']:
 a=pd.read_csv(bd(out/name),float_precision='round_trip');b=pd.read_csv(bd(S/'results/minimal_v1'/name),float_precision='round_trip')
 pd.testing.assert_frame_equal(a,b,check_exact=True)
assert choices==js(S/'results/minimal_v1/choices.json')
sys.path.insert(0,str(S/'src'));sp=importlib.util.spec_from_file_location('qa_integrated',SRC);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
d,author_heats=m.read_data(True);actual_x=m.matrices(d)
pars=dict(max_iter=20,learning_rate=.05,max_leaf_nodes=7,min_samples_leaf=50,l2_regularization=1.,early_stopping=False,random_state=20261126)
assert {**m.HGB,'max_iter':20}==pars
# Separate feature construction from raw arrays, without calling either feature bank.
def med5(x):
 return np.stack([np.median(x[np.maximum(np.arange(i-4,i+1),0)],axis=0)for i in range(len(x))])
def em(x,tau):
 x=np.asarray(x,float);a=1-np.exp(-.5/tau);z=np.empty_like(x);z[0]=x[0]
 for i in range(1,len(x)):z[i]=z[i-1]+a*(x[i]-z[i-1])
 return z
raw=[];xb={k:[]for k in ['oxygen','contrasts6','C_brightness5','fusion_brightness6']};truth=[];groups=[];times=[];counters=[]
for row in js(R/'competition/data/derived/B_2026_updated_20261126/index.json'):
 if row['heat']not in ['6B03205','6B03206','6C02057','6C02059']:continue
 p=bd(R/row['path']);assert sha(p)==row['sha256']
 with np.load(p)as z:h={k:z[k].copy()for k in z.files}
 take=h['time_s']<=180
 for k,v in list(h.items()):
  if isinstance(v,np.ndarray)and v.ndim and len(v)==len(take):h[k]=v[take]
 h['heat']=row['heat'];raw.append(h);s=h['intensity'];w=h['wavelength_nm'];t=h['time_s'];C=h['oxygen_m3']
 edges=np.arange(350.,1007.,16.);bins=np.digitize(w,edges)-1
 boxes=med5(np.column_stack([s[:,bins==b].mean(axis=1)for b in range(41)]))
 ell=np.log(np.maximum(boxes.mean(axis=1),1.));b20=em(ell,20)
 brightness=np.column_stack([em(ell,4),b20,em(ell,60),b20-np.maximum.accumulate(b20)]).astype(np.float32)
 local=med5(np.column_stack([s[:,(w>=a)&(w<=b)].mean(axis=1)for a,b in [(763,772),(586,592),(900,1000),(780,800),(600,620),(450,550)]]))
 local=np.log(np.maximum(local,1.));contrast=np.column_stack([local[:,0]-local[:,3],local[:,1]-local[:,4],local[:,2]-local[:,5]])
 contrast=np.column_stack([em(contrast,4),em(contrast,20)]).astype(np.float32)
 before=np.maximum(np.arange(len(t))-20,0);span=t-t[before];q10=np.divide(C-C[before],span,out=np.zeros_like(C),where=span>0)
 c=(C[:,None]/1000).astype(np.float32);proc=np.column_stack([C/1000,q10/10]).astype(np.float32)
 for name,v in dict(oxygen=c,contrasts6=contrast,C_brightness5=np.column_stack([c,brightness]),fusion_brightness6=np.column_stack([brightness,proc])).items():xb[name].append(v)
 truth.append(np.column_stack([h['co2_m3_s'],h['co_m3_s']]));groups.append(np.repeat(h['heat'],len(t)));times.append(t);counters.append(C)
 assert q10[0]==0
 for i in range(1,21):assert abs(q10[i]-(C[i]-C[0])/t[i])<1e-12
x={k:np.concatenate(v)for k,v in xb.items()};y=np.concatenate(truth);g=np.concatenate(groups);t=np.concatenate(times);C=np.concatenate(counters)
assert np.array_equal(g,d['g'])and np.array_equal(y,d['y'])and np.array_equal(t,d['t'])
for k,v in x.items():assert v.dtype==np.float32 and np.array_equal(v,actual_x[k]),k
def metric(y,p,g):return np.array([np.mean([np.sqrt(np.mean((np.maximum(p[g==h,j],0)-y[g==h,j])**2))for h in np.unique(g)])for j in range(2)])
def ownfit(name,a,v):
 p=np.empty((len(v),2))
 for j in range(2):
  model=HistGradientBoostingRegressor(**pars);model.fit(x[name][a],y[a,j],sample_weight=None);p[:,j]=model.predict(x[name][v])
 return p
pred=pd.read_csv(out/'predictions.csv',float_precision='round_trip');assert len(pred)==14440
independent=[];fit_count=0
with threadpool_limits(limits=4):
 for held in np.unique(g):
  train=np.flatnonzero(g!=held);test=np.flatnonzero(g==held);record=next(z for z in choices if z['held']==held)
  oof={k:np.full((len(train),2),np.nan)for k in ['oxygen','C_brightness5','fusion_brightness6']};folds=[]
  for a,v in GroupKFold(3).split(train,groups=g[train]):
   A=train[a];V=train[v];assert not set(g[A])&set(g[V])and held not in g[A]and held not in g[V]
   for name in oof:oof[name][v]=ownfit(name,A,V);fit_count+=2
   folds.append(dict(training_heats=list(np.unique(g[A])),validation_heats=list(np.unique(g[V])),training_rows=len(A),validation_rows=len(V)))
  assert folds==record['inner_folds'];base=metric(y[train],oof['oxygen'],g[train]);np.testing.assert_allclose(base,record['baseline_rmse_CO2_CO'],atol=1e-12,rtol=1e-12)
  trials=[]
  for name in ['C_brightness5','fusion_brightness6']:
   score=metric(y[train],oof[name],g[train]);J=float(np.mean(score/base));old=next(a for a in record['trials']if a['model']==name)
   np.testing.assert_allclose(score,old['rmse_CO2_CO'],rtol=1e-12,atol=1e-12);assert abs(J-old['J'])<1e-12
   trials.append((name,J,x[name].shape[1]))
  best=min(z[1]for z in trials);chosen=min([z for z in trials if z[1]<=best+1e-12],key=lambda z:(z[2],z[0]))[0];assert chosen==record['selected']
  diffs=[]
  for name in x:
   expected=ownfit(name,train,test);fit_count+=2
   for j,gas in enumerate(['CO2','CO']):
    rows=pred[(pred.heat==held)&(pred.model==name)&(pred.gas==gas)].sort_values('target_time_s');assert len(rows)==361
    assert np.array_equal(rows.target_time_s,t[test])and np.array_equal(rows.truth,y[test,j])and np.array_equal(rows.origin_C_m3,C[test])
    diffs.append(float(np.max(abs(rows.prediction_raw.to_numpy()-expected[:,j]))));assert diffs[-1]<1e-10
    assert np.array_equal(rows.prediction,np.maximum(rows.prediction_raw,0))
   for gas in ['CO2','CO']:
    a=pred[(pred.heat==held)&(pred.model==chosen)&(pred.gas==gas)].prediction_raw.to_numpy();b=pred[(pred.heat==held)&(pred.model=='selected_fusion')&(pred.gas==gas)].prediction_raw.to_numpy();assert np.array_equal(a,b)
  independent.append(dict(held=held,selected=chosen,maximum_fixed_prediction_difference=max(diffs),trials=trials))
 # A second held heat, with wholly replaced labels, through the same actual function.
 held=np.unique(g)[-1];mask=d['g']==held;changed={**d,'y':d['y'].copy()};changed['y'][mask]=5000-17*d['y'][mask]
 a,ra=m.outer_fold(d,actual_x,held,{'max_iter':20});b,rb=m.outer_fold(changed,actual_x,held,{'max_iter':20});assert ra==rb
 assert all(np.array_equal(a[k],b[k])for k in a)
# Direct first-frame and early-window prefixes, without future records.
prefix_checks=[]
for h in author_heats:
 full=m.features(h)
 for cut in [0,1,19,20,100]:
  prefix=m.truncate(h,np.arange(len(h['time_s']))<=cut);z=m.features(prefix)
  altered={k:v.copy()if isinstance(v,np.ndarray)else v for k,v in h.items()};altered['intensity'][cut+1:]+=100000;altered['oxygen_m3'][cut+1:]+=10000
  zz=m.features(altered)
  for k in full:assert np.array_equal(full[k][:cut+1],z[k])and np.array_equal(full[k][:cut+1],zz[k][:cut+1])
  prefix_checks.append(dict(heat=h['heat'],last_time_s=float(h['time_s'][cut]),difference=0))
# Isolated function probes are QA fixtures, not competition data or model evidence.
origfit=m.fit;origmetric=m.macro_rmse;toy={'g':np.array(['A','A','B','B','B','C','C','C','C']),'y':np.zeros((9,2))};toy_x={k:np.zeros((9,n))for k,n in [('oxygen',1),('C_brightness5',5),('fusion_brightness6',6)]};ties=[]
try:
 m.fit=lambda a,y,v,c:np.full((len(v),2),a.shape[1],float)
 for gap,want in [(0.,'C_brightness5'),(.5e-12,'C_brightness5'),(2e-12,'fusion_brightness6')]:
  m.macro_rmse=lambda y,p,g,gap=gap:np.repeat(1.+gap if p[0,0]==5 else 1.,2)
  chosen,r=m.select(toy,toy_x,np.ones(9,bool),{});assert chosen==want;ties.append(dict(J5_minus_J6=gap,selected=chosen))
finally:m.fit=origfit;m.macro_rmse=origmetric
assert m.ratios([0,2],[0,0])==[0.,float('inf')]
toy_y=np.array([[1.,2.],[3.,5.],[4.,7.]]);toy_p=np.array([[-2.,1.],[2.,-4.],[5.,6.]]);toy_g=np.array(['A','B','B'])
np.testing.assert_allclose(m.macro_rmse(toy_y,toy_p,toy_g),metric(toy_y,toy_p,toy_g),rtol=0,atol=1e-15)
# Check saved metrics independently on every actual prediction group.
rows=[];keys=['study','protocol','model','horizon_s','heat','gas']
for ident,z in pred.groupby(keys):
 z=z.sort_values('target_time_s');yy=z.truth.to_numpy();pp=z.prediction.to_numpy();e=pp-yy;var=float(np.sum((yy-yy.mean())**2));dt=np.diff(z.target_time_s)
 ov=float(np.sum((yy[1:]+yy[:-1])*dt/2));pv=float(np.sum((pp[1:]+pp[:-1])*dt/2))
 for ev in ['full','quality_masked']:rows.append(dict(zip(keys,ident))|dict(evaluation=ev,n=len(z),rmse=float(np.sqrt(np.mean(e*e))),mae=float(abs(e).mean()),r2=1-float(e@e)/var,observed_volume_m3=ov,predicted_volume_m3=pv,absolute_relative_volume_error=abs(pv-ov)/ov))
scores=pd.DataFrame(rows);expected=pd.read_csv(out/'per_heat_metrics.csv');sort=keys+['evaluation']
pd.testing.assert_frame_equal(scores.sort_values(sort).reset_index(drop=True)[expected.columns],expected.sort_values(sort).reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-10)
scores.to_csv(O/'per_heat_metrics_recomputed.csv',index=False)
macro=scores.groupby(['study','protocol','model','horizon_s','evaluation','gas'],as_index=False).agg(rmse=('rmse','mean'),mae=('mae','mean'),r2=('r2','mean'),worst_rmse=('rmse','max'),volume_error=('absolute_relative_volume_error','mean'),heats=('heat','nunique'),n=('n','sum'))
savedmacro=pd.read_csv(out/'macro_metrics.csv');sort=['study','protocol','model','horizon_s','evaluation','gas'];pd.testing.assert_frame_equal(macro.sort_values(sort).reset_index(drop=True)[savedmacro.columns],savedmacro.sort_values(sort).reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-10)
assert sha(SRC)==source_before
for p,h in frozen:assert sha(p)==h,str(p)
result=dict(status='PASS_INDEPENDENT_MINIMAL',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start,
 command=command,actual_exit_code=run.returncode,source_sha256=source_before,rows=1444,heats=4,prediction_rows=14440,
 independent_single_gas_fits=fit_count,max_iter=20,independent_raw_feature_matrices='Allfourbanks exactlyfloat32equal',
 independent_outer_inner_replays=independent,additional_held_label_mutation=held,causal_prefix_checks=prefix_checks,
 synthetic_QA_only_tie_probes=ties,synthetic_QA_only_clipping_and_zero_denominator_probes='PASS',
 per_heat_metric_rows=len(scores),macro_metric_rows=len(macro),old_frozen_artifacts_checked_before_and_after=len(frozen),
 full_mode_executed=False,full_mode_static_scope='Sameouter/select/fitfunctionsfixed150budget;sourceonlycommondomainsv>=60;alltenCVthenfit;oldfullH0replayassertionsandfinalmodelserializationcheckedread-only',
 inputs=[dict(path=k,sha256=v)for k,v in inputs.items()])
(O/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False,indent=2))
