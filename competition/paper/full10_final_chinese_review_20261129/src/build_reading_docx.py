"""Make a review reading copy, omitting only the complete source listing B.2."""
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
import json

HERE=Path(__file__).resolve().parents[1]
source=HERE/'最终论文_中文审查版_完整.docx'
target=HERE/'最终论文_中文审查版_便读.docx'
if target.exists():
    raise FileExistsError('Archive the existing reading DOCX before rebuilding; it may contain review annotations.')
doc=Document(source)
body=doc._element.body
found=False
removed=0
for child in list(body):
    if child.tag==qn('w:p'):
        text=''.join(n.text or '' for n in child.iter(qn('w:t')))
        if text=='B.2 完整源代码清单':
            found=True
    if found and child.tag!=qn('w:sectPr'):
        body.remove(child)
        removed+=1
assert found
assert not any(p.style.style_id=='SourceCode' for p in doc.paragraphs)
assert len(doc.inline_shapes)==22
doc.save(target)
(HERE/'evidence/reading_scope.json').write_text(json.dumps({
    'source':str(source),'target':str(target),'omitted':'B.2 Complete source listings only',
    'preserved':'Abstract, body, references, Appendix A and B.1; all equations, tables and 22 figures',
    'removed_body_elements':removed,
},ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'target':str(target),'removed_body_elements':removed},ensure_ascii=False))
