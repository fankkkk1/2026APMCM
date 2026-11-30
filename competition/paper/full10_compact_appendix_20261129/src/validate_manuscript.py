"""Local APMCM adapter: actual rendered boundaries and English object labels."""
import argparse
import copy
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
import pymupdf
from docx import Document
from docx.oxml.ns import qn

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
sys.path.insert(0,'C:/Users/DELL/.codex/skills/math-modeling/tools/docx/scripts')
import paper_format as pf

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main(docx,pdf):
    docx=docx.resolve();pdf=pdf.resolve()
    doc=Document(docx);rendered=pymupdf.open(pdf)
    pages=[p.get_text() for p in rendered]
    appendix=next((i+1 for i,s in enumerate(pages) if re.search(r'^Appendix A Additional Heat Reconstructions and Totals\s*$',s,re.M)),None)
    if appendix is None:raise ValueError('Cannot locate actual appendix boundary')
    nmain=appendix-1
    # Installed generic checkers use Chinese captions and include source-code
    # syntax as prose. This adapter changes only language/front-table scope.
    narrative=copy.deepcopy(doc)
    for p in list(narrative.paragraphs):
        if p.style.name=='Source Code' or p.style.style_id.startswith('TOC'):p._element.getparent().remove(p._element)
    def english_objects(d,kind,count):
        label='Figure' if kind=='图' else 'Table';count=count if kind=='图' else len(json.loads(docx.with_name(docx.stem+'_structure.json').read_text(encoding='utf8'))['tables'])
        captions=set();cited=set()
        for p in d.paragraphs:
            s=p.text.strip();m=re.match(r'^'+label+r'\s+(\d+)\.\s',s)
            if m:captions.add(int(m.group(1)));continue
            for m in re.finditer(r'\b'+label+r's?\s+(\d+)(?:\s+and\s+(\d+))?',s):
                cited.add(int(m.group(1)))
                if m.group(2):cited.add(int(m.group(2)))
        expected=set(range(1,count+1));issues=[]
        if captions!=expected:issues.append(f'{label} caption sequence differs: {sorted(captions^expected)}')
        if captions-cited:issues.append(f'{label} not cited: {sorted(captions-cited)}')
        if cited-captions:issues.append(f'{label} reference has no object: {sorted(cited-captions)}')
        return issues
    pf._numbered_object_issues=english_objects
    old_refs=pf._reference_issues
    pf._reference_issues=lambda pp:old_refs(pp[:next((i for i,p in enumerate(pp) if p.text.startswith('Appendix A')),len(pp))])
    pf.CONTEST_PROFILES['apmcm2026']=pf.ContestProfile('APMCM 2026','A4',(2.54,2.54,3.175,3.175),('Abstract','Contents','References'),'Supplied 2026 submission package')
    issues=pf.validate_paper_structure(narrative,'apmcm2026',min_equations=5,min_figures=8,min_tables=3,
        rendered_pages=nmain,official_max_pages=25,require_rendered_pages=True)
    text='\n'.join(p.text for p in narrative.paragraphs)
    main_text=text.split('Appendix A')[0]
    if re.search('[\u4e00-\u9fff]',main_text):issues.append('Chinese prose in non-appendix text')
    if not pages[0].count('Abstract'):issues.append('Abstract missing from actual first page')
    if 'Contents' not in pages[1]:issues.append('Contents missing from actual second page')
    if not re.search(r'1\s+Introduction',pages[2]):issues.append('Body does not begin after the contents page')
    if not re.search(r'\bTOC\b',' '.join(doc._element.xpath('//w:instrText/text()'))+' '.join(doc._element.xpath('//w:fldSimple/@w:instr'))):issues.append('No native TOC field')
    blank=[];bad_header=[];outside=[]
    for i,p in enumerate(rendered):
        s=pages[i]
        if len(s.strip())<50:blank.append(i+1)
        if 'apmcm26308942' not in s[:120] or not re.search(r'Page\s+'+str(i+1)+r'\b',s[:120]):bad_header.append(i+1)
        for b in p.get_text('dict')['blocks']:
            if 'lines' not in b:continue
            for line in b['lines']:
                for span in line['spans']:
                    x0,y0,x1,y1=span['bbox']
                    if x0<10 or x1>p.rect.width-10 or y0<5 or y1>p.rect.height-5:outside.append(dict(page=i+1,text=span['text'],bbox=span['bbox']))
    if blank:issues.append(f'Possible blank/header-only pages: {blank}')
    if bad_header:issues.append(f'Header/page fields missing: {bad_header}')
    if outside:issues.append(f'Text extends beyond page safety boundary: {len(outside)} spans')
    from lxml import etree
    with zipfile.ZipFile(docx) as z:
        core=etree.fromstring(z.read('docProps/core.xml'))
        personal=[etree.QName(x).localname for x in core if etree.QName(x).localname in ['creator','lastModifiedBy','description','keywords'] and (x.text or '').strip()]
        if personal:issues.append('Personal core metadata remains: '+','.join(personal))
        if 'docProps/custom.xml' in z.namelist() or any(n.startswith('customXml/') for n in z.namelist()):issues.append('Unrelated inherited custom metadata remains')
    if (rendered.metadata or {}).get('author'):issues.append('PDF author is not empty')
    dpi=[]
    for i,page in enumerate(rendered):
        for im in page.get_image_info():
            w=im['bbox'][2]-im['bbox'][0];h=im['bbox'][3]-im['bbox'][1]
            dpi.append(min(im['width']/(w/72),im['height']/(h/72)))
    if dpi and min(dpi)<299:issues.append(f'Final PDF figure resolution below 300dpi tolerance: {min(dpi)}')
    structure=json.loads(docx.with_name(docx.stem+'_structure.json').read_text(encoding='utf8'))
    for collection,label in [(structure['figures'],'Figure'),(structure['tables'],'Table')]:
        for e in collection:
            if not any(f"{label} {e['number']}. {e['caption']}"==p.text for p in doc.paragraphs):issues.append(f"Changed/missing caption {label}{e['number']}")
    source_manifest=json.loads((HERE/'evidence/scientific_source_closure.json').read_text(encoding='utf8'))
    source_checks=[]
    source_paras=[p.text for p in doc.paragraphs if p.style.name=='Source Code']
    combined='\n'.join(source_paras)
    for e in source_manifest['entries']:
        path=HERE/e['public'];s=path.read_text(encoding='utf-8-sig')
        present='\n'.join(line.expandtabs(4) for line in s.splitlines()) in combined
        valid=sha(path)==e['sha256']
        source_checks.append(dict(source=e['source'],all_lines_present=present,hash_matches=valid))
        if not present or not valid:issues.append(f"Incomplete source listing: {e['source']}")
    figures=[]
    for f in structure['figures']:
        found=[i+1 for i,s in enumerate(pages) if re.search(r'^Figure\s+'+str(f['number'])+r'\.\s',s,re.M)]
        figures.append({**f,'caption_pages':found})
        if len(found)!=1:issues.append(f"Caption not unique in rendered PDF: Figure{f['number']}: {found}")
    fonts={}
    for page in rendered:
        for item in page.get_fonts(full=True):
            xref,ext,typ,name=item[:4];fonts[name]=dict(ext=ext,type=typ,embedded=bool(xref and ext!='n/a'))
    result=dict(status='PASS' if not issues else 'FAIL',issues=issues,
        source=str(docx.relative_to(ROOT)),pdf=str(pdf.relative_to(ROOT)),docx_sha256=sha(docx),pdf_sha256=sha(pdf),
        pages=len(pages),non_appendix_pages=nmain,appendix_start_page=appendix,
        numbered_equations=structure['equations'],native_math_count=len(doc._element.findall('.//'+qn('m:oMath'))),
        figures=figures,scientific_tables=len(structure['tables']),source_file_count=len(source_checks),
        minimum_embedded_figure_dpi=min(dpi) if dpi else None,
        source_checks=source_checks,fonts=fonts,blank_pages=blank,bad_headers=bad_header,text_outside=outside,
        scope_notes=['All non-appendix pages counted conservatively toward 25.',
            'Authentic code strings/comments are retained in the appendix, rather than treated as prose Markdown.',
            'The summary identity table and borderless equation-layout tables are excluded from scientific table numbering.'])
    out=HERE/'qa'/f'{docx.stem}_validation.json';out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({k:result[k] for k in ['status','issues','pages','non_appendix_pages','appendix_start_page','numbered_equations','native_math_count','scientific_tables','source_file_count']},ensure_ascii=False))
    if issues:raise SystemExit(1)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('docx',type=Path);p.add_argument('pdf',type=Path);a=p.parse_args();main(a.docx,a.pdf)
