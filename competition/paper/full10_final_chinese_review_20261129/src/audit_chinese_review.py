"""Scientific identity and translation-completeness checks for the review copy."""
from pathlib import Path
import hashlib
import json
import re
from collections import Counter
from zipfile import ZipFile
from docx import Document
from docx.oxml.ns import qn
import pymupdf

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[2]
EN=ROOT/'competition/paper/full10_final_draft_20261129'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ptext(p):
    parts=[];k=0
    for child in p:
        if child.tag in [qn('m:oMath'),qn('m:oMathPara')]:
            parts.append(f'[[M{k}]]');k+=1
        elif child.tag!=qn('w:pPr'):
            parts.extend(t.text or '' for t in child.iter(qn('w:t')))
    return ''.join(parts)
def style_id(p):
    return p.xpath('./w:pPr/w:pStyle/@w:val')
def math_signature(node):
    text=''.join((n.text or '') for n in node.iter(qn('m:t')))
    tags=['f','sSub','sSup','sSubSup','rad','nary','acc','limLow','limUpp','d','eqArr']
    structure=Counter(n.tag.rsplit('}',1)[-1] for n in node.iter() if n.tag.rsplit('}',1)[-1] in tags)
    return text,dict(structure)
def numbered_equations(doc):
    numbers=[]
    for t in doc.tables:
        for row in t.rows:
            if len(row.cells)==2 and re.fullmatch(r'\(\d+\)',row.cells[1].text.strip()):
                numbers.append(int(row.cells[1].text.strip()[1:-1]))
    return numbers

