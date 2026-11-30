"""Independent read-only archive inventory QA. Does not execute paper code."""
from pathlib import Path
from collections import Counter
import datetime as dt
import hashlib
import json
import re
import zipfile

import fitz
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parent.parent
PROJECT=ROOT.parents[1]
OUT=ROOT/'qa/inventory_review.json'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest_path=ROOT/'archive_manifest.json'
manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
archive=Path(manifest['source_archive'])
assert archive.stat().st_size==manifest['archive_bytes'] and sha(archive)==manifest['archive_sha256']
papers=manifest['papers'];assert len(papers)==16
assert len({p['id'] for p in papers})==len(papers)
assert len({p['archive_entry'] for p in papers})==len(papers)
by_name={p['archive_entry']:p for p in papers}
year_counts=Counter(p['year_from_filename'] for p in papers)
assert dict(year_counts)=={2022:5,2023:3,2024:4,2025:4}
all_expected=[];checks=[];header_rows=[]
with zipfile.ZipFile(archive) as z:
    entries=z.infolist()
    assert len(entries)==21 and sum(e.is_dir() for e in entries)==5
    assert all(e.is_dir() or Path(e.filename).suffix.lower()=='.pdf' for e in entries)
    for i,e in enumerate(entries):
        entry={'index':i,'name':e.filename,'bytes':e.file_size,'crc32':f'{e.CRC:08x}','directory':e.is_dir()}
        assert entry==manifest['entries'][i]
        if e.is_dir():continue
        p=by_name[e.filename];path=ROOT/p['local_path']
        payload=z.read(e) # ZIP reader checks the stored CRC; contents are never executed.
        digest=hashlib.sha256(payload).hexdigest()
        assert digest==sha(path)==p['sha256'] and len(payload)==path.stat().st_size==p['bytes']
        all_expected.append(path.resolve())
        extracted=ROOT/p['extracted_path']
        pages=json.loads(extracted.read_text(encoding='utf-8'))
        assert len(pages)==p['page_count']
        assert [r['physical_page_1based'] for r in pages]==list(range(1,len(pages)+1))
        assert all(len(r['text'])==r['characters'] for r in pages)
        assert sum(r['characters'] for r in pages)==p['text_characters']
        assert [r['physical_page_1based'] for r in pages if r['characters']<80]==p['low_text_pages']
        expected_text='\n\n'.join(f"===== {p['id']} PHYSICAL PAGE {r['physical_page_1based']} =====\n{r['text']}" for r in pages)
        flat=ROOT/'extracted'/f"{p['id']}.txt"
        assert flat.read_text(encoding='utf-8')==expected_text
        reader=PdfReader(path,strict=False)
        assert len(reader.pages)==len(pages)
        pypdf_attachments=list(reader.attachments)
        with fitz.open(path) as document:
            assert len(document)==len(pages)
            attachments=document.embfile_names()
            assert attachments==p['embedded_file_names']==[] and pypdf_attachments==[]
            sample=sorted({0,len(pages)//2,len(pages)-1})
            for k in sample:
                page=document[k]
                assert page.get_text(sort=True)==pages[k]['text']
                assert page.rect.width==pages[k]['width_pt'] and page.rect.height==pages[k]['height_pt']
            if p['id']=='2024_D':
                # Only header and contents fragments are inspected here, not scientific claims.
                for k,page in enumerate(document):
                    words=[w for w in page.get_text('words') if w[1]<90]
                    top=' '.join(w[4] for w in sorted(words,key=lambda v:(round(v[1]),v[0])))
                    m=re.search(r'P\s*(\d+)\s*of\s*(\d+)',top)
                    assert m is not None,(k+1,top)
                    header_rows.append({'physical_page_1based':k+1,'displayed_page':int(m[1]),'displayed_total':int(m[2])})
                contents=pages[2]['text']
                match=re.search(r'Appendices\s*\.*\s*77',contents)
                assert match is not None
                assert 'References' in pages[74]['text']
                toc_excerpt=contents[max(0,match.start()-15):match.end()]
        assert 'not independently verified' in p['award_status']
        checks.append({'id':p['id'],'bytes':p['bytes'],'pdf_sha256':digest,'physical_pages':len(pages),
                       'archive_CRC_and_byte_identity':'PASS','PDF_reader_counts':'fitz and pypdf agree',
                       'extracted_page_sequence_and_character_totals':'PASS','sampled_extraction_pages_1based':[k+1 for k in sample],
                       'embedded_file_count_fitz':len(attachments),'embedded_file_count_pypdf':len(pypdf_attachments),
                       'extracted_json_sha256':sha(extracted),'flattened_text_sha256':sha(flat)})

assert sorted(all_expected)==sorted(p.resolve() for p in (ROOT/'sources').glob('*') if p.is_file())
assert sum(p['physical_pages'] for p in checks)==657==manifest['counts']['pdf_pages']
assert manifest['counts']['all_entries']==21 and manifest['counts']['pdf_files']==16
assert {int(k):v for k,v in manifest['counts']['by_year'].items()}==dict(year_counts)
assert [r['displayed_page'] for r in header_rows]==list(range(1,77))
assert {r['displayed_total'] for r in header_rows}=={101}

# Bind the state of existing policy documents without altering them.
before=json.loads((ROOT/'project_before.json').read_text(encoding='utf-8'))
protected={rel:sha(PROJECT/rel)==r['sha256'] for rel,r in before.items()}
assert all(protected.values())
finding={'id':'inventory_2024_D_pagination','severity':'P2','kind':'confirmed_source_version_boundary',
 'facts':{'physical_pages':76,'displayed_headers':'P1 of101 through P76 of101, continuous',
          'missing_labels_relative_to_displayed_total':list(range(77,102)),
          'contents_physical_page':3,'contents_excerpt':toc_excerpt,
          'last_available_sections':'References on physical pages75–76'},
 'required_handling':'State that this supplied PDF ends before the contents-listed appendix beginning at77. Do not claim all101 pages or those appendices were supplied/read.',
 'uncertain':'The supplied bytes do not establish why the pages are absent, who changed the file, or whether the original author manuscript had an error.',
 'scientific_status':'No findings on author correctness or paper claims; full content review pending.'}
result={'review_type':'independent_source_inventory_midstage','status':'PASS_WITH_SOURCE_LIMITATION',
 'reviewed_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
 'scope':'Inventory, source identity and bounded pagination check only; not full-paper reading, prize verification, scientific validation or code reproduction.',
 'counts':{'zip_entries':21,'pdf_files':16,'directories':5,'physical_pages':657,
           'by_year':{str(k):v for k,v in year_counts.items()},'separate_nonPDF_files_in_ZIP':0,'embedded_files_in_16PDFs':0},
 'archive':{'path':str(archive),'bytes':archive.stat().st_size,'sha256':sha(archive)},
 'archive_manifest_sha256':sha(manifest_path),'papers':checks,'2024_D_header_map':header_rows,
 'P0':[],'P1':[],'P2':[finding],
 'boundaries':{'award_level_and_official_provenance':'User-supplied label only; not independently verified',
               'original_attachment_commands':'Reference data only; no commands/code from papers executed',
               'embedded_file_absence':'Does not mean no code text exists in appendices or that a complete reproducibility package was supplied',
               'text_extraction':'Sampled extraction agreement and complete index integrity do not prove equations/tables are semantically correct or full reading completed',
               'stage_gates':'Learning-material QA only; formal M1/P1/P2/W1/W2 gates not applicable'},
 'protected_files_unchanged':protected,'authority_files_modified_by_QA':[],
 'qa_script_sha256':sha(Path(__file__))}
assert not OUT.exists()
OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:result[k] for k in ['status','counts','archive_manifest_sha256','P0','P1','P2']},ensure_ascii=False))
print('inventory_review_sha256',sha(OUT))
