"""Add the strongest C-only baseline on unchanged common receiver targets.
The previous 54/16/70/mean predictions are copied without numerical changes.
"""
import argparse,time
import numpy as np,pandas as pd
from threadpoolctl import threadpool_limits
from refinement_common import load_heats,assemble,LOG,output_dir,save,digest
from refinement_prediction import fit_predict,add_result,aggregate

def run(smoke=False):
 started=time.perf_counter();heats=load_heats();rows=[];pred=[];notes=[]
 for H in ([60] if smoke else [0,10,20,30,40,60]):
  x,y,g,o,v,q=assemble(heats,{},{} ,'oxygen',0,H,common=True)
  assert len(y)==12389 and np.allclose(v-o,H) and len(set(g))==10
  for held in (['6B03205'] if smoke else sorted(set(g))):
   test=g==held;train=~test;assert len(set(g[train]))==9
   pp,ws=fit_predict('HGB',x[train],y[train],x[test]);notes.extend(ws)
   add_result(rows,pred,'common_target_horizon_H0_filter','HGB','oxygen',H,held,0,None,y[test],pp,v[test],o[test],q[test],'full')
 if notes:raise RuntimeError(notes)
 if smoke:
  print(dict(status='PASS',receiving_targets=12389,training_heats=9,held_out='6B03205',H=60,all_input_times_before_target=True),flush=True);return
 out=output_dir('common_horizon_v2');source=LOG/'common_horizon_v1';oldrows=pd.read_csv(source/'per_heat_metrics.csv');oldpred=pd.read_csv(source/'oof_predictions.csv')
 allrows=pd.concat([oldrows,pd.DataFrame(rows)],ignore_index=True);allpred=pd.concat([oldpred,*pred],ignore_index=True)
 assert not allpred.duplicated(['budget','heat','horizon_s','target_time_s']).any()
 allrows.to_csv(out/'per_heat_metrics.csv',index=False);allpred.to_csv(out/'oof_predictions.csv',index=False);aggregate(allrows.to_dict('records'),out)
 save(out/'run.json',dict(status='complete',seconds=time.perf_counter()-started,warnings=[],source_run='common_horizon_v1',inherited_prediction_sha256=digest(source/'oof_predictions.csv'),script_sha256=digest(__file__),support='All five input/baseline settings and all H use identical12389receiver targets',scope='Adds predeclared strongest C-only baseline without changing earlier predictions'))
 print(dict(status='PASS',rows=len(allpred),settings=5,horizons=6),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','all']);a=p.parse_args()
 with threadpool_limits(limits=4):run(a.mode=='smoke')
