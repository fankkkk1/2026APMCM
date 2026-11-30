"""Correct only the review locator, keeping the earlier extraction untouched."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,re
from docx import Document

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
paper=ROOT/'competition/paper/full10_third_draft_20261128/Bapmcm26308942.docx'
original=json.loads((HERE/'evidence/narrative_paragraphs.json').read_text(encoding='utf8'))
document=Document(paper)
section='Front matter';subsection=None;rows=[]
for row in original:
    i=row['paragraph_index0'];p=document.paragraphs[i]
    assert p.text==row['text']
    style=p.style.name;is_toc=style.lower().startswith('toc')
    heading=None
    if style=='标题 11':heading=1
    elif style=='标题 21':heading=2
    elif style=='标题 31':heading=3
    elif style.lower().startswith('heading'):
        found=re.search(r'\d+',style)
        heading=int(found[0]) if found else None
    if not is_toc:
        if heading==1:section=p.text;subsection=None
        elif heading==2:subsection=p.text
    item={**row,'section':section,'subsection':subsection,'heading_level':heading,
          'is_toc':is_toc,'body_or_appendix':not is_toc and section!='Front matter'}
    rows.append(item)
assert len(rows)==274
assert next(r for r in rows if r['paragraph_index0']==185)['section'].startswith('Appendix A')
assert sum(r['is_toc'] for r in rows)==26
out=HERE/'evidence/narrative_paragraphs_v2.json'
out.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
receipt=dict(status='PASS_REVIEW_LOCATOR_ONLY',created_utc=datetime.now(timezone.utc).isoformat(),
    original_extraction_preserved=True,source_docx_sha256=hashlib.sha256(paper.read_bytes()).hexdigest(),
    paragraph_records=len(rows),toc_records=sum(r['is_toc'] for r in rows),
    first_body_paragraph_index0=38,actual_appendix_A_paragraph_index0=185,
    output_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
    explanation='Word uses localized style names such as 标题 11 and 标题 21. The previous locator recognized English Heading styles and left every section as Front matter. Text and indices were correct; this corrects section labels and marks TOC duplicates. Actual PDF page references in the review remain authoritative. No manuscript was changed.')
(HERE/'checks/narrative_locator_correction.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(receipt,ensure_ascii=False))
