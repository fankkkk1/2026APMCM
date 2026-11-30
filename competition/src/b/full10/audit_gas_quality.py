from pathlib import Path
import pandas as pd,json
from refinement_common import load_heats,LOG,save,digest
from gas_quality import clean_gas,verify
def main():
 rows=[];repairs=[];blocks=[]
 for h in load_heats():
  for j,gas in enumerate(['CO2','CO']):
   for th in [4.,6.,8.]:
    for floor in [.02,.05,.1]:
     y,r,d=clean_gas(h['time_s'],h['gas'][:,j],th,floor)
     rows.append(dict(heat=h['heat'],gas=gas,threshold=th,scale_floor_m3_s=floor,**{k:v for k,v in d.items() if k!='blocks'}))
     if th==6 and floor==.05:
      repairs.extend(dict(heat=h['heat'],gas=gas,**x) for x in r)
      blocks.extend(dict(heat=h['heat'],gas=gas,start_time_s=float(h['time_s'][x['start_index']]),end_time_s=float(h['time_s'][x['end_index_exclusive']-1]),**x) for x in d['blocks'])
 pd.DataFrame(rows).to_csv(LOG/'gas_quality_sensitivity.csv',index=False)
 pd.DataFrame(repairs,columns=['heat','gas','index','time_s','original','replacement','robust_z','reason']).to_csv(LOG/'gas_repair_audit.csv',index=False)
 pd.DataFrame(blocks,columns=['heat','gas','start_index','end_index_exclusive','start_time_s','end_time_s','points','repaired','reason']).to_csv(LOG/'gas_candidate_blocks.csv',index=False)
 save(LOG/'gas_quality_audit.json',dict(status='PASS',synthetic_implementation_checks=verify(),main_repaired_points=len(repairs),primary_threshold=6,primary_scale_floor_m3_s=.05,
  statement='Rule-defined candidates, not error truth; preserve long/broad steps and both questioned tails. Q3 labels remain raw.',script_sha256=digest(__file__),helper_sha256=digest(Path(__file__).with_name('gas_quality.py'))))
 print(pd.DataFrame(rows).query('threshold==6 and scale_floor_m3_s==.05').to_string(index=False));print(verify())
if __name__=='__main__':main()
