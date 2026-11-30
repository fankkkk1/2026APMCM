"""Independent OOF aggregation: macro heat scores and genuinely pooled points."""
from pathlib import Path
import argparse,json
import numpy as np,pandas as pd
from refinement_common import LOG,ROOT,save,digest,metrics,integrate_segments,load_heats

STUDIES={'causal_coarse_v1':['study','family','budget','horizon_s','training_policy'],
 'featurebank93_v1':['study','family','budget','horizon_s','training_policy'],
 'fusion_fixed_v1':['budget','strategy'],'clock_expanded_v2':['model'],
 'common_horizon_v1':['study','family','budget','horizon_s','training_policy'],
 'common_horizon_v2':['study','family','budget','horizon_s','training_policy']}

def aggregate(folder,keys):
 p=LOG/folder/'oof_predictions.csv';d=pd.read_csv(p)
 assert d.quality_keep.dtype==bool
 tcol='target_time_s' if 'target_time_s' in d else 'receipt_time_s';pooled=[];perheat=[];volumes=[]
 for key,a in d.groupby(keys,dropna=False,sort=True):
  info=dict(zip(keys,key if isinstance(key,tuple) else (key,)))
  if a.duplicated(['heat',tcol]).any():raise AssertionError('Duplicate OOF keys')
  if a.heat.nunique()!=10:raise AssertionError('An evaluation policy lost a heat')
  for evaluation,keep in [('full',np.ones(len(a),dtype=bool)),('quality_masked',a.quality_keep.to_numpy())]:
   b=a.loc[keep].copy();y=b[['co2_true','co_true']].to_numpy();pred=np.maximum(b[['co2_pred_raw','co_pred_raw']].to_numpy(),0.)
   for j,gas in enumerate(['CO2','CO']):
    error=pred[:,j]-y[:,j];den=np.sum((y[:,j]-y[:,j].mean())**2)
    pooled.append(dict(**info,evaluation=evaluation,gas=gas,heats=10,n=len(b),mae=float(np.abs(error).mean()),rmse=float(np.sqrt(np.mean(error**2))),r2=1-float(np.sum(error**2)/den)))
   for heat,c in b.groupby('heat',sort=True):
    c=c.sort_values(tcol);yy=c[['co2_true','co_true']].to_numpy();pp=c[['co2_pred_raw','co_pred_raw']].to_numpy()
    for score in metrics(yy,pp,c[tcol].to_numpy()):perheat.append(dict(**info,evaluation=evaluation,heat=heat,**score))
 perheat=pd.DataFrame(perheat);pooled=pd.DataFrame(pooled)
 macro=perheat.groupby(keys+['evaluation','gas'],dropna=False,as_index=False).agg(mae=('mae','mean'),rmse=('rmse','mean'),r2=('r2','mean'),worst_rmse=('rmse','max'),absolute_relative_volume_error=('absolute_relative_volume_error','mean'),heats=('heat','nunique'),n=('n','sum'))
 for key,c in perheat.groupby(keys+['evaluation','gas'],dropna=False):
  info=dict(zip(keys+['evaluation','gas'],key));obs=float(c.observed_volume_m3.sum());pred=float(c.predicted_volume_m3.sum())
  volumes.append(dict(**info,observed_total_window_volume_m3=obs,predicted_total_window_volume_m3=pred,signed_aggregate_relative_volume_error=(pred-obs)/obs))
 pooled.to_csv(LOG/folder/'pooled_point_metrics.csv',index=False)
 macro.to_csv(LOG/folder/'macro_recomputed_from_oof.csv',index=False)
 perheat.to_csv(LOG/folder/'per_heat_recomputed_from_oof.csv',index=False)
 pd.DataFrame(volumes).to_csv(LOG/folder/'aggregate_window_volumes.csv',index=False)
 # Existing per-heat numeric columns are compared by scientific keys, never row order.
 existing=pd.read_csv(LOG/folder/'per_heat_metrics.csv')
 join_keys=[k for k in keys if k in existing]+['evaluation','gas','heat']
 joint=perheat.merge(existing,on=join_keys,suffixes=('_new','_old'),validate='one_to_one')
 errors={}
 if len(joint)!=len(perheat) or len(joint)!=len(existing):raise AssertionError('Lost rows while checking saved scores')
 for field in ['rmse','mae','r2','absolute_relative_volume_error']:
  errors[field]=float(np.max(abs(joint[field+'_new']-joint[field+'_old'])))
  if errors[field]>1e-9:raise AssertionError(f'{folder} OOF reaggregation mismatch {field}')
 return dict(study=folder,prediction_rows=len(d),policies=len(pooled)//4,score_rows=len(perheat),maximum_recomputed_differences=errors,prediction_sha256=digest(p))

def oxygen_weights():
 params=json.loads((LOG/'oxygen_replay_v1/solver_diagnostics.json').read_text());signals=pd.read_csv(LOG/'oxygen_replay_v1/selected_oxygen_signals.csv');rows=[];summary=[]
 for h,d in signals.groupby('heat'):
  scale=next(x['scale_c'] for x in params if x['heat']==h);res=(d.oxygen_fitted_m3-d.oxygen_observed_m3).to_numpy()/scale
  w=np.minimum(1,1.345/np.maximum(abs(res),1e-12))
  rows.append(pd.DataFrame(dict(heat=h,time_s=d.time_s,residual_m3=d.oxygen_fitted_m3-d.oxygen_observed_m3,huber_weight=w)))
  summary.append(dict(heat=h,downweighted_points=int(np.sum(w<1)),weight_below_025=int(np.sum(w<.25)),minimum_weight=float(w.min())))
 pd.concat(rows,ignore_index=True).to_csv(LOG/'oxygen_replay_v1/observation_weights.csv',index=False)
 pd.DataFrame(summary).to_csv(LOG/'oxygen_replay_v1/weight_summary.csv',index=False)

def main(allow_partial=False):
 receipts=[]
 for folder,keys in STUDIES.items():
  if not (LOG/folder/'run.json').exists():
   if allow_partial:continue
   raise FileNotFoundError('Study not complete: '+folder)
  run=json.loads((LOG/folder/'run.json').read_text())
  if run.get('status') not in ['complete','PASS']:raise RuntimeError(f'Unresolved numerical status {folder}: {run}')
  receipts.append(aggregate(folder,keys))
 oxygen_weights()
 save(LOG/'oof_aggregation_checks.json',dict(status='PASS',all_required_studies=not allow_partial or len(receipts)==len(STUDIES),script_sha256=digest(__file__),studies=receipts,
  definitions='macro=mean per-heat scores; pooled=all OOF squared errors before square root; integral totals summed within heat, never across time resets'))
 print(json.dumps(receipts,indent=2),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--allow-partial',action='store_true');a=p.parse_args();main(a.allow_partial)
