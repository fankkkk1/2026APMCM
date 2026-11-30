from pathlib import Path
from urllib.parse import urljoin
import json,requests,hashlib,re
from bs4 import BeautifulSoup
import pymupdf as fitz
from collect_sources import ROOT,collect

manifest=json.loads((ROOT/'download_manifest.json').read_text(encoding='utf-8'))
for identifier,url in [('APMCM2021-final-page','https://www.apmcm.org/detail/2431'),('APMCM2025-final-page','https://www.apmcm.org/detail/2501')]:
    r=requests.get(url,timeout=40);r.raise_for_status();r.encoding='utf-8'
    (ROOT/'sources'/f'{identifier}.html').write_text(r.text,encoding='utf-8')
    soup=BeautifulSoup(r.text,'html.parser')
    (ROOT/'sources'/f'{identifier}.txt').write_text(soup.get_text(' ',strip=True),encoding='utf-8')
    links=[dict(text=a.get_text(' ',strip=True),url=urljoin(url,a['href'])) for a in soup.select('a[href]')]
    (ROOT/'sources'/f'{identifier}-links.json').write_text(json.dumps(links,ensure_ascii=False,indent=2),encoding='utf-8')
    for link in links:
        if '本科组' in link['text'] and '.pdf' in link['url']:
            row=collect(dict(id=identifier.replace('-page','-awards'),url=link['url'],kind='official-awards'))
            manifest.append(row);print(json.dumps(row,ensure_ascii=False))

source=fitz.open(ROOT/'pdfs/APMCM-handbook.pdf')
for problem,team,start,end in [('A','25302425',67,95),('B','25304268',96,131),('C','25301412',132,158)]:
    identifier=f'APMCM2025-{problem}-{team}'
    target=ROOT/'pdfs'/f'{identifier}.pdf'
    out=fitz.open();out.insert_pdf(source,from_page=start-1,to_page=end-1);out.save(target);out.close()
    doc=fitz.open(target)
    (ROOT/'texts'/f'{identifier}.txt').write_text('\n'.join(f'\n=== PDF PAGE {i+1}; HANDBOOK PAGE {start+i} ===\n'+p.get_text(sort=True) for i,p in enumerate(doc)),encoding='utf-8')
    row=dict(id=identifier,contest='APMCM',year=2025,problem=problem,team='apmcm'+team,kind='paper',status='ok',local=str(target.relative_to(ROOT.parent)),url='https://infadm.shisu.edu.cn/_upload/article/files/1a/6d/312853394ef48c833462a246ff52/94e5807d-a147-41dd-8efe-ba2fcca14f73.pdf',discovery='https://infadm.shisu.edu.cn/_s107/3d/92/c6353a212370/page.psp',source_id='APMCM-handbook',source_pdf_pages=[start,end],sha256=hashlib.sha256(target.read_bytes()).hexdigest(),bytes=target.stat().st_size,pages=len(doc),text_characters=sum(len(p.get_text()) for p in doc))
    manifest.append(row);print(json.dumps(row,ensure_ascii=False))
unique={x['id']:x for x in manifest}
(ROOT/'download_manifest.json').write_text(json.dumps(list(unique.values()),ensure_ascii=False,indent=2),encoding='utf-8')
for aid,teams in [('APMCM2021-final-awards',['apmcm2102970']),('APMCM2025-final-awards',['apmcm25302425','apmcm25304268','apmcm25301412'])]:
    path=ROOT/'pdfs'/f'{aid}.pdf'
    if not path.exists():continue
    d=fitz.open(path)
    for team in teams:
        for i,p in enumerate(d):
            text=p.get_text()
            if team in text:
                pos=text.index(team);print('MATCH',aid,'PDF page',i+1,repr(text[max(0,pos-250):pos+350]));break
