"""Read-only API checks on all ten labeled heat archives using only inference inputs."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
import joblib
from threadpoolctl import threadpool_limits
base=Path('competition/research/b_integrated_20261126')
sys.path.insert(0,str(base/'src'))
import integrated_q3 as q3
from refinement_featurebank import external93
model_file=base/'results/full_v1/new_heat_models.joblib'
bundle=joblib.load(model_file)
datasets=json.loads(Path('competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
widths=list(range(1,22)); checks=[]; maxerr=0.
with threadpool_limits(limits=2):
 for row in datasets:
  with np.load(row['path']) as z: raw={k:z[k] for k in ('wavelength_nm','intensity','oxygen_m3','time_s')}
  main=q3.predict_heat(raw,bundle)['contrasts6']
  reduced={k:v for k,v in raw.items() if k!='oxygen_m3'}
  try:
   q3.predict_heat(reduced,bundle);raise AssertionError('Entry point behavior differs from reviewed revision')
  except KeyError as e:assert e.args==('oxygen_m3',)
  def pure(h):
   state=external93(h)[:,82:88]
   return np.maximum(np.column_stack([m.predict(state) for m in bundle['models']['contrasts6']]),0.)
  full=pure(reduced);np.testing.assert_array_equal(full,main,strict=True)
  for length in widths+[101,len(full)]:
   prefix={k:v if k=='wavelength_nm' else v[:length] for k,v in reduced.items()}
   actual=pure(prefix);np.testing.assert_array_equal(actual,full[:length],strict=True)
  checks.append((row['heat'],len(full),len(widths)+2));maxerr=max(maxerr,float(np.max(abs(full-main))))
print('replayed',sum(n for _,n,_ in checks),'two-gas predictions,',len(checks),'heats; per-heat prefix checks',checks)
print('direct no-oxygen inference through the two existing optical estimators compared to their complete-input output: max absolute difference',maxerr)
print('current predict_heat() without oxygen_m3 raises KeyError on all ten heats.')
