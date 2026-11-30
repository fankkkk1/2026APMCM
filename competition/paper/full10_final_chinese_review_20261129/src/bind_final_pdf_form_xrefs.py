"""Bind figure evidence to post-save PDF object numbers, without editing PDFs."""
from pathlib import Path
import json,hashlib
import pymupdf

HERE=Path(__file__).resolve().parents[1]
for label in ['完整','便读']:
    pdf=HERE/f'最终论文_中文审查版_{label}.pdf'
    evidence=pdf.with_suffix('.embedding.json')
    report=json.loads(evidence.read_text(encoding='utf8'))
    before=hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert before==report['final_sha256']
    d=pymupdf.open(pdf);count=0
    for figure in report['figures']:
        if figure['mode']!='matlab_pdf_form':continue
        page=d[figure['page']-1]
        objects=[dict(xref=x[0],name=x[1],sha256=hashlib.sha256(d.xref_stream(x[0])).hexdigest())
                 for x in page.get_xobjects()]
        for form in figure['copied_forms']:
            match=[x for x in objects if x['name']==form['name'] and x['sha256']==form['sha256']]
            assert len(match)==1,(figure['number'],form,match)
            form['pre_save_xref']=form['xref']
            form['xref']=match[0]['xref']
            form['xref_bound_to_final_pdf']=True
            count+=1
    report['copied_form_xrefs_bound_after_final_pdf_save']=True
    evidence.write_text(json.dumps(report,indent=2),encoding='utf8')
    assert hashlib.sha256(pdf.read_bytes()).hexdigest()==before
    print(json.dumps(dict(copy=label,rebound_forms=count,pdf_sha256_unchanged=before),ensure_ascii=False))
