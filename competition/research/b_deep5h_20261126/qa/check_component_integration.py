"""Verify component receipts remain bound to accepted actual research inputs."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,time
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'component_integration_v1';O.mkdir(exist_ok=False)
start=time.perf_counter()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def binding(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
def js(p):return json.loads(p.read_text(encoding='utf8'))
names=['P2_phase1_numeric','P2_phase2_numeric','P2_context_numeric','P2_DF_numeric','P2_figures_standalone','P2_clock_figure_component','P2_final_report_component','P2_reproduction_component']
manifests=[];refs=[]
def walk(d,origin):
 if isinstance(d,dict):
  if isinstance(d.get('path'),str)and isinstance(d.get('sha256'),str):refs.append(dict(d,origin=origin))
  for k,v in d.items():
   if k=='bound_input_manifest':manifests.append((origin,v))
   walk(v,origin)
 elif isinstance(d,list):
  for x in d:walk(x,origin)
for name in names:
 d=js(Q/(name+'.json'));assert d['status']=='PASS_COMPONENT';walk(d,name)
current={};originrefs=[]
for origin,row in manifests:
 p=R/row['path'];assert sha(p)==row['sha256']
 m=js(p)
 for path,h in m.items():
  assert isinstance(h,str)and len(h)==64
  originrefs.append(dict(path=path,sha256=h,origin=origin));current[str(Path(path))]=sha(R/path)
for x in refs:
 p=R/x['path'];assert sha(p)==x['sha256'],x
drift=[dict(x,current_sha256=current[str(Path(x['path']))])for x in originrefs if current[str(Path(x['path']))]!=x['sha256']]
ctx=js(Q/'P2_context_numeric.json')['postreview_clarification_addendum'];approved=[];bad=[]
for x in drift:
 if Path(x['path'])==Path(ctx['current_file']['path'])and x['sha256']==ctx['original_hash']and x['current_sha256']==ctx['current_file']['sha256']and ctx['status']=='PASS_CONDITIONAL':approved.append(x)
 else:bad.append(x)
record=dict(status='PASS_COMPONENT_INTEGRATION'if not bad else'FAIL_UNEXPLAINED_DRIFT',created_utc=datetime.now(timezone.utc).isoformat(),
 receipt_bindings=[binding(Q/(n+'.json'))for n in names],input_manifests=[dict(origin=o,**r)for o,r in manifests],
 unique_accepted_input_files=len(current),bound_input_references=len(originrefs),direct_receipt_bindings_verified=len(refs),
 accepted_postreview_clarification_changes=approved,unexplained_drift=bad,seconds=time.perf_counter()-start)
(O/'checks.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');assert not bad,bad
# Actual command receipt has explicit maps in addition to path/hash objects.
clock=js(S/'logs/repro/matlab_clock_execution.json');assert clock['record_type']=='actual_observed_MATLAB_execution_receipt'and clock['observed_terminal_completion']['exit_code']==0
assert clock['source_sha256']==sha(S/'src/package_evidence.py')
for field in ['inputs_sha256','outputs_sha256']:
 for path,h in clock[field].items():assert sha(R/path)==h,(field,path)
for x in clock['console_logs']:
 p=R/x['path'];assert sha(p)==x['sha256']and p.stat().st_size==x['bytes']==0 and x['empty']
for key in ['execution_environment','template']:
 x=clock[key];assert sha(R/x['path'])==x['sha256']
checks=dict(status='PASS_CLOCK_EXECUTION_PROVENANCE',receipt=binding(S/'logs/repro/matlab_clock_execution.json'),
 input_hashes_verified=len(clock['inputs_sha256']),output_hashes_verified=len(clock['outputs_sha256']),observed_session=clock['observed_terminal_completion']['session_id'],
 scope='Contemporaneous author observation of successful terminal completion is retained; empty logs are explicitly not the exit evidence; start/duration not invented.')
(O/'clock_execution_checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(record,ensure_ascii=False,indent=2));print(json.dumps(checks,ensure_ascii=False,indent=2))
