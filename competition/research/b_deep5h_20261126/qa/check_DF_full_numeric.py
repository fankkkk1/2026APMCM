"""Independent completed D/F prediction, support, selection and summary replay."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib,time,gc
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2];R=S/'results';O=Q/'DF_numeric_v1';O.mkdir(exist_ok=False)
sys.path.insert(0,str(S/'src'));import common
start=time.perf_counter();inputs={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bind(p):
 p=Path(p);inputs[str(p.relative_to(ROOT))]=sha(p);return p
def js(p):return json.loads(bind(p).read_text(encoding='utf8'))
def read(p):return pd.read_csv(bind(p),float_precision='round_trip')
def close(a,b,tol=1e-9):
 a=np.asarray(a);b=np.asarray(b);assert a.shape==b.shape,(a.shape,b.shape)
 assert np.allclose(a,b,rtol=1e-10,atol=tol,equal_nan=True),float(np.nanmax(abs(a-b)))
def compare(a,b,keys,label):
 assert set(a.columns)==set(b.columns),label
 aa=a.sort_values(keys).reset_index(drop=True);bb=b.sort_values(keys).reset_index(drop=True)[aa.columns]
 pd.testing.assert_frame_equal(aa,bb,check_dtype=False,check_exact=False,rtol=1e-10,atol=1e-9)

heats={h['heat']:h for h in common.load_heats()};heatnames=set(heats)
for item in js(ROOT/'competition/data/derived/B_2026_updated_20261126/index.json'):assert sha(bind(ROOT/item['path']))==item['sha256']
studies={};allmacro=[];pool=[]
for study in ['clock_hgb_full_v1','time_baseline_v1']:
 folder=R/study;run=js(folder/'run.json');assert run['status']=='complete'
 for path in folder.rglob('*'):
  if path.is_file():bind(path)
 for item in run.get('inputs',[]):assert sha(bind(ROOT/item['path']))==item['sha256']
 df=read(folder/'predictions.csv');ids=[c for c in df if c not in ['heat','gas','target_time_s','origin_time_s','origin_C_m3','truth','prediction_raw','prediction','quality_keep']]
 keys=ids+['heat','gas'];assert not df.duplicated(keys+['target_time_s']).any()
 assert np.isfinite(df[['target_time_s','origin_time_s','origin_C_m3','truth','prediction_raw','prediction']]).all().all()
 assert np.array_equal(df.prediction,np.maximum(df.prediction_raw,0));rows=[]
 for identity,g in df.groupby(keys,sort=True):
  ident=dict(zip(keys,identity));h=heats[ident['heat']];idx=np.rint(g.target_time_s.to_numpy()/.5).astype(int)
  assert np.array_equal(g.target_time_s,h['time_s'][idx])and np.array_equal(g.origin_time_s,g.target_time_s)
  assert np.array_equal(g.origin_C_m3,h['oxygen_m3'][idx]);j=0 if ident['gas']=='CO2' else 1
  assert np.array_equal(g.truth,h['gas'][idx,j]);expectedmask=np.ones(len(g),bool)
  if ident['heat']=='6C02057':expectedmask=g.target_time_s.to_numpy()<376
  if ident['heat']=='6C02059':expectedmask=g.target_time_s.to_numpy()<717.5
  assert np.array_equal(g.quality_keep,expectedmask)
  for evaluation,mask in [('full',np.ones(len(g),bool)),('quality_masked',expectedmask)]:
   z=g.loc[mask].sort_values('target_time_s');y=z.truth.to_numpy();p=z.prediction.to_numpy();t=z.target_time_s.to_numpy();error=p-y
   sse=float(error@error);cent=y-y.mean();sst=float(cent@cent);dt=np.diff(t);valid=dt<=.5000000001
   observed=float(np.sum(dt[valid]*(y[:-1][valid]+y[1:][valid])/2));predicted=float(np.sum(dt[valid]*(p[:-1][valid]+p[1:][valid])/2))
   rows.append(dict(ident,evaluation=evaluation,n=len(y),rmse=np.sqrt(sse/len(y)),mae=float(abs(error).mean()),r2=1-sse/sst,
    observed_volume_m3=observed,predicted_volume_m3=predicted,absolute_relative_volume_error=abs(predicted-observed)/observed))
 per=pd.DataFrame(rows);compare(read(folder/'per_heat_metrics.csv'),per,keys+['evaluation'],study)
 group=ids+['evaluation','gas'];macro=per.groupby(group,as_index=False).agg(rmse=('rmse','mean'),mae=('mae','mean'),r2=('r2','mean'),
  worst_rmse=('rmse','max'),volume_error=('absolute_relative_volume_error','mean'),heats=('heat','nunique'),n=('n','sum'))
 compare(read(folder/'macro_metrics.csv'),macro,group,study+'macro')
 for key,g in per.groupby(group):
  total=int(g.n.sum());pool.append(dict(zip(group,key))|dict(macro_rmse=float(g.rmse.mean()),pooled_rmse=float(np.sqrt(np.sum(g.n*g.rmse**2)/total)),n=total))
 per.to_csv(O/(study+'_per_heat_recomputed.csv'),index=False);allmacro.append(macro)
 studies[study]=dict(df=df,per=per,macro=macro,run=run)
 assert len(df)==(64710 if study=='clock_hgb_full_v1' else 155868)
 assert len(per)==(120 if study=='clock_hgb_full_v1' else 240)

# Independent raw-counter first-arrival inverse and all-candidate support.
def source_times(h,tau,k):
 t=h['time_s'];c=np.maximum.accumulate(h['oxygen_m3']);v=t-tau
 if k==0:return np.where(v>=t[0],v,np.nan)
 z=np.interp(v,t,c,left=np.nan,right=np.nan)-k;out=np.full(len(t),np.nan)
 for i,value in enumerate(z):
  if not np.isfinite(value)or value<c[0]or value>c[-1]:continue
  j=int(np.searchsorted(c,value,side='left'))
  if c[j]==value:out[i]=t[j]
  else:out[i]=t[j-1]+(value-c[j-1])/(c[j]-c[j-1])*(t[j]-t[j-1])
 return out
choices=js(R/'clock_hgb_full_v1/choices.json');support=js(R/'clock_hgb_full_v1/support.json');controls=js(R/'clock_hgb_full_v1/control_ledger.json');timing=js(R/'clock_hgb_full_v1/timing.json')
candidates=[(tau,k)for tau in [0.,10.,20.,30.]for k in [0.,50.,100.,150.,250.,400.]]
assert len(choices)==10 and set(c['held']for c in choices)==heatnames and len(controls)==10
assert js(R/'clock_hgb_full_v1/fit_ledger.json')==choices
df=studies['clock_hgb_full_v1']['df'];independent_support={};us={};choice_rows=[];profiles=[]
for heat,h in heats.items():
 times=np.column_stack([source_times(h,*c)for c in candidates]);valid=np.isfinite(times).all(1)&(times>=10-1e-10).all(1)
 expected=h['time_s'][valid];independent_support[heat]=expected;us[heat]=times[valid]
 for model in ['state686','zero_state686','oxygen_same_support']:
  for gas in ['CO2','CO']:
   current=df[(df.heat==heat)&(df.model==model)&(df.gas==gas)].sort_values('target_time_s');assert np.array_equal(current.target_time_s,expected)
 assert np.all(times[valid]<=expected[:,None]+1e-10)
 assert np.all(np.ceil(times[valid]/.5-1e-11)*.5<=expected[:,None]+1e-10)
assert sum(map(len,independent_support.values()))==10785
for c in choices:
 held=c['held'];assert c['features']==686 and c['budget']=='state686'and set(c['source_heats'])==heatnames-{held}
 trials=c['trials'];assert len(trials)==24 and[(r['tau0_s'],r['k_m3'])for r in trials]==candidates
 minimum=min(r['loss']for r in trials);close([minimum],[c['minimum_loss']])
 selected=min([r for r in trials if r['loss']<=minimum+1e-12],key=lambda r:(r['tau0_s'],r['k_m3']))
 assert selected==c['selected'];near=[r for r in trials if r['loss']<=minimum*1.05];assert near==c['near_optimal']
 assert (selected['tau0_s'],selected['k_m3'])==(20.,250.)
 valid_seen=[]
 for fold in c['inner_folds']:
  tr=set(fold['training_heats']);va=set(fold['validation_heats']);assert not tr&va and tr|va==heatnames-{held}
  valid_seen+=list(va);yy=np.concatenate([heats[h]['gas'][np.rint(independent_support[h]/.5).astype(int)]for h in sorted(tr)])
  close(np.maximum(yy.std(0,ddof=1),.01),fold['scale'])
 assert len(valid_seen)==9 and set(valid_seen)==heatnames-{held}
 choice_rows.append(dict(heat=held,tau0_s=20.,k_m3=250.,loss=selected['loss'],near_optimal_count=len(near),maximum_grid_boundary=False))
 profiles.extend(dict(heat=held,**trial,relative_excess_loss=trial['loss']/minimum-1)for trial in trials)
for control in controls:
 held=control['held'];assert set(control['training_heats'])==heatnames-{held}
 assert control['training_rows']==10785-len(independent_support[held])and control['test_rows']==len(independent_support[held])
 assert control['zero_candidate']==[0,0]and control['zero_features']==686 and control['oxygen_features']==1
pilot=read(R/'clock_pilot_v1/predictions.csv');p=pilot[(pilot.heat=='6B03205')&(pilot.model=='state686')]
a=df[(df.heat=='6B03205')&(df.model=='state686')];sort=['gas','target_time_s'];a=a.sort_values(sort);p=p.sort_values(sort);close(a.prediction_raw,p.prediction_raw,tol=1e-12)
assert len(a)==2336
assert len([r for r in timing if r.get('reused_selected_clock')])==1

# F support/ledger and preserved same-support oxygen prediction curves.
fd=studies['time_baseline_v1']['df'];fledger=js(R/'time_baseline_v1/fit_ledger.json');assert len(fledger)==60
for r in fledger:
 assert set(r['source_heats'])==heatnames-{r['outer_held']}
 assert r['features']==(2 if r['model']=='oxygen_elapsed_time' else 1)
 for heat,h in heats.items():
  expected=h['time_s']if r['protocol']=='full_H0'else h['time_s'][h['time_s']>=60]
  if heat==r['outer_held']:assert r['test_rows']==len(expected)
 total=13589 if r['protocol']=='full_H0' else 12389
 assert r['training_rows']==total-r['test_rows']
old=read(R/'ablation_v1/predictions.csv');old=old[(old.model=='oxygen')&old.protocol.isin(['full_H0','common_H0'])]
now=fd[fd.model=='oxygen'];keys=['protocol','heat','gas','target_time_s'];a=now.sort_values(keys);b=old.sort_values(keys)
assert len(a)==51956 and np.array_equal(a[keys],b[keys]);close(a.prediction_raw,b.prediction_raw,tol=1e-10)
assert js(R/'time_baseline_v1/oxygen_replay.json')['maximum_absolute_difference']==0

# Direct independent full-budget final-model probes; no full inner scan repeated.
probes=[]
with threadpool_limits(limits=4):
 for protocol,bank,held,gas in [('full_H0','elapsed_time','6B03271','CO2'),('common_H0','oxygen_elapsed_time','6C02058','CO')]:
  values=[];targets=[];groups=[];tt=[]
  for heat,h in heats.items():
   take=np.ones(len(h['time_s']),bool)if protocol=='full_H0'else h['time_s']>=60
   xx=(h['time_s'][take,None]/1000).astype('float32')if bank=='elapsed_time'else np.column_stack([h['oxygen_m3'][take]/1000,h['time_s'][take]/1000]).astype('float32')
   values.append(xx);targets.append(h['gas'][take,0 if gas=='CO2' else 1]);groups.extend([heat]*take.sum());tt.extend(h['time_s'][take])
  x=np.vstack(values);y=np.concatenate(targets);g=np.array(groups);test=g==held
  model=HistGradientBoostingRegressor(**studies['time_baseline_v1']['run']['config']);model.fit(x[~test],y[~test]);estimate=model.predict(x[test])
  saved=fd[(fd.protocol==protocol)&(fd.model==bank)&(fd.heat==held)&(fd.gas==gas)].sort_values('target_time_s');close(saved.prediction_raw,estimate,tol=1e-10)
  probes.append(dict(study='F',protocol=protocol,model=bank,held=held,gas=gas,rows=len(estimate),max_error=float(np.max(abs(saved.prediction_raw-estimate)))))
 import clock_hgb
 data=clock_hgb.ClockData()
 assert len(data.y)==10785
 for heat in heats:
  at=data.g==heat;assert np.array_equal(data.v[at],independent_support[heat])
  for j,candidate in enumerate(candidates):close(data.us[candidate][at],us[heat][:,j],tol=1e-10)
 held='6B03206';test=data.g==held;train=~test
 for bank,candidate,gas in [('state686',(20.,250.),'CO2'),('zero_state686',(0.,0.),'CO')]:
  x=data.all_x[candidate];j=0 if gas=='CO2' else 1
  model=HistGradientBoostingRegressor(**common.HGB);model.fit(x[train],data.y[train,j]);estimate=model.predict(x[test])
  saved=df[(df.model==bank)&(df.heat==held)&(df.gas==gas)].sort_values('target_time_s');close(saved.prediction_raw,estimate,tol=1e-9)
  probes.append(dict(study='D',model=bank,held=held,gas=gas,rows=len(estimate),max_error=float(np.max(abs(saved.prediction_raw-estimate)))))
 del data;gc.collect()

summary=R/'phase2_summary_v3';sr=js(summary/'run.json');assert sr['study_status']['clock_hgb_full_v1']=='complete'
for record in sr['inputs']:assert sha(bind(ROOT/record['path']))==record['sha256']
for path in (R/'phase2_summary_v2').glob('*.csv'):assert sha(bind(summary/path.name))==sha(bind(path))
compare(read(summary/'clock_macro_metrics.csv'),studies['clock_hgb_full_v1']['macro'],['study','model','horizon_s','evaluation','gas'],'clockmacro')
compare(read(summary/'clock_per_heat_metrics.csv'),studies['clock_hgb_full_v1']['per'],['study','model','horizon_s','heat','gas','evaluation'],'clockper')
compare(read(summary/'clock_choices.csv'),pd.DataFrame(choice_rows),['heat'],'choices')
compare(read(summary/'clock_profiles.csv'),pd.DataFrame(profiles),['heat','tau0_s','k_m3'],'profiles')
per=studies['clock_hgb_full_v1']['per'];z=per[per.model=='zero_state686'];a=per[per.model=='state686'];z=z.set_index(['heat','gas','evaluation'])
paired=pd.DataFrame([dict(heat=r.heat,gas=r.gas,evaluation=r.evaluation,aligned_rmse=r.rmse,zero_rmse=z.loc[(r.heat,r.gas,r.evaluation),'rmse'],delta_rmse=r.rmse-z.loc[(r.heat,r.gas,r.evaluation),'rmse'])for r in a.itertuples()])
compare(read(summary/'clock_alignment_paired.csv'),paired,['heat','gas','evaluation'],'paired')
oldbase=ROOT/'competition/logs/repro/b_full10_20261126/clock_expanded_v2';oldchoices=js(oldbase/'choices.json');oldmap={r['heat']:r for r in oldchoices};comp=[]
for row in choice_rows:
 old=oldmap[row['heat']];c=old['selected'];comp.append(dict(heat=row['heat'],HGB_tau0_s=20.,HGB_k_m3=250.,HGB_near_count=row['near_optimal_count'],PLS_tau0_s=c['tau0_s'],PLS_k_m3=c['k_m3'],PLS_near_count=len(old['near_optimal']),same_candidate=bool((c['tau0_s'],c['k_m3'])==(20,250))))
compare(read(summary/'clock_responder_comparison.csv'),pd.DataFrame(comp),['heat'],'responders');assert not any(c['same_candidate']for c in comp)
compare(read(summary/'clock_parent_pls_macro.csv'),read(oldbase/'macro_metrics.csv'),['model','evaluation','gas'],'oldPLSmacro')
pd.concat(allmacro).to_csv(O/'macro_recomputed.csv',index=False);pd.DataFrame(pool).to_csv(O/'macro_and_pooled.csv',index=False)
for rel,value in inputs.items():assert sha(ROOT/rel)==value,('input drift',rel)
(O/'input_hashes.json').write_text(json.dumps(inputs,ensure_ascii=False,indent=2),encoding='utf8')
result=dict(status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start,
 D=dict(prediction_rows=64710,per_heat_rows=120,macro_rows=12,receiver_rows=10785,masked_receiver_rows=10642,
  candidate_trials=240,choices=10,selected_clock=[20,250],near_count_min=min(r['near_optimal_count']for r in choice_rows),near_count_max=max(r['near_optimal_count']for r in choice_rows),
  same_PLS_candidate_count=0,pilot_curve_rows_reused_once=2336,source_times_checked=24*10785,
  interpretation='Stable interior predictive clock under the fixed HGB response map. Broad near-optimal sets and response-map dependence limit pure physical delay interpretation without denying within-map stability.'),
 F=dict(prediction_rows=155868,per_heat_rows=240,macro_rows=24,ledger_rows=60,gas_estimators=120,C_only_replay_rows=51956,C_only_replay_max_difference=0.),
 direct_full_budget_probes=probes,unchanged_ABC_E_summary_tables=19,new_clock_summary_tables=7,
 scope='Completed D/F numeric, support, saved selection and pure summary component. No full D inner fit grid independently refitted, no new blind set or physical calibration, and no final report/figure/overall P2 accepted.')
(O/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
