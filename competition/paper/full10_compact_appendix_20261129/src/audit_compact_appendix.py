"""Reconstruct all original source listings from full text and exact aliases."""
from pathlib import Path
from collections import Counter
from zipfile import ZipFile
import hashlib,json,re,unicodedata
from docx import Document
from docx.oxml.ns import qn
import pymupdf
from audit_final_document import math_text,math_structures

HERE=Path(__file__).resolve().parents[1];BASE=HERE.parent/'full10_submission_format_20261129'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
a=Document(BASE/'Bapmcm26308942.docx');b=Document(HERE/'Bapmcm26308942.docx')
manifest=json.loads((HERE/'evidence/scientific_source_closure.json').read_text(encoding='utf8'))
contract=json.loads((HERE/'evidence/compaction_contract.json').read_text(encoding='utf8'))
aliases={x['section']:x for x in contract['identical_source_aliases']}
def pre_source_text(d):
    rows=[]
    for p in d._element.xpath('.//w:body//w:p'):
        value=''.join(n.text or '' for n in p.iter(qn('w:t')))
        if value=='B.2 Complete source listings':break
        style=p.xpath('./w:pPr/w:pStyle/@w:val')
        if not any(s.lower().startswith('toc') for s in style) and value:rows.append(value)
    return rows
assert pre_source_text(a)==pre_source_text(b)
assert [(math_text(m),math_structures(m)) for m in a._element.xpath('.//m:oMath')]==[
       (math_text(m),math_structures(m)) for m in b._element.xpath('.//m:oMath')]
assert len(b._element.xpath('.//m:oMath'))==48
with ZipFile(BASE/'Bapmcm26308942.docx') as x,ZipFile(HERE/'Bapmcm26308942.docx') as y:
    media=[n for n in x.namelist() if n.startswith('word/media/')]
    assert len(media)==22 and all(x.read(n)==y.read(n) for n in media)
sections={};current=None
for p in b.paragraphs:
    match=re.match(r'^B\.2\.(\d+) (.+)$',p.text)
    if match:
        current=int(match[1]);sections[current]=dict(path=match[2],lines=[],prose=[])
    elif current:
        if p.style.style_id=='SourceCode':sections[current]['lines'].append(p.text)
        elif p.text:sections[current]['prose'].append(p.text)
assert sorted(sections)==list(range(1,75))
source_records=[]
for index,entry in enumerate(manifest['entries'],1):
    section=sections[index];assert section['path']==entry['source']
    path=HERE/entry['public'];assert sha(path)==entry['sha256']
    expected=path.read_text(encoding='utf-8-sig').splitlines()
    expected=[line.expandtabs(4) for line in expected]
    if index in aliases:
        canonical=aliases[index]['canonical_section']
        assert not section['lines'] and f'B.2.{canonical}' in ' '.join(section['prose'])
        actual=sections[canonical]['lines']
    else:actual=section['lines']
    assert actual==expected,(index,entry['source'])
    source_records.append(dict(section=index,path=entry['source'],lines=len(expected),
                               full_text_section=aliases.get(index,{}).get('canonical_section',index),exact=True))
assert sum(len(s['lines']) for s in sections.values())==9213
assert sum(r['lines'] for r in source_records)==9400
for p in b.paragraphs:
    if p.style.style_id=='SourceCode':
        spacing=p.paragraph_format.line_spacing or p.style.paragraph_format.line_spacing
        assert abs(spacing.pt-9.6)<.001
        assert p._p.xpath('./w:pPr/w:snapToGrid/@w:val')==['0']
assert len(b.sections)==2 and abs(b.sections[1].left_margin.cm-2)<.01 and abs(b.sections[1].right_margin.cm-2)<.01
pdf=HERE/'Bapmcm26308942.pdf';d=pymupdf.open(pdf);pages=[p.get_text() for p in d]
assert len(d)==175
assert next(i+1 for i,s in enumerate(pages) if re.search(r'^Appendix A Additional Heat Reconstructions and Totals\s*$',s,re.M))==26
assert 'B.2 Complete source listings' in pages[34]
for i,s in enumerate(pages):assert f'Page {i+1} of {len(d)}' in re.sub(r'\s+',' ',s[:150]),i+1
# Native PDF prose before code is equal after stripping running headers and
# their new total-page count. Only B.1 reflows more tightly within the same page.
old=pymupdf.open(BASE/'Bapmcm26308942.pdf')
def clean(s):
    s=re.sub(r'Team\s*#\s*apmcm26308942\s+Page\s+\d+\s+of\s+\d+','',s)
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
for i in range(33):
    # TOC changes future source page numbers; its actual links are audited separately.
    if i!=1:assert clean(old[i].get_text())==clean(pages[i]),('scientific page content',i+1)
# Each unique source remains present in actual PDF text; normalize only Word
# wrapping/Unicode layout, never operators, literals or source comments.
toc=d.get_toc();source_destinations=[r for r in toc if re.match(r'^B\.2\.\d+ ',r[1])]
assert len(source_destinations)==74
by_index={int(re.match(r'^B\.2\.(\d+)',r[1])[1]):r[2] for r in source_destinations}
pdf_records=[]
for index,entry in enumerate(manifest['entries'],1):
    if index in aliases:continue
    start=by_index[index]-1
    following=by_index.get(index+1,len(d))+1
    chunk='\n'.join(pages[start:following])
    label=f"B.2.{index} {entry['source']}"
    start_pattern=r'\s*'.join(re.escape(c) for c in label)
    hit=re.search(start_pattern,chunk);assert hit,(index,'source title')
    chunk=chunk[hit.end():]
    next_head=re.search(r'B\.2\.'+str(index+1)+r'\s',chunk)
    if next_head:chunk=chunk[:next_head.start()]
    wanted=clean('\n'.join(sections[index]['lines']))
    actual=clean(chunk)
    assert wanted in actual,(index,'PDF full source differs')
    pdf_records.append(dict(section=index,pdf_full_source_verified=True))
report=dict(status='PASS',docx_sha256=sha(HERE/'Bapmcm26308942.docx'),pdf_sha256=sha(pdf),
    before_pages=286,after_pages=len(d),pages_saved=286-len(d),non_appendix_pages=25,
    unique_full_listings=73,printed_source_lines=9213,all_original_paths_covered=74,logical_source_lines=9400,
    unchanged_source_aliases=contract['identical_source_aliases'],source_checks=source_records,
    actual_pdf_full_source_checks=pdf_records,all_pre_source_prose_and_table_text_exact=True,
    mathematical_objects_preserved=48,figure_media_bytes_preserved=22,
    source_font_pt=8,source_line_spacing_pt=9.6,code_section_side_margins_cm=2,
    comments_blank_lines_indentation_preserved_in_docx=True)
(HERE/'qa/compact_identity.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps({k:report[k] for k in ['status','before_pages','after_pages','pages_saved','unique_full_listings','printed_source_lines','all_original_paths_covered','logical_source_lines']}))
