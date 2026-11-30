"""Replace the user's desktop pair after successful compact-appendix review."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,hashlib,shutil,zipfile
import pymupdf

HERE=Path(__file__).resolve().parents[1];DESKTOP=Path('C:/Users/DELL/Desktop')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
qa=json.loads((HERE/'qa/W2.json').read_text(encoding='utf8'))
assert qa['status']=='PASS'
expected=json.loads((HERE/'evidence/baseline_desktop.json').read_text(encoding='utf8'))
for row in expected:
    assert sha(DESKTOP/row['name'])==row['sha256'],'Desktop changed during compaction'
    assert sha(HERE/'backups'/row['name'])==row['sha256']
files=json.loads((HERE/'qa/final_artifact_hashes.json').read_text(encoding='utf8'))
delivered=[]
for row in files:
    if row['name'].endswith('.docx'):continue
    source=HERE/row['name'];target=DESKTOP/row['name']
    assert sha(source)==row['sha256']
    shutil.copyfile(source,target)
    assert sha(target)==row['sha256']
    delivered.append(dict(path=str(target),sha256=row['sha256'],bytes=target.stat().st_size))
with pymupdf.open(DESKTOP/'Bapmcm26308942.pdf') as d:
    assert len(d)==175 and 'Page 175 of 175' in d[-1].get_text()
with zipfile.ZipFile(DESKTOP/'Bapmcm26308942fj.zip') as z:
    assert z.testzip() is None
    assert json.loads(z.read('PACKAGE_CONTENTS.json'))['paper_sha256']==sha(DESKTOP/'Bapmcm26308942.pdf')
receipt=dict(status='COMPLETE_LOCAL_COMPACT_APPENDIX_DELIVERY',completed_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
    before_pages=286,after_pages=175,pages_saved=111,reduction_percent=round(111/286*100,2),non_appendix_pages=25,
    unique_full_source_files=73,printed_source_lines=9213,all_original_source_paths=74,logical_source_lines=9400,
    exact_duplicate_alias=dict(section='B.2.63',full_source='B.2.67',lines=187),source_font_pt=8,
    independent_review='PASS',desktop_files=delivered,backup_directory=str(HERE/'backups'),uploaded=False)
(HERE/'delivery_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(receipt,ensure_ascii=False,indent=2))
