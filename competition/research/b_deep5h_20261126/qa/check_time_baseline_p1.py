"""Independent real-prefix F replay, direct estimator fits and held-label isolation."""
from pathlib import Path
from datetime import datetime,timezone
import importlib.util,sys,json,hashlib,time
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2];O=Q/'independent_time_F_v1';O.mkdir(exist_ok=False)
sys.path.insert(0,str(S/'src'));start=time.perf_counter();inputs={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bind(p):
 p=Path(p);inputs[str(p.relative_to(ROOT))]=sha(p);return p
def js(p):return json.loads(bind(p).read_text(encoding='utf8'))
def close(a,b,tol=1e-10):
 a=np.asarray(a);b=np.asarray(b);assert a.shape==b.shape
 assert np.allclose(a,b,atol=tol,rtol=1e-12,equal_nan=True),float(np.max(abs(a-b)))
contract=js(Q/'M1_F.json');assert contract['status']=='PASS'
source=bind(S/'src/q3_time_baseline.py');spec=importlib.util.spec_from_file_location('qa_time_F',source);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
bind(S/'src/common.py');bind(ROOT/'competition/src/b/full10/refinement_common.py')
saved=S/'results/minimal_time_baseline_v1';run=js(saved/'run.json');design=js(saved/'design.json')
assert run['status']=='complete'and run['mode']=='minimal'and run['scalar_fits']==48 and run['independent_heat_count']==4
assert sha(source)==run['source_sha256']==sha(bind(saved/'executed_sources/q3_time_baseline.py'))
assert run['config']==dict(max_iter=20,learning_rate=.05,max_leaf_nodes=7,min_samples_leaf=50,l2_regularization=1.,early_stopping=False,random_state=20261126)
names=['6B03205','6B03206','6C02057','6C02059'];raw=[]
for item in js(ROOT/'competition/data/derived/B_2026_updated_20261126/index.json'):
 if item['heat']not in names:continue
 p=bind(ROOT/item['path']);assert sha(p)==item['sha256']
 with np.load(p)as z:
  take=z['time_s']<=180
  for i in np.flatnonzero(take):raw.append(dict(heat=item['heat'],time=float(z['time_s'][i]),C=float(z['oxygen_m3'][i]),CO2=float(z['co2_m3_s'][i]),CO=float(z['co_m3_s'][i])))
data=pd.DataFrame(raw);assert len(data)==1444
pred=pd.read_csv(bind(saved/'predictions.csv'),float_precision='round_trip');ledger=js(saved/'fit_ledger.json')
assert len(pred)==14448 and len(ledger)==24
rows=[];fitcounts=0
with threadpool_limits(limits=4):
 for protocol in ['full_H0','common_H0']:
  a=data if protocol=='full_H0'else data[data.time>=60]
  for name in ['oxygen','elapsed_time','oxygen_elapsed_time']:
   x=(a.C.to_numpy()[:,None]/1000).astype('float32')if name=='oxygen'else(a.time.to_numpy()[:,None]/1000).astype('float32')if name=='elapsed_time'else np.column_stack([a.C/1000,a.time/1000]).astype('float32')
   for held in names:
    test=(a.heat==held).to_numpy();train=~test
    for gas in ['CO2','CO']:
     model=HistGradientBoostingRegressor(**run['config']);model.fit(x[train],a[gas].to_numpy()[train]);estimate=model.predict(x[test]);fitcounts+=1
     for t,c,y,p in zip(a.time.to_numpy()[test],a.C.to_numpy()[test],a[gas].to_numpy()[test],estimate):
      rows.append(dict(protocol=protocol,model=name,heat=held,gas=gas,target_time_s=t,truth=y,origin_C_m3=c,origin_time_s=t,prediction_raw=p,prediction=max(p,0)))
assert fitcounts==48
expected=pd.DataFrame(rows);keys=['protocol','model','heat','gas','target_time_s'];a=pred.sort_values(keys).reset_index(drop=True);b=expected.sort_values(keys).reset_index(drop=True)
assert not a.duplicated(keys).any()and np.array_equal(a[keys],b[keys])
for field in ['truth','origin_C_m3','origin_time_s','prediction_raw','prediction']:close(a[field],b[field])
assert pred.quality_keep.all()
for row in ledger:
 held=row['outer_held'];assert set(row['source_heats'])==set(names)-{held}
 assert row['features']==(2 if row['model']=='oxygen_elapsed_time' else 1)
 assert row['test_rows']==(361 if row['protocol']=='full_H0' else 241)
 assert row['training_rows']==row['test_rows']*3
 assert row['input_order']==(['C/1000']if row['model']=='oxygen'else['t/1000']if row['model']=='elapsed_time'else['C/1000','t/1000'])
cached=module.cache_data();take=np.isin(cached['g'],names)&(cached['t']<=180);d={k:v[take].copy()for k,v in cached.items()}
matrices=module.banks(d)
assert np.array_equal(matrices['oxygen'],(d['C'][:,None]/1000).astype('float32'))
assert np.array_equal(matrices['elapsed_time'],(d['t'][:,None]/1000).astype('float32'))
assert np.array_equal(matrices['oxygen_elapsed_time'],np.column_stack([matrices['oxygen'],matrices['elapsed_time']]))
# Earliest inputs match evaluating each literal prefix in isolation.
for held in names:
 for cutoff in [0.,60.]:
  keep=(d['g']==held)&(d['t']<=cutoff);local={k:v[keep]for k,v in d.items()};small=module.banks(local)
  for name in matrices:assert np.array_equal(small[name],matrices[name][keep])
mut={k:v.copy()for k,v in d.items()};held='6B03205';isheld=mut['g']==held
mut['y'][isheld]+=1000+np.arange(isheld.sum())[:,None]/100
for name,value in module.banks(mut).items():assert np.array_equal(value,matrices[name])
assert np.array_equal(mut['y'][~isheld],d['y'][~isheld])
dest=O/'held_label_mutation';dest.mkdir()
with threadpool_limits(limits=4):module.evaluate(mut,dest,config={'max_iter':20})
changed=pd.read_csv(dest/'predictions.csv',float_precision='round_trip')
aa=pred[pred.heat==held].sort_values(keys).reset_index(drop=True);bb=changed[changed.heat==held].sort_values(keys).reset_index(drop=True)
assert np.array_equal(aa[keys],bb[keys]);close(aa.prediction_raw,bb.prediction_raw,tol=0)
assert not np.array_equal(aa.truth,bb.truth)
maxerror=float(np.max(abs(a.prediction_raw-b.prediction_raw)))
expected.to_csv(O/'direct_single_gas_refit_predictions.csv',index=False)
for rel,value in inputs.items():assert sha(ROOT/rel)==value,('input drift',rel)
(O/'input_hashes.json').write_text(json.dumps(inputs,ensure_ascii=False,indent=2),encoding='utf8')
result=dict(status='PASS',gate='P1_F',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start,
 actual_author_minimal_exit_code=0,actual_author_minimal_scalar_fits=48,actual_independent_scalar_refits=48,
 prediction_rows_independently_matched=14448,independent_prediction_max_abs_difference=maxerror,
 held_label_mutation_heat=held,held_label_invariance_rows=len(aa),held_label_prediction_max_difference=float(np.max(abs(aa.prediction_raw-bb.prediction_raw))),
 literal_prefix_feature_checks=8,fit_ledger_rows=24,raw_rows=1444,raw_heats=4,
 scope='Actual same-function four-heat prefix P1 only. No full ten-heat fit or F performance accepted. FullC-only control must replay old identical-support curves, not be treated as an independent replicate.')
(O/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