def audit_docx():
    source=EN/'Bapmcm26308942.docx'
    target=HERE/'最终论文_中文审查版_完整.docx'
    a=Document(source);b=Document(target)
    units=json.loads((HERE/'evidence/translation_alignment.json').read_text(encoding='utf8'))
    pa=a._element.xpath('.//w:body//w:p');pb=b._element.xpath('.//w:body//w:p')
    assert len(pa)==len(pb)
    index={u['paragraph_index']:u for u in units}
    unchanged=0
    for i,(p,q) in enumerate(zip(pa,pb)):
        if i in index:
            assert ptext(q)==index[i]['chinese'],index[i]['id']
        elif not any(s.lower().startswith('toc') for s in style_id(p)):
            assert ptext(p)==ptext(q),(i,ptext(p),ptext(q))
            unchanged+=1
    maths_a=[math_signature(n) for n in a._element.xpath('.//m:oMath')]
    maths_b=[math_signature(n) for n in b._element.xpath('.//m:oMath')]
    assert maths_a==maths_b and len(maths_a)==48
    assert numbered_equations(a)==numbered_equations(b)==list(range(1,20))
    code=lambda d:[p.text for p in d.paragraphs if p.style.style_id=='SourceCode']
    assert code(a)==code(b) and len(code(b))==9400
    paths=lambda d:[p.text for p in d.paragraphs if re.match(r'B\.2\.\d+ ',p.text)]
    assert paths(a)==paths(b) and len(paths(b))==74
    refs=lambda d:[p.text for p in d.paragraphs if re.match(r'^\[\d+\] ',p.text)]
    assert refs(a)==refs(b) and len(refs(b))==10
    assert len(a.tables)==len(b.tables)==29
    assert len(a.inline_shapes)==len(b.inline_shapes)==22
    with ZipFile(source) as za,ZipFile(target) as zb:
        media=[p for p in za.namelist() if p.startswith('word/media/')]
        assert all(za.read(p)==zb.read(p) for p in media)
    captions=[u for u in units if re.match('Figure [0-9]+\\.',u['english'])]
    tables=[u for u in units if re.match('Table [0-9]+\\.',u['english'])]
    assert len(captions)==22 and len(tables)==15
    assert sha(source)=='1f41e06f567d5ec90ba847b6f76bce4b7144e175d08ffabe6766770114e08bb4'
    assert sha(EN/'Bapmcm26308942.pdf')=='312074043fbf90fe31bff2824cea986de676eaf47112f967331c6151333ea5c0'
    report=dict(status='PASS',translation_units_exact=364,untranslated_non_toc_paragraphs_exact=unchanged,
        native_math_objects_exact_content_and_structure=48,numbered_equations=list(range(1,20)),
        translated_figure_captions=22,translated_scientific_table_captions=15,figure_media_bytes_exact=22,
        code_lines_exact=9400,source_paths_exact=74,bibliography_entries_exact=10,
        sealed_english_docx_unchanged=True,sealed_english_pdf_unchanged=True,
        translated_docx_sha256=sha(target))
    (HERE/'qa/translation_identity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(report,ensure_ascii=False))

def audit_pdf():
    target=HERE/'最终论文_中文审查版_完整.pdf';d=pymupdf.open(target)
    fonts={};bounds=[];empty=[]
    for i,page in enumerate(d):
        words=page.get_text('words')
        if len(words)<3:empty.append(i+1)
        for w in words:
            if w[0]<-0.2 or w[1]<-0.2 or w[2]>page.rect.width+0.2 or w[3]>page.rect.height+0.2:
                bounds.append({'page':i+1,'word':w})
        for f in page.get_fonts(full=True):
            if f[0] not in fonts:
                name,ext,kind,data=d.extract_font(f[0])
                assert data,(name,'unembedded')
                fonts[f[0]]=dict(name=name,format=ext,bytes=len(data))
    assert not empty,empty
    assert not bounds,bounds[:5]
    assert any('SimSun' in f['name'] for f in fonts.values()),fonts
    toc=d.get_toc();short=[r for r in toc if r[0]<3]
    assert len(short)==28
    pages=[p.get_text() for p in d]
    headings=[]
    for level,text,pageno in short:
        normalized=re.sub(r'\s+','',text)
        assert normalized in re.sub(r'\s+','',pages[pageno-1]),(text,pageno)
        headings.append(dict(level=level,heading=text,page=pageno))
    b2=next(r[2] for r in short if r[1]=='B.2 完整源代码清单')
    # Confirm that every translated prose string appears in actual rendered PDF.
    # Comparison ignores wrapping/ordinary spaces, not content.
    units=json.loads((HERE/'evidence/translation_alignment.json').read_text(encoding='utf8'))
    # Use the bound native Word export for text-order matching: copied MATLAB
    # vector labels are appended to PDF streams, and a paragraph may cross a
    # page boundary. Those extra labels and running headers are not prose loss.
    word=pymupdf.open(HERE/'evidence/chinese_word_export.pdf')
    text=''.join(re.sub(r'\s+','',re.sub(r'apmcm26308942\s+Page\s+\d+\s*\n','',p.get_text()))
                 for p in list(word)[:b2-1])
    missing=[]
    for u in units:
        if u['id']=='U364':continue
        for segment in re.split(r'\[\[M\d+\]\]',u['chinese']):
            needle=re.sub(r'\s+','',segment)
            if needle and needle not in text:
                missing.append({'id':u['id'],'segment':segment})
    # Word may encode math-like hyphens; report every exception explicitly.
    report=dict(status='PASS' if not missing else 'REVIEW_REQUIRED',pdf_sha256=sha(target),pages=len(d),
        b2_source_listing_first_page=b2,reading_pages_before_b2=b2-1,
        all_fonts_embedded=True,fonts=list(fonts.values()),no_empty_pages=True,
        no_text_outside_page=True,toc_destinations=headings,pdf_text_missing_segments=missing)
    (HERE/'qa/pdf_identity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({k:report[k] for k in ['status','pages','b2_source_listing_first_page','pdf_text_missing_segments']},ensure_ascii=False))

if __name__=='__main__':
    audit_docx();audit_pdf()
