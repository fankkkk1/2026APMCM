"""Read-only source archive inventory and PDF text indexing; never execute attachments."""
from __future__ import annotations
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import zipfile
import pymupdf as fitz

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]
ARCHIVE=Path(r'C:\Users\DELL\xwechat_files\wxid_zljaywzaonhf22_c9f7\msg\file\2026-11\APMCM亚太地区大学生数学建模竞赛历年优秀论文.zip')


def write_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    for name in ['sources','extracted','previews','notes','qa']:(ROOT/name).mkdir(exist_ok=True)
    before=ROOT/'project_before.json'
    if not before.exists():
        snapshot={}
        for rel in ['AGENTS.md','README.md','competition/写作规定.md','competition/建模规定.md','competition/代码与复现规定.md','competition/绘图规定.md']:
            data=(PROJECT/rel).read_bytes()
            snapshot[rel]={'sha256':hashlib.sha256(data).hexdigest(),'text':data.decode('utf-8-sig')}
        write_json(before,snapshot)
    archive_hash=hashlib.file_digest(ARCHIVE.open('rb'),'sha256').hexdigest()
    papers=[];entries=[]
    with zipfile.ZipFile(ARCHIVE) as z:
        for i,entry in enumerate(z.infolist()):
            entries.append({'index':i,'name':entry.filename,'bytes':entry.file_size,'crc32':f'{entry.CRC:08x}','directory':entry.is_dir()})
            if entry.is_dir():continue
            if Path(entry.filename).suffix.lower()!='.pdf':raise ValueError('Unexpected non-PDF file')
            match=re.search(r'(20\d\d)年([A-Z])题',entry.filename)
            if not match:raise ValueError('Unrecognized source label')
            sid=match[1]+'_'+match[2]
            payload=z.read(entry)
            target=ROOT/'sources'/(sid+'.pdf')
            if target.exists() and target.read_bytes()!=payload:raise ValueError('Existing source differs')
            if not target.exists():target.write_bytes(payload)
            pages=[]
            with fitz.open(target) as doc:
                metadata=doc.metadata
                attached=doc.embfile_names()
                for number,page in enumerate(doc,1):
                    text=page.get_text(sort=True)
                    pages.append({'physical_page_1based':number,'width_pt':page.rect.width,'height_pt':page.rect.height,'text':text,'characters':len(text)})
            write_json(ROOT/'extracted'/(sid+'.pages.json'),pages)
            (ROOT/'extracted'/(sid+'.txt')).write_text('\n\n'.join(f'===== {sid} PHYSICAL PAGE {x["physical_page_1based"]} =====\n{x["text"]}' for x in pages),encoding='utf-8')
            row={'id':sid,'year_from_filename':int(match[1]),'problem_from_filename':match[2],
                 'archive_entry':entry.filename,'local_path':'sources/'+sid+'.pdf',
                 'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),
                 'page_count':len(pages),'text_characters':sum(x['characters'] for x in pages),
                 'low_text_pages':[x['physical_page_1based'] for x in pages if x['characters']<80],
                 'embedded_file_names':attached,'metadata':metadata,
                 'extracted_path':'extracted/'+sid+'.pages.json',
                 'reading_status':'indexed_not_yet_reviewed','award_status':'User-supplied excellent-paper collection; award level and official provenance not independently verified'}
            papers.append(row)
            print(json.dumps({'id':sid,'pages':len(pages),'characters':row['text_characters'],'low_text_pages':row['low_text_pages'],'embedded_files':attached,'opening':pages[0]['text'][:1550]},ensure_ascii=False),flush=True)
    manifest={'created_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'source_archive':str(ARCHIVE),
              'archive_sha256':archive_hash,'archive_bytes':ARCHIVE.stat().st_size,'entries':entries,
              'counts':{'all_entries':len(entries),'pdf_files':len(papers),'pdf_pages':sum(x['page_count'] for x in papers),'by_year':dict(Counter(x['year_from_filename'] for x in papers))},
              'scope':'Text extraction is indexing, not proof of full reading or result reproduction. No external code executed.',
              'papers':papers}
    write_json(ROOT/'archive_manifest.json',manifest)
    print(json.dumps(manifest['counts'],ensure_ascii=False))


if __name__=='__main__':main()
