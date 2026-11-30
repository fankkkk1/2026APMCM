"""Refit unchanged oxygen curves and retain complete solver diagnostics."""
from pathlib import Path
import argparse,json,time
import numpy as np,pandas as pd
from threadpoolctl import threadpool_limits
from refinement_common import load_heats,LOG,OLD,save,digest
from feasibility import oxygen_spline

def run(all_heats=False):
 heats=load_heats();params=json.loads((OLD/'oxygen_smoothing_cv_v1/selected_parameters.json').read_text())
 original=pd.read_csv(OLD/'oxygen_smoothing_cv_v1/selected_oxygen_signals.csv');rows=[];signals=[];details=[]
 for h in heats if all_heats else heats[:1]:
  d=next(x for x in params if x['heat']==h['heat']);t=h['time_s'];c=h['oxygen_m3']
  fit=oxygen_spline(t,c,d['spacing_s'],d['penalty']);previous=original[original.heat==h['heat']]
  ec=float(np.max(abs(fit['c']-previous.oxygen_fitted_m3.to_numpy())));eq=float(np.max(abs(fit['q']-previous.flow_m3_s.to_numpy())))
  assert ec<1e-9 and eq<1e-9 and fit['iterations']<30
  grid=np.linspace(t[0],t[-1],2*len(t)-1);q=fit['function'](grid)
  assert q.min()>=-1e-10 and np.diff(fit['c']).min()>=-1e-8
  row=dict(heat=h['heat'],spacing_s=d['spacing_s'],penalty=d['penalty'],solver_status=fit['status'],solver_message=fit['solver_message'],irls_iterations=fit['iterations'],min_dense_flow=float(q.min()),max_C_difference_from_frozen_m3=ec,max_q_difference_from_frozen_m3_s=eq,cumulative_fit_rmse_m3=float(np.sqrt(np.mean((fit['c']-c)**2))),q_mean_m3_s=float((fit['c'][-1]-fit['c'][0])/(t[-1]-t[0])))
  rows.append(row);details.append(dict(**row,objective_history=fit['objective_history'],scale_c=fit['scale_c'],scale_q=fit['scale_q']))
  signals.append(pd.DataFrame(dict(heat=h['heat'],time_s=t,oxygen_observed_m3=c,oxygen_fitted_m3=fit['c'],flow_m3_s=fit['q'])))
  if all_heats:np.savez_compressed(LOG/'oxygen_replay_v1'/f'oxygen_spline_{h["heat"]}.npz',knots=fit['knots'],coefficients=fit['coefficients'],degree=3)
 if all_heats:
  pd.DataFrame(rows).to_csv(LOG/'oxygen_replay_v1/diagnostics.csv',index=False)
  pd.concat(signals,ignore_index=True).to_csv(LOG/'oxygen_replay_v1/selected_oxygen_signals.csv',index=False)
  save(LOG/'oxygen_replay_v1/solver_diagnostics.json',details)
  save(LOG/'oxygen_replay_v1/run.json',dict(status='PASS',script_sha256=digest(__file__),heats=len(heats),source_parameter_sha256=digest(OLD/'oxygen_smoothing_cv_v1/selected_parameters.json')))
 print(json.dumps(dict(status='PASS',heats=len(rows),diagnostics=rows),ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','all']);a=p.parse_args()
 if a.mode=='all':(LOG/'oxygen_replay_v1').mkdir(exist_ok=False)
 with threadpool_limits(limits=4):run(a.mode=='all')
