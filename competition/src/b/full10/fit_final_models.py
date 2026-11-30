"""Fit usable H=0 combined models after evaluation; no training-score claims."""
from pathlib import Path
import json,time,warnings
import numpy as np,joblib
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from refinement_common import ROOT,LOG,load_heats,HGB,save,digest
from refinement_featurebank import features
def main():
 start=time.perf_counter();heats=load_heats();bank={h['heat']:features(h) for h in heats};y=np.concatenate([h['gas'] for h in heats]);rows=[]
 folder=ROOT/'competition/results/b_full10_20261126/models';folder.mkdir(exist_ok=True)
 with threadpool_limits(limits=4),warnings.catch_warnings():
  warnings.simplefilter('error')
  for budget in ['oxygen','optical93','fusion93_process2']:
   x=np.concatenate([h['oxygen_m3'][:,None]/1000 if budget=='oxygen' else bank[h['heat']][budget] for h in heats]);models=[]
   for j in range(2):
    m=HistGradientBoostingRegressor(**HGB);m.fit(x,y[:,j]);models.append(m)
   artifact=dict(horizon_s=0,budget=budget,feature_dimension=x.shape[1],gas_order=['CO2','CO'],units='m3/s',models=models,training_heats=[h['heat'] for h in heats],training_rows=len(y),HGB=HGB,feature_source_sha256=digest(Path(__file__).with_name('refinement_featurebank.py')),data_index_sha256=digest(ROOT/'competition/data/derived/B_2026_updated_20261126/index.json'),validation='Accuracy must use saved ten-heat OOF scores; these full-data fitted models have no independent postfit test.')
   p=folder/(budget+'_H0.joblib');joblib.dump(artifact,p,compress=3);loaded=joblib.load(p)
   probes=np.unique(np.linspace(0,len(x)-1,21).astype(int));a=np.column_stack([m.predict(x[probes]) for m in models]);b=np.column_stack([m.predict(x[probes]) for m in loaded['models']])
   assert np.array_equal(a,b) and np.isfinite(b).all()
   rows.append(dict(budget=budget,feature_dimension=x.shape[1],path=p.relative_to(ROOT).as_posix(),sha256=digest(p),serialization_prediction_max_difference=float(np.max(abs(a-b))),training_rows=len(y),training_heats=10))
 save(LOG/'final_models.json',dict(status='PASS',seconds=time.perf_counter()-start,script_sha256=digest(__file__),models=rows,scope='Post-evaluation deployment artifacts only; no sample-in fit scores reported as validation'))
 print(json.dumps(rows,indent=2),flush=True)
if __name__=='__main__':main()
