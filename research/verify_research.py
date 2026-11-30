"""Mechanical evidence checks for the two research deliverables."""
from pathlib import Path
import hashlib,json,re,zipfile,io
from datetime import datetime
import pymupdf as fitz
from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'research'
QA=R/'qa';QA.mkdir(exist_ok=True)
manifest=json.loads((R/'download_manifest.json').read_text(encoding='utf-8'))
byid={x['id']:x for x in manifest}
specs=[
 ('S01','APMCM2021-A-2102970','A','First Prize','APMCM2021-final-awards',1,[1,2,3,4,5,8,10,12,13,14,15,16,18,19,20,21]),
 ('S02','APMCM2025-A-25302425','A','First Prize','APMCM2025-final-awards',2,[1,2,3,4,7,8,22,25,26,27,28,29]),
 ('S03','APMCM2025-B-25304268','A','First Prize','APMCM2025-final-awards',3,[1,2,3,14,31,32,33,34,35,36]),
 ('S04','APMCM2025-C-25301412','A','First Prize','APMCM2025-final-awards',1,[1,2,3,6,8,9,10,14,18,23,24,25,26,27]),
 ('S05','CUMCM2023-A-092','C','未核实具体奖级',None,None,[1,2,3,4,19,20,26,31,32,33,34]),
 ('S06','CUMCM2023-B-226','C','未核实具体奖级',None,None,[1,2,3,4,16,17,20,21,25,26,27]),
 ('S07','CUMCM2023-C-050','C','未核实具体奖级',None,None,[1,2,3,13,14,15,16,21,22,23,26,27]),
 ('S08','MCMICM2024-A-2400996','A','Outstanding Winner','COMAP2024-A-awards',2,[1,2,20,22]),
 ('S09','MCMICM2024-C-2401298','A','Outstanding Winner','COMAP2024-C-awards',2,[1,2,21,23]),
 ('S10','MCMICM2025-C-2500759','A','Outstanding Winner','COMAP2025-C-awards',2,[1,2,22,24]),
 ('S11','MCMICM2025-F-2504223','A','Outstanding Winner','COMAP2025-F-awards',2,[1,2,3,4,5,11,12,13,14,18,19,20,21,22,23,25]),
 ('S12','GMCM2024-E-24102870008','A','一等奖','GMCM2024-official-awards.zip',None,[1,2,3,4,5,24,29,36,37,46,51,58,59,60,61,62]),
]
errors=[];checks=[];samples=[]
def check(label,ok,**detail):
    checks.append(dict(check=label,passed=bool(ok),**detail))
    if not ok:errors.append(label)

for item in manifest:
    if item['status']!='ok':continue
    p=ROOT/item['local']
    check('file-hash:'+item['id'],p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256'])

for sid,identifier,grade,award,aid,page,pages in specs:
    entry=byid[identifier];paper=fitz.open(ROOT/entry['local'])
    check('page-bounds:'+sid,all(1<=p<=len(paper) for p in pages))
    sample=dict(sample_id=sid,paper_id=identifier,grade=grade,award=award,pdf=entry['local'],sha256=entry['sha256'],pages=entry['pages'],reviewed_pdf_pages=pages,reading_scope='targeted structural reading; no code execution or numerical reproduction',discovery=entry['discovery'])
    if page:
        a=byid[aid];adoc=fitz.open(ROOT/a['local']);t=adoc[page-1].get_text()
        team=entry['team'];at=t.find(team)
        check('award-control-id:'+sid,at>=0)
        snippet=t[max(0,at-100):at+350] if at>=0 else ''
        check('award-designation-near-id:'+sid,award in snippet)
        sample['award_evidence']=dict(source=aid,url=a['url'],pdf_page=page,control_id=team,text_snippet=snippet)
    elif sid=='S12':
        zpath=R/'sources/GMCM2024-official-awards.zip';z=zipfile.ZipFile(zpath)
        wb=load_workbook(io.BytesIO(z.read('E.xlsx')),read_only=True,data_only=True);ws=wb['Sheet1'];rows=list(ws.iter_rows(values_only=True));matches=[(i+1,row) for i,row in enumerate(rows) if '24102870008' in map(str,row)]
        check('gmcm-official-match',len(matches)==1 and '一等奖' in matches[0][1])
        sample['award_evidence']=dict(source='https://cpipc.acge.org.cn/sysFile/downFile.do?fileId=abd16bd78d104b84b22d73b05a8e9cc2',archive_sha256=hashlib.sha256(zpath.read_bytes()).hexdigest(),member='E.xlsx',sheet='Sheet1',row=matches[0][0],values=list(matches[0][1]))
        sample['award_workbook_audit']=dict(max_row=ws.max_row,actual_rows=len(rows),first_row=list(rows[0]),last_row=list(rows[-1]),header_inference='none; raw worksheet rows preserved')
    else:sample['award_evidence']='not independently verified; excluded from verified-award count'
    samples.append(sample)

check('sample-count',len(samples)==12)
check('verified-award-count',sum(s['grade']=='A' for s in samples)==9)
check('official-duration',(datetime(2026,11,30,9)-datetime(2026,11,26,6)).total_seconds()/3600==99)
document_hashes={}
for filename in ['题目分析报告.md','术语表格.md']:
    p=ROOT/filename;txt=p.read_text(encoding='utf-8');document_hashes[filename]=hashlib.sha256(p.read_bytes()).hexdigest()
    check('nonempty:'+filename,len(txt)>1000)
    check('no-latex-delimiters:'+filename,'$$' not in txt and '\\(' not in txt and '\\[' not in txt)
    for target in re.findall(r'\]\(([^)]+)\)',txt):
        if not re.match(r'https?://',target):check('local-link:'+target,(ROOT/target).exists())
    expanded=txt
    for left,right in re.findall(r'S(\d{2})[–—-]S(\d{2})',txt):
        expanded+=' '+ ' '.join(f'S{n:02}' for n in range(int(left),int(right)+1))
    for sample in samples:check('sample-referenced:'+filename+':'+sample['sample_id'],sample['sample_id'] in expanded)

(R/'sample_review.json').write_text(json.dumps(samples,ensure_ascii=False,indent=2),encoding='utf-8')
result=dict(status='PASS' if not errors else 'FAIL',date='2026-11-16 Asia/Shanghai',document_sha256=document_hashes,checked=len(checks),samples=12,official_award_matches=9,structure_only_award_unverified=3,errors=errors,checks=checks,limitations=['targeted reading, not full paper audit or numerical reproduction','APMCM 2025 handbook excerpts may omit original appendices','no 2026 November English problem statement yet','hybrid theoretical search returned no usable records; excluded as evidence'])
(QA/'author_check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='checks'},ensure_ascii=False,indent=2))
raise SystemExit(1 if errors else 0)
