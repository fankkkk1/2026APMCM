"""Update only the support package's companion PDF hash after formatting."""
from pathlib import Path
import json,shutil,hashlib,importlib.util,zipfile

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
BASE=ROOT/'competition/submission/desktop_package_20261129'
STAGE=HERE/'support_contents'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if not STAGE.exists():shutil.copytree(BASE/'contents',STAGE)
paper=HERE/'Bapmcm26308942.pdf';package=STAGE/'PACKAGE_CONTENTS.json'
shutil.copy2(BASE/'contents/PACKAGE_CONTENTS.json',package)
metadata=json.loads(package.read_text(encoding='utf8'));before=metadata['paper_sha256']
metadata['paper_sha256']=sha(paper)
package.write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf8')
entries=json.loads((BASE/'whitelist.json').read_text(encoding='utf8'))
for entry in entries:
    p=STAGE/entry['path']
    if entry['path']=='PACKAGE_CONTENTS.json':entry.update(sha256=sha(p),bytes=p.stat().st_size)
    else:assert sha(p)==entry['sha256']
spec=importlib.util.spec_from_file_location('existing_submission',ROOT/'competition/tools/submission.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
target=HERE/'Bapmcm26308942fj.zip';result=module.make_support(STAGE,entries,target)
assert target.stat().st_size<200_000_000
with zipfile.ZipFile(BASE/'Bapmcm26308942fj.zip') as old,zipfile.ZipFile(target) as new:
    assert old.namelist()==new.namelist()
    changed=[p for p in old.namelist() if old.read(p)!=new.read(p)]
    assert changed==['PACKAGE_CONTENTS.json','MANIFEST.sha256.json'],changed
report=dict(status='PASS',source_zip_sha256=sha(BASE/'Bapmcm26308942fj.zip'),
    old_companion_pdf_sha256=before,new_companion_pdf_sha256=sha(paper),
    new_zip_sha256=sha(target),new_zip_bytes=target.stat().st_size,changed_members=changed,
    all_scientific_payload_members_byte_identical=True,**result)
(HERE/'qa/support_update.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
