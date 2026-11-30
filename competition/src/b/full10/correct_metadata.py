"""Preserve exact executed sources, then correct legacy heat-count prose only."""
from pathlib import Path
import json,shutil,subprocess,sys,ast
from refinement_common import ROOT,LOG,save,digest
def main():
 old=json.loads((LOG/'code_adaptation.json').read_text());snap=LOG/'snapshots/full10_execution_v1';snap.mkdir(exist_ok=False)
 shutil.copy2(LOG/'code_adaptation.json',snap/'code_adaptation.json')
 before={}
 for row in old['files']:
  p=ROOT/row['adapted'];assert digest(p)==row['adapted_sha256'];shutil.copy2(p,snap/p.name);before[p.name]=p.read_text(encoding='utf8')
 command=[sys.executable,'-B','-X','utf8',str(ROOT/'competition/src/b/prepare_full10_code.py')]
 subprocess.run(command,cwd=ROOT,check=True)
 allowed={'not a nine-heat final performance estimate':'not a whole-study final performance estimate','nine heats reused across studies':'ten labeled heats in this update; nine had prior repeated development','nine outer held-out heats':'ten outer held-out heats'}
 changed=[]
 for name,original in before.items():
  expected=original
  for a,b in allowed.items():expected=expected.replace(a,b)
  p=ROOT/'competition/src/b/full10'/name;current=p.read_text(encoding='utf8')
  if current!=expected:raise AssertionError('Numerical source changed while correcting prose: '+name)
  if current!=original:changed.append(dict(file=p.relative_to(ROOT).as_posix(),executed_snapshot=(snap/name).relative_to(ROOT).as_posix(),executed_sha256=digest(snap/name),current_sha256=digest(p)))
 corrected=[]
 for folder in ['causal_coarse_v1','common_horizon_v1']:
  p=LOG/folder/'run.json';r=json.loads(p.read_text());r['execution_code_snapshot']=(snap/'refinement_prediction.py').relative_to(ROOT).as_posix()
  if 'scope' in r:
   r['original_scope_metadata']=r['scope']
   for a,b in allowed.items():r['scope']=r['scope'].replace(a,b)
  r['scope_correction']='Heat-count description only; no fit, prediction or score changed.';save(p,r);corrected.append(p.relative_to(ROOT).as_posix())
 save(LOG/'metadata_corrections.json',dict(status='PASS',numerical_logic_unchanged=True,changed_source_prose=changed,corrected_run_records=corrected,script_sha256=digest(__file__)))
 print(dict(status='PASS',source_prose_files=len(changed),fits_recomputed=False),flush=True)
if __name__=='__main__':main()
