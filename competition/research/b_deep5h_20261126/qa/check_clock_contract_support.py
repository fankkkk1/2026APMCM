"""Read-only support/feature contract check using the frozen clock helpers."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
import pandas as pd

QA=Path(__file__).resolve().parent
STAGE=QA.parent
ROOT=STAGE.parents[2]
sys.path.insert(0,str(ROOT/'competition/src/b/full10'))
import refinement_clock as clock
import transport_clock_study as helper
from refinement_common import load_heats

heats=load_heats();rows=[]
for h in heats:
    drops=np.flatnonzero(np.diff(h['oxygen_m3'])<0)+1
    assert len(drops)==0
    envelope=np.maximum.accumulate(h['oxygen_m3'])
    assert np.array_equal(envelope,h['oxygen_m3'])
    state=helper.optical_state(h)
    rows.append({'heat':h['heat'],'counter_drop_rows':drops.tolist(),'state_columns':state.shape[1],'state_dtype':str(state.dtype)})
x,y,g,v,u,support=helper.assemble(heats,clock.CANDIDATES)
assert len(clock.CANDIDATES)==24 and len(y)==10785
old=ROOT/'competition/logs/repro/b_full10_20261126/clock_expanded_v2'
prior=pd.read_csv(old/'oof_predictions.csv',float_precision='round_trip')
prior=prior.loc[prior.model=='zero_clock'].sort_values(['heat','receipt_time_s'])
order=np.lexsort((v,g))
assert np.array_equal(prior.heat.to_numpy(),g[order])
assert np.array_equal(prior.receipt_time_s.to_numpy(),v[order])
assert np.array_equal(prior[['co2_true','co_true']].to_numpy(),y[order])
assert support==json.loads((old/'common_support.json').read_text(encoding='utf8'))
for candidate,source in u.items():
 assert np.isfinite(source).all() and np.all(source>=10) and np.all(source<=v)
 assert x[candidate].shape==(10785,rows[0]['state_columns'])
 assert np.isfinite(x[candidate]).all()
result={
 'scope':'Frozen helper/input/support contract check only; no HGB fitting or new D implementation.',
 'status':'PASS', 'candidate_count':24,'receiving_rows':10785,'labels_and_receipt_keys_equal_prior':True,
 'state_columns':rows[0]['state_columns'],'source_plus_receiver_process_columns':rows[0]['state_columns']+2,
 'per_heat':rows,'support':support,
 'frozen_helper_sha256':hashlib.sha256(Path(helper.__file__).read_bytes()).hexdigest(),
 'frozen_clock_sha256':hashlib.sha256(Path(clock.__file__).read_bytes()).hexdigest(),
 'old_predictions_sha256':hashlib.sha256((old/'oof_predictions.csv').read_bytes()).hexdigest()
}
(QA/'clock_contract_support_checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
print(json.dumps(result,indent=2))
