"""Check native formula identity, figure pixels, real fonts and TOC destinations."""
from pathlib import Path
import hashlib
import io
import json
import re
import zipfile
import numpy as np
import pymupdf
from PIL import Image
from docx import Document
from docx.oxml.ns import qn
from collections import Counter

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def normalize(s):return re.sub(r'\s+',' ',s).strip()
def math_text(node):
    values=[]
    for n in node.iter(qn('m:t')):
        text=n.text or ''
        if text=='l' and any(x.get(qn('m:val'))=='script' for x in n.getparent().iter(qn('m:scr'))):text='ℓ'
        values.append(text.replace('−','-'))
    return ''.join(values)
def math_structures(node):
    tags={'f','sSub','sSup','sSubSup','rad','nary','acc','limLow','limUpp','d'}
    return Counter(n.tag.rsplit('}',1)[-1] for n in node.iter() if n.tag.rsplit('}',1)[-1] in tags)

def main():
    docx=HERE/'Bapmcm26308942.docx';pdf=HERE/'Bapmcm26308942.pdf'
    doc=Document(docx);d=pymupdf.open(pdf);structure=json.loads((HERE/'Bapmcm26308942_structure.json').read_text(encoding='utf8'))
    bank=Document(HERE/'evidence/final_equation_bank.docx')._element.xpath('//m:oMath')
    actual=[];numbers=[]
    for table in doc.tables:
        for row in table.rows:
            if len(row.cells)==2 and re.fullmatch(r'\(\d+\)',row.cells[1].text.strip()):
                numbers.append(int(row.cells[1].text.strip()[1:-1]))
                actual.extend(row.cells[0]._tc.xpath('.//m:oMath'))
    assert numbers==list(range(1,20)),numbers
    assert len(actual)==len(bank)==19
    for i,(a,b) in enumerate(zip(actual,bank),1):
        assert math_text(a)==math_text(b),(i,'math content')
        assert math_structures(a)==math_structures(b),(i,'math structures')
    eqrefs=set();citations=[];before_refs=[]
    for p in doc.paragraphs:
        if p.text=='References':break
        before_refs.append(p.text)
        for m in re.finditer(r'\bEquations?\s+\((\d+)\)(?:\s+and\s+\((\d+)\))?',p.text):eqrefs.update(int(v) for v in m.groups() if v)
        for m in re.finditer(r'\[(\d+)\]',p.text):
            n=int(m[1])
            if n not in citations:citations.append(n)
    assert eqrefs==set(range(1,20)),eqrefs
    assert citations==list(range(1,11)),citations
    assert not re.search(r'\*\*|`|\$|\[待补充\]|TODO|FIXME','\n'.join(before_refs))
    assert doc.styles['Normal'].font.size.pt==11 and doc.styles['Source Code'].font.size.pt==8
    shapes=list(doc.inline_shapes);assert len(shapes)==len(structure['figures'])==22
    figures=[]
    for shape,entry in zip(shapes,structure['figures']):
        rid=shape._inline.graphic.graphicData.pic.blipFill.blip.embed
        a=np.asarray(Image.open(io.BytesIO(doc.part.related_parts[rid].blob)).convert('RGB'))
        b=np.asarray(Image.open(ROOT/entry['path']).convert('RGB'))
        assert a.shape==b.shape and np.array_equal(a,b),entry['number']
        assert abs(shape.width.cm-14.6)<1e-5
        figures.append(dict(number=entry['number'],pixels_exact=True,shape=list(a.shape),width_cm=shape.width.cm))
    fonts={}
    for page in d:
        for f in page.get_fonts(full=True):
            xref=f[0]
            if xref in fonts:continue
            name,ext,kind,blob=d.extract_font(xref);assert blob,(xref,name)
            fonts[xref]=dict(name=name,format=ext,kind=kind,bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest())
    pages=[p.get_text() for p in d];toc=pages[1];headings=[]
    for p in doc.paragraphs:
        outline=p.style.element.xpath('.//w:outlineLvl/@w:val')
        if not outline or outline[0] not in ['0','1']:continue
        text=p.text
        pattern=r'^'+r'\s+'.join(re.escape(x) for x in text.split())+r'\s*$'
        found=[i+1 for i,s in enumerate(pages) if i>1 and re.search(pattern,s,re.M)]
        assert len(found)==1,(text,found)
        toc_pattern=r'\s+'.join(re.escape(x) for x in text.split())+r'[.\s]+(\d+)\s*(?:\n|$)'
        match=re.search(toc_pattern,toc);assert match,(text,'TOC entry absent')
        assert int(match[1])==found[0],(text,match[1],found[0])
        headings.append(dict(heading=text,page=found[0],toc_matches=True))
    with zipfile.ZipFile(docx) as z:
        assert not any(n.startswith('word/comments') for n in z.namelist())
        xml=z.read('word/document.xml').decode('utf8')
        assert not re.search(r'<w:(?:ins|del)(?:\s|>)',xml)
    report=dict(status='PASS',docx_sha256=sha(docx),pdf_sha256=sha(pdf),pages=len(d),
        numbered_formula_text_and_structures_match_bank=True,
        math_normalizations='Word merges text runs, normalizes Unicode minus to a math hyphen-minus, and stores ell as script-style l; these equivalent encodings are compared explicitly.',
        equation_references=sorted(eqrefs),citation_first_occurrence_order=citations,
        body_pt=11,source_code_pt=8,docx_figure_pixels=figures,fonts=list(fonts.values()),toc_destinations=headings,
        appendix_b_start_page=next(x['page'] for x in headings if x['heading'].startswith('Appendix B')),
        scope='Structural and source identity audit. Final-size visual and scientific acceptance remain separate.')
    (HERE/'qa/final_document_identity.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(dict(status='PASS',pages=len(d),real_font_files=len(fonts),figures=len(figures),toc_entries=len(headings))))

if __name__=='__main__':main()
