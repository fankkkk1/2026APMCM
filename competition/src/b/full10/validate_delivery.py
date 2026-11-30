"""Read-only final hash and semantic validation of the completed analysis."""
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
import pymupdf as fitz
from refinement_common import ROOT,LOG,load_heats,digest
def main():
 p=ROOT/'competition/results/b_full10_20261126/delivery_manifest.json';m=json.loads(p.read_text(encoding='utf8'));fail=[]
 for row in m['artifacts']+m['inputs']:
  q=ROOT/row['path']
  if not q.is_file() or digest(q)!=row['sha256']:fail.append(row['path'])
 if fail:raise AssertionError('Missing or changed artifact: '+str(fail))
 heats=load_heats();assert len(heats)==10 and sum(len(h['time_s']) for h in heats)==13589
 d=pd.read_csv(ROOT/'competition/results/b_full10_20261126/continuous_signals_10heats.csv');assert len(d)==13589 and d.heat.nunique()==10
 for _,r in d.groupby('heat'):
  r=r.sort_values('time_s');assert np.all(np.diff(r.C_m3)>=-1e-8) and np.all(r.q_m3_s>=-1e-10) and np.all(r[['co2_fit','co_fit']].to_numpy()>=0) and np.all(np.diff(r[['G_co2_m3','G_co_m3']].to_numpy(),axis=0)>=-1e-8)
 d=pd.read_csv(ROOT/'competition/results/b_full10_20261126/prediction_curves_all10_primary.csv');assert len(d)==40767 and not d.duplicated(['heat','input_setting','target_time_s']).any()
 assert all(len(g)==13589 for _,g in d.groupby('input_setting')) and np.isfinite(d[['co2_pred','co_pred']]).all().all()
 for pdf in m['final_pdfs']:
  with fitz.open(ROOT/pdf['path']) as doc:
   assert len(doc)==pdf['pages'] and not doc.is_encrypted
   assert all(len(p.get_text().strip())>0 or len(p.get_images())>0 for p in doc)
 render=json.loads((LOG/'render_v4.json').read_text());assert all(r['returncode']==0 and not r['stderr'] for r in render)
 print(json.dumps(dict(status='PASS',artifacts=len(m['artifacts']),inputs=len(m['inputs']),heats=10,labeled_rows=13589,primary_oof_rows=40767,PDF_pages=[p['pages'] for p in m['final_pdfs']],figure_acceptance=m['figure_acceptance'],note='This validates hashes, saved-result semantics and rendered artifacts. It does not silently claim all regressors were refitted by this check.'),ensure_ascii=False,indent=2),flush=True)
if __name__=='__main__':main()
