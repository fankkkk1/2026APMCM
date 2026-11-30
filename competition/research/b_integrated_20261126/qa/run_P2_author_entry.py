from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib,subprocess,time
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'p2_result_v1';O.mkdir(exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def js(p):return json.loads(p.read_text(encoding='utf8'))
start=time.perf_counter();gate=js(Q/'P1.json');assert gate['status']=='PASS'
for x in gate['source_snapshots']+gate['inherited_source_snapshots']:assert sha(R/x['path'])==x['sha256']
frozen=[]
for p,base in [(R/'competition/results/b_full10_20261126/delivery_manifest.json',R),(R/'competition/research/b_deep5h_20261126/research_manifest.json',R/'competition/research/b_deep5h_20261126')]:
 for x in js(p)['artifacts']:
  f=base/x['path'];assert sha(f)==x['sha256'];frozen.append((f,x['sha256']))
cmd=[sys.executable,'-B','-X','utf8',str(S/'src/integrated_q3.py'),'full','--output','full_qc_v1']
z=subprocess.run(cmd,cwd=R,capture_output=True,text=True,encoding='utf8')
(O/'author_full_entry.stdout.txt').write_text(z.stdout,encoding='utf8');(O/'author_full_entry.stderr.txt').write_text(z.stderr,encoding='utf8')
assert z.returncode==0,z.stderr
for f,h in frozen:assert sha(f)==h
for x in gate['source_snapshots']+gate['inherited_source_snapshots']:assert sha(R/x['path'])==x['sha256']
record=dict(status='PASS_FULL_ENTRY_REPLAY',command=cmd,exit_code=z.returncode,seconds_including_freeze_checks=time.perf_counter()-start,
 completed_utc=datetime.now(timezone.utc).isoformat(),frozen_listed_artifacts_unchanged_before_after=len(frozen),
 source_sha256=sha(S/'src/integrated_q3.py'),actual_run=js(S/'results/full_qc_v1/run.json'))
(O/'author_entry_checks.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in record.items()if k!='actual_run'},ensure_ascii=False,indent=2))
