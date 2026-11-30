"""Download read-only research evidence; never execute repository content."""
from pathlib import Path
from urllib.parse import quote
import concurrent.futures as cf
import hashlib
import json
import requests
import fitz

ROOT = Path(__file__).resolve().parent
PDFS = ROOT / 'pdfs'
TEXTS = ROOT / 'texts'
PDFS.mkdir(exist_ok=True)
TEXTS.mkdir(exist_ok=True)

items = []
def add(identifier, url, kind, **extra):
    items.append(dict(id=identifier, url=url, kind=kind, **extra))

add('APMCM2026-rules', 'https://www.apmcm.org/uploads/files/20261020/1792484391858628.pdf', 'official-rule')
add('APMCM-handbook', 'https://infadm.shisu.edu.cn/_upload/article/files/1a/6d/312853394ef48c833462a246ff52/94e5807d-a147-41dd-8efe-ba2fcca14f73.pdf', 'official-handbook-copy')
add('APMCM2021-A-2102970', 'https://raw.githubusercontent.com/sisuolv/2021--APMCM--First-Prize/master/Aapmcm2102970.pdf', 'paper', contest='APMCM', year=2021, problem='A', team='apmcm2102970', discovery='https://github.com/sisuolv/2021--APMCM--First-Prize')
for year, prob, num in [(2023,'A','092'),(2023,'B','226'),(2023,'C','050'),(2024,'A','016'),(2024,'B','159'),(2024,'C','038')]:
    relative = f'优秀论文/{year}/{year}-{prob}-{num}.pdf'
    add(f'CUMCM{year}-{prob}-{num}', 'https://raw.githubusercontent.com/Gaussio/CUMCM_ALL_Promblems-Papers/main/'+quote(relative), 'paper', contest='CUMCM',year=year,problem=prob,team=num, discovery='https://github.com/Gaussio/CUMCM_ALL_Promblems-Papers/blob/main/'+quote(relative))
for year,prob,team in [(2024,'A','2400996'),(2024,'C','2401298'),(2025,'C','2500759'),(2025,'F','2504223')]:
    relative=f'{year}/{prob}/{team}.pdf'
    add(f'MCMICM{year}-{prob}-{team}', 'https://raw.githubusercontent.com/Jackksonns/MCM-ICM-Outstanding-Papers/main/'+relative, 'paper',contest='MCM' if prob in 'ABC' else 'ICM',year=year,problem=prob,team=team, discovery='https://github.com/Jackksonns/MCM-ICM-Outstanding-Papers/blob/main/'+relative)
    contest='MCM' if prob in 'ABC' else 'ICM'
    add(f'COMAP{year}-{prob}-awards',f'https://www.contest.comap.com/undergraduate/contests/mcm/contests/{year}/results/{year}_{contest}_Problem_{prob}_Results.pdf','official-awards')
relative='good_material_2021-2024/2024年研究生数学建模竞赛优秀论文选/E/E24102870008.pdf'
add('GMCM2024-E-24102870008','https://raw.githubusercontent.com/You-yj/huawei-mathematical-modeling/main/'+quote(relative),'paper',contest='GMCM',year=2024,problem='E',team='E24102870008',discovery='https://github.com/You-yj/huawei-mathematical-modeling/blob/main/'+quote(relative))

def collect(item):
    target=PDFS/(item['id']+'.pdf')
    try:
        if not target.exists():
            r=requests.get(item['url'],timeout=90)
            r.raise_for_status()
            if not r.content.startswith(b'%PDF'): raise ValueError('Not a PDF; might be LFS pointer')
            target.write_bytes(r.content)
        data=target.read_bytes()
        doc=fitz.open(target)
        pages=[p.get_text(sort=True) for p in doc]
        (TEXTS/(item['id']+'.txt')).write_text('\n'.join(f'\n=== PDF PAGE {i+1} ===\n{t}' for i,t in enumerate(pages)),encoding='utf-8')
        return dict(item,status='ok',local=str(target.relative_to(ROOT.parent)),sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),pages=len(doc),text_characters=sum(map(len,pages)))
    except Exception as e:
        return dict(item,status='failed',error=str(e))

if __name__=='__main__':
    with cf.ThreadPoolExecutor(max_workers=7) as ex:
        results=list(ex.map(collect,items))
    (ROOT/'download_manifest.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    for row in results: print(json.dumps(row,ensure_ascii=False))
