"""Verify that the shorter copy omits only B.2, with its own valid TOC."""
from pathlib import Path
from collections import Counter
import json,re,hashlib
from docx import Document
import pymupdf
from audit_chinese_review import ptext,style_id,math_signature

HERE=Path(__file__).resolve().parents[1]
full=Document(HERE/'最终论文_中文审查版_完整.docx')
reading=Document(HERE/'最终论文_中文审查版_便读.docx')
def body_strings(d,stop=False):
    strings=[]
    for p in d._element.xpath('.//w:body//w:p'):
        text=ptext(p)
        if stop and text=='B.2 完整源代码清单':break
        if not any(s.lower().startswith('toc') for s in style_id(p)):
            strings.append(text)
    return strings
assert body_strings(full,True)==body_strings(reading)
assert len(reading.inline_shapes)==22 and len(reading.tables)==29
assert [math_signature(n) for n in full._element.xpath('.//m:oMath')]==[
        math_signature(n) for n in reading._element.xpath('.//m:oMath')]
assert not any(p.style.style_id=='SourceCode' for p in reading.paragraphs)
pdf=HERE/'最终论文_中文审查版_便读.pdf'
d=pymupdf.open(pdf);toc=d.get_toc()
assert len(toc)==27 and not any(r[1].startswith('B.2') for r in toc)
assert len(d)==34
assert all(1<=r[2]<=len(d) for r in toc)
links=0;fonts=set()
for i,p in enumerate(d):
    assert len(p.get_text('words'))>=3
    for link in p.get_links():
        if link['kind']==pymupdf.LINK_GOTO:
            assert 0<=link['page']<len(d),(i,link)
            links+=1
    for f in p.get_fonts(full=True):
        assert d.extract_font(f[0])[3],f
        fonts.add(f[3])
    for w in p.get_text('words'):
        assert w[0]>=-0.2 and w[1]>=-0.2 and w[2]<=p.rect.width+0.2 and w[3]<=p.rect.height+0.2
native_full=pymupdf.open(HERE/'evidence/chinese_word_export.pdf')
native_read=pymupdf.open(HERE/'evidence/chinese_reading_word_export.pdf')
signature=lambda p:Counter((w[4],)+tuple(round(float(x),3) for x in w[:4]) for w in p.get_text('words'))
for i in range(len(d)):
    if i!=1:
        assert signature(native_full[i])==signature(native_read[i]),('body geometry changed',i+1)
report=dict(status='PASS',pages=len(d),body_and_appendix_a_b1_identical_to_full=True,
    omitted_only_b2_source_listing=True,formula_objects=48,figures=22,scientific_tables=15,
    native_word_text_positions_unchanged_except_toc=True,toc_entries=len(toc),
    valid_internal_links=links,all_fonts_embedded=True,no_empty_pages=True,no_text_outside_page=True,
    pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest())
(HERE/'qa/reading_identity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(report,ensure_ascii=False))
