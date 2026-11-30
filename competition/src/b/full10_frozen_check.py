"""Score predictions saved before labels were supplied, with no refitting."""
from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
from sklearn.metrics import r2_score
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'competition/logs/repro/b_full10_20261126'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 source=ROOT/'competition/results/b_refinement_20261126/blind_6B03205_all_candidates.csv'
 truth=ROOT/'competition/data/derived/B_2026_updated_20261126/heat_6B03205.npz'
 d=pd.read_csv(source);rows=[];curves=[]
 with np.load(truth) as z:t=z['time_s'];y=np.column_stack([z['co2_m3_s'],z['co_m3_s']])
 for name,a in d.groupby('candidate_id',sort=True):
  assert np.array_equal(a.Sequence,np.arange(1,len(t)+1)) and np.array_equal(a.target_time_s,t)
  yp=a[['co2_pred','co_pred']].to_numpy()
  for j,gas in enumerate(['CO2','CO']):
   error=yp[:,j]-y[:,j];V=float(np.trapezoid(y[:,j],t));P=float(np.trapezoid(yp[:,j],t))
   rows.append(dict(candidate_id=name,gas=gas,n=len(t),rmse=float(np.sqrt(np.mean(error**2))),mae=float(np.abs(error).mean()),r2=float(r2_score(y[:,j],yp[:,j])),observed_window_volume_m3=V,predicted_window_volume_m3=P,absolute_relative_volume_error=abs(P-V)/V))
  b=a.copy();b['co2_true']=y[:,0];b['co_true']=y[:,1];curves.append(b)
 pd.DataFrame(rows).to_csv(OUT/'frozen_prelabel_scores.csv',index=False)
 pd.concat(curves,ignore_index=True).to_csv(OUT/'frozen_prelabel_predictions_with_truth.csv',index=False)
 (OUT/'frozen_prelabel_check.json').write_text(json.dumps(dict(status='PASS',refit_performed=False,feature_selection_performed=False,
   scope='One newly revealed heat; predictions were saved before replacement label access. All candidates scored, no winner selected for unbiased claim.',
   prediction_source=str(source.relative_to(ROOT)),prediction_sha256=sha(source),truth_source=str(truth.relative_to(ROOT)),truth_sha256=sha(truth),script_sha256=sha(__file__)),indent=2),encoding='utf8')
 print(pd.DataFrame(rows).to_string(index=False),flush=True)
if __name__=='__main__':main()
