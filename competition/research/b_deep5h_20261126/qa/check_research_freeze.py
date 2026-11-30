"""Read-only verify the final research freeze after the independent P2 is signed."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,time
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
start=time.perf_counter();p=S/'research_manifest.json';m=json.loads(p.read_text(encoding='utf8'))
assert m['record_type']=='research_artifact_freeze'and m['artifact_count']==len(m['artifacts'])
paths=[x['path']for x in m['artifacts']];assert len(paths)==len(set(paths))and 'qa/P2.json'in [x.replace('\\','/')for x in paths]
size=0
for row in m['artifacts']:
 f=(S/row['path']).resolve();assert f.is_relative_to(S.resolve())and f.is_file()
 assert sha(f)==row['sha256']and f.stat().st_size==row['bytes'],row['path'];size+=f.stat().st_size
p2=json.loads((Q/'P2.json').read_text(encoding='utf8'));assert p2['status']=='PASS'
assert datetime.fromisoformat(m['created_utc'])>=datetime.fromisoformat(p2['reviewed_at_utc'])
previous=R/'competition/results/b_full10_20261126/delivery_manifest.json'
assert sha(previous)=='8875e4d08dbfea0e4fdf21d50b1da884bcb31b0647c3c30d0158463067a220ee'
assert m['frozen_previous_manifest']['sha256']==sha(previous)
old=json.loads(previous.read_text(encoding='utf8'))
for x in old['artifacts']:assert sha(R/x['path'])==x['sha256']
stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');out=Q/('postfreeze_'+stamp);out.mkdir(exist_ok=False)
receipt=dict(schema_version=1,record_type='independent_postfreeze_integrity_receipt',status='PASS_FREEZE_INTEGRITY',
 reviewed_at_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start,reviewer_task='/root/b_m1_review',
 research_manifest=bind(p),P2=bind(Q/'P2.json'),artifacts_verified=len(paths),bytes_verified=size,
 previous_manifest=bind(previous),previous_artifacts_verified=len(old['artifacts']),
 author_files_modified=False,limits=['Hash freeze integrity binds the research addendum P2 scope; it is not new estimator fitting, physical calibration or future competition manuscript/submission approval.',
 'This receipt is appended after freeze in a new QA directory; it does not mutate any frozen artifact.'])
(out/'checks.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(receipt,ensure_ascii=False,indent=2))
