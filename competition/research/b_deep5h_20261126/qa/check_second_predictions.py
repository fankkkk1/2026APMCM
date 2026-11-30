"""Independent second-batch representation/jitter numerical component."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib,time
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2];R=STAGE/'results';OUT=QA/'second_prediction_numeric_v1';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(STAGE/'src'))
import common
import q3_representation as model
from refinement_common import HGB
start=time.perf_counter()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(n,v):common.save(OUT/n,v)
def close(a,b,label,tol=1e-9):
 if not np.allclose(a,b,rtol=1e-8,atol=tol,equal_nan=True):raise AssertionError(label)
files=[p for n in ['representation_v1','wavelength_jitter_v1'] for p in (R/n).rglob('*') if p.is_file()]
before={str(p.relative_to(ROOT)):sha(p) for p in files}
heats={h['heat']:h for h in common.load_heats()};allheats=set(heats)
choices=json.loads((R/'representation_v1/choices.json').read_text(encoding='utf8'))
selected={(float(c['horizon_s']),c['held'],c['budget'],gas):c['selected_CO2_CO'][j] for c in choices for j,gas in enumerate(['CO2','CO'])}
old={};mapping={'oxygen':'oxygen','optical93':'base93','fusion95':'base95','contrasts6':'contrast6'}
cols=['protocol','model','heat','gas','target_time_s','prediction_raw']
for dd in pd.read_csv(R/'ablation_v1/predictions.csv',usecols=cols,chunksize=100000,float_precision='round_trip'):
 dd=dd.loc[dd.protocol.isin(['common_H0','common_H20','common_H60'])&dd.model.isin(mapping)]
 for key,g in dd.groupby(['protocol','model','heat','gas'],sort=False):
  protocol,bank,heat,gas=key;H=float(protocol.split('H')[1]);k=(H,mapping[bank],heat,gas)
  if k not in old:old[k]=np.full(len(heats[heat]['time_s']),np.nan)
  old[k][np.rint(g.target_time_s/.5).astype(int)]=g.prediction_raw.to_numpy()
anchors={};jitter_probe={};outstats=[];allmacro=[]
def accum(v,t,y,p):
 if not len(t):return
 if v:
  assert t[0]>v['last_t']
  if t[0]-v['last_t']<=.50000001:
   v['obs']+=(t[0]-v['last_t'])*(y[0]+v['last_y'])/2;v['est']+=(t[0]-v['last_t'])*(p[0]+v['last_p'])/2
 else:v.update(n=0,sy=0.,sy2=0.,sse=0.,sae=0.,obs=0.,est=0.)
 dt=np.diff(t);assert np.all(dt>0);valid=dt<=.50000001
 v['obs']+=float(np.sum(dt[valid]*(y[:-1][valid]+y[1:][valid])/2));v['est']+=float(np.sum(dt[valid]*(p[:-1][valid]+p[1:][valid])/2))
 e=p-y;v['n']+=len(t);v['sy']+=float(y.sum());v['sy2']+=float(y@y);v['sse']+=float(e@e);v['sae']+=float(abs(e).sum());v.update(last_t=float(t[-1]),last_y=float(y[-1]),last_p=float(p[-1]))
for study in ['representation_v1','wavelength_jitter_v1']:
 p=R/study/'predictions.csv';header=pd.read_csv(p,nrows=0).columns.tolist();ids=[c for c in header if c not in ['heat','gas','target_time_s','truth','origin_time_s','origin_C_m3','prediction_raw','prediction','quality_keep']];keys=ids+['heat','gas'];stats={};n=0;compared=0
 for dd in pd.read_csv(p,chunksize=75000,float_precision='round_trip'):
  assert np.isfinite(dd[['target_time_s','origin_time_s','origin_C_m3','truth','prediction_raw','prediction']].to_numpy()).all()
  assert np.array_equal(dd.prediction,np.maximum(dd.prediction_raw,0))
  for identity,g in dd.groupby(keys,sort=False):
   z=dict(zip(keys,identity));heat=z['heat'];gas=z['gas'];H=float(z['horizon_s']);h=heats[heat];t=g.target_time_s.to_numpy();i=np.rint(t/.5).astype(int);o=i-int(H/.5)
   assert np.array_equal(t,h['time_s'][i]) and np.all(t>=60)
   assert np.array_equal(g.truth,h['gas'][i,0 if gas=='CO2' else 1])
   assert np.array_equal(g.origin_time_s,h['time_s'][o]) and np.array_equal(g.origin_C_m3,h['oxygen_m3'][o])
   keep=common.quality_mask(heat,t);assert np.array_equal(keep,g.quality_keep)
   raw=g.prediction_raw.to_numpy()
   if study=='representation_v1' and z['kind']=='fixed':
    k=(H,z['model'],heat,gas)
    if k not in anchors:anchors[k]=np.full(len(h['time_s']),np.nan)
    assert np.isnan(anchors[k][i]).all();anchors[k][i]=raw
    if k in old:close(raw,old[k][i],'old_baseline_replay',1e-12);compared+=len(i)
   elif study=='representation_v1':
    name=selected[H,heat,z['model'],gas];close(raw,anchors[H,name,heat,gas][i],'selected_curve_replay',1e-12);compared+=len(i)
   else:
    delta=float(z['delta_nm'])
    if delta==0:close(raw,anchors[0.,z['model'],heat,gas][i],'jitter_zero_replay',1e-12);compared+=len(i)
    if heat=='6B03205' and z['model']=='contrast6':
     jitter_probe[delta,gas]=raw.copy()
   y=g.truth.to_numpy();p=g.prediction.to_numpy()
   for evaluation,take in [('full',np.ones(len(g),bool)),('quality_masked',keep)]:
    k=identity+(evaluation,)
    if k not in stats:stats[k]={}
    accum(stats[k],t[take],y[take],p[take])
   n+=len(g)
 rows=[]
 for key,v in stats.items():
  z=dict(zip(keys+['evaluation'],key));h=heats[z['heat']];expected=h['time_s']>=60
  if z['evaluation']=='quality_masked':expected&=common.quality_mask(h['heat'],h['time_s'])
  assert v['n']==expected.sum();var=v['sy2']-v['sy']**2/v['n']
  rows.append(dict(**z,n=v['n'],rmse=np.sqrt(v['sse']/v['n']),mae=v['sae']/v['n'],r2=1-v['sse']/var if var>0 else np.nan,observed_volume_m3=v['obs'],predicted_volume_m3=v['est'],absolute_relative_volume_error=abs(v['est']-v['obs'])/v['obs'] if v['obs'] else np.nan,sse=v['sse']))
 table=pd.DataFrame(rows);saved=pd.read_csv(R/study/'per_heat_metrics.csv',float_precision='round_trip');m=saved.merge(table,on=keys+['evaluation'],validate='one_to_one',suffixes=('_saved','_qa'));assert len(m)==len(saved)==len(table)
 for col in ['n','rmse','mae','r2','observed_volume_m3','predicted_volume_m3','absolute_relative_volume_error']:close(m[col+'_saved'],m[col+'_qa'],study+col)
 macrokeys=ids+['evaluation','gas'];rows=[]
 for key,g in table.groupby(macrokeys):rows.append(dict(**dict(zip(macrokeys,key)),rmse=g.rmse.mean(),mae=g.mae.mean(),r2=g.r2.mean(),worst_rmse=g.rmse.max(),volume_error=g.absolute_relative_volume_error.mean(),heats=g.heat.nunique(),n=g.n.sum(),pooled_rmse=np.sqrt(g.sse.sum()/g.n.sum())))
 macro=pd.DataFrame(rows);saved=pd.read_csv(R/study/'macro_metrics.csv',float_precision='round_trip');m=saved.merge(macro,on=macrokeys,validate='one_to_one',suffixes=('_saved','_qa'));assert len(m)==len(saved)==len(macro)
 for col in ['rmse','mae','r2','worst_rmse','volume_error','heats','n']:close(m[col+'_saved'],m[col+'_qa'],study+'macro'+col)
 macro.insert(0,'result_directory',study);allmacro.append(macro);table.to_csv(OUT/(study+'_recomputed.csv'),index=False)
 outstats.append(dict(study=study,prediction_rows=n,per_heat_rows=len(table),macro_rows=len(macro),matched_curve_rows=compared));print(outstats[-1],flush=True)
assert outstats[0]['prediction_rows']==16*3*2*12389 and outstats[1]['prediction_rows']==4*5*2*12389
assert len(choices)==60
for c in choices:
 S=set(c['sources']);assert S==allheats-{c['held']};seen=[];names=model.OPTICAL if c['budget']=='optical' else model.FUSION
 assert set(t['bank'] for t in c['trials'])==set(names)
 for fold in c['inner_folds']:
  A,V=set(fold['training']),set(fold['validation']);assert A|V==S and not A&V;seen+=list(V)
 assert sorted(seen)==sorted(S)
 for j in range(2):
  minimum=min(t['loss'][j] for t in c['trials']);near=[t for t in c['trials'] if t['loss'][j]<=minimum+1e-12]
  assert c['selected_CO2_CO'][j]==min(near,key=lambda x:(x['dimension'],model.ORDER[x['bank']],x['bank']))['bank']
ledgers=0
for p in (R/'representation_v1').glob('fit_ledger_H*.json'):
 for row in json.loads(p.read_text(encoding='utf8')):assert set(row['sources'])<allheats and set(row['sources']);ledgers+=1
jitter_ledger=json.loads((R/'wavelength_jitter_v1/fit_ledger.json').read_text(encoding='utf8'));assert len(jitter_ledger)==40
for r in jitter_ledger:assert set(r['source_heats'])==allheats-{r['held']} and r['training_delta_nm']==0 and r['fit_count_per_gas']==1 and r['test_deltas_nm']==model.DELTAS
with threadpool_limits(limits=2):
 full,banks,jitter=model.cache_representations();origin,target=common.paired(full,0,True);test=full['g'][target]=='6B03205';train=~test;y=full['y'][target]
 xt=np.concatenate([jitter[d]['base93'][origin[test],82:88] for d in model.DELTAS]);x=banks['contrast6'][origin]
 pred=np.column_stack([HistGradientBoostingRegressor(**HGB).fit(x[train],y[train,j]).predict(xt) for j in range(2)]).reshape(5,test.sum(),2)
 for k,d in enumerate(model.DELTAS):
  for j,gas in enumerate(['CO2','CO']):close(pred[k,:,j],jitter_probe[d,gas],'independent_jitter_final_fit',1e-10)
pd.concat(allmacro,ignore_index=True).to_csv(OUT/'macro_and_pooled.csv',index=False)
assert before=={str(p.relative_to(ROOT)):sha(p) for p in files}
result={'status':'PASS_COMPONENT','overall_P2_status':'NOT_SIGNED','seconds':time.perf_counter()-start,'counts':outstats,'selection_records':len(choices),'fit_ledger_entries':ledgers,'jitter_fit_records':40,'independent_jitter_probe':'6B03205,contrast6,all5deltas,bothgases,directsklearn150iterationrefit','inner_loss_refits_all_regenerated':False,'scope':'Raw representation/jitter numerical component only; no partial summary or figure/report accepted.'}
save('checks.json',result);save('input_hashes.json',before);print(json.dumps(result,indent=2))
