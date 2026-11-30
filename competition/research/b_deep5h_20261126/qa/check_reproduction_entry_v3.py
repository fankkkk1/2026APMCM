"""Clean-process CLI and read-only source-drift fault probes for the replay entry."""
from pathlib import Path
from datetime import datetime, timezone
import importlib.util,subprocess,sys,json,hashlib,time,shutil
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2];O=Q/'reproduce_entry_review_v3';O.mkdir(exist_ok=False)
SRC=S/'src/reproduce_research.py';start=time.perf_counter()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
source_before=sha(SRC);shutil.copy2(SRC,O/'reproduce_research_executed.py')
before=sorted(str(p)for p in S.parent.glob('b_deep5h_replay_*'))
command=[sys.executable,'-B','-X','utf8',str(SRC),'--refit','--plan']
result=subprocess.run(command,cwd=ROOT,text=True,encoding='utf8',capture_output=True)
(O/'plan.stdout.txt').write_text(result.stdout,encoding='utf8');(O/'plan.stderr.txt').write_text(result.stderr,encoding='utf8')
assert result.returncode==0
plan=json.loads(result.stdout);assert plan['mode']=='PLAN_ONLY'and len(plan['jobs'])==13
after=sorted(str(p)for p in S.parent.glob('b_deep5h_replay_*'));assert before==after
sys.path.insert(0,str(S/'src'))
spec=importlib.util.spec_from_file_location('qa_reproduce_entry',SRC);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
original_digest=module.digest;allgates=module.GATES.copy();actual_gates=module.gate_sources();faults=[]
fields=['source_snapshots','source_snapshot','inherited_source_snapshots','inherited_first_batch_source_snapshots','additional_inherited_dependency_snapshots']
for field in fields:
 candidates=[]
 for gate in allgates:
  record=json.loads((S/'qa'/(gate+'.json')).read_text(encoding='utf8'));rows=record.get(field,[])
  if isinstance(rows,dict):rows=[rows]
  if rows:candidates.append((gate,rows[0]))
 assert candidates,field
 gate,row=candidates[-1];target=(ROOT/row['path']).resolve()
 module.GATES=[gate]
 module.digest=lambda p,t=target: '0'*64 if Path(p).resolve()==t else original_digest(p)
 try:module.gate_sources()
 except AssertionError as exc:
  assert 'Bound source changed'in str(exc);faults.append(dict(field=field,gate=gate,path=row['path'],rejected=True))
 else:raise AssertionError('Source hash fault silently accepted: '+field)
module.digest=original_digest;module.GATES=allgates
assert sha(SRC)==source_before
record=dict(status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start,
 source_sha256=source_before,plan_command=command,plan_exit_code=result.returncode,plan_jobs=13,no_replay_directory_created=True,
 actual_bound_sources_by_gate=actual_gates,read_only_digest_faults=faults,author_files_modified=False,
 scopes=['Plan lists numerical jobs only and performs no fit/copy; with-figures is a separate flag, not a promise that this plan executed figures.',
 'Default non-fast audit re-scores saved prediction CSVs and checks frozen/source provenance; it does not refit models, identify physical truth or independently revalidate all non-prediction study metrics.',
 'Full --refit has been statically inspected, not executed in this QA. It writes a new sibling, copies source/contracts/gates and marks gates as inherited; it is not a new independent acceptance.',
 'The current fixed implementation rejects singular, plural and declared inherited source drift; no author file was corrupted to run these probes.'])
(O/'checks.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(record,ensure_ascii=False,indent=2),flush=True)

