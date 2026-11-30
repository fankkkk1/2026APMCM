"""Compact the full source appendix without changing scientific programs."""
from pathlib import Path
from copy import deepcopy
from collections import defaultdict
import hashlib,json,re
from zipfile import ZipFile
from lxml import etree
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt,Cm

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
BASE=HERE.parent/'full10_submission_format_20261129'
TARGET=HERE/'Bapmcm26308942.docx'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def disable_grid(paragraph):
    pr=paragraph._p.get_or_add_pPr();old=pr.find(qn('w:snapToGrid'))
    if old is None:old=OxmlElement('w:snapToGrid');pr.append(old)
    old.set(qn('w:val'),'0')
def no_section_grid(section):
    grid=section.find(qn('w:docGrid'))
    if grid is None:grid=OxmlElement('w:docGrid');section.append(grid)
    grid.set(qn('w:type'),'none')
def main():
    if TARGET.exists():raise FileExistsError(TARGET)
    doc=Document(BASE/'Bapmcm26308942.docx')
    manifest=json.loads((BASE/'evidence/scientific_source_closure.json').read_text(encoding='utf8'))
    assert len(manifest['entries'])==74
    maths=[etree.tostring(m,method='c14n') for m in doc._element.xpath('.//m:oMath')]
    paragraphs=list(doc.paragraphs);b1=next(i for i,p in enumerate(paragraphs) if p.text=='B.1 Software and execution')
    b2=next(i for i,p in enumerate(paragraphs) if p.text=='B.2 Complete source listings')
    # B.1 remains ordinary 11pt prose; turn off inherited grid-only spacing so
    # the explanation fits a single page and B.2 can start cleanly after it.
    for p in paragraphs[b1+1:b2]:
        disable_grid(p);p.alignment=WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing=Pt(13.5);p.paragraph_format.space_after=Pt(4)
    heading=paragraphs[b2]
    # End the original body section immediately before B.2. The next section is
    # wider portrait code, leaving all original scientific page geometry intact.
    boundary=OxmlElement('w:p');heading._p.addprevious(boundary)
    ppr=OxmlElement('w:pPr');boundary.append(ppr)
    old_section=deepcopy(doc.sections[0]._sectPr)
    for t in old_section.findall(qn('w:type')):old_section.remove(t)
    next_page=OxmlElement('w:type');next_page.set(qn('w:val'),'nextPage');old_section.append(next_page)
    ppr.append(old_section)
    final_section=doc._element.body.sectPr
    margins=final_section.find(qn('w:pgMar'))
    margins.set(qn('w:left'),str(round(Cm(2).twips)));margins.set(qn('w:right'),str(round(Cm(2).twips)))
    for element in final_section.findall(qn('w:type')):final_section.remove(element)
    start=OxmlElement('w:type');start.set(qn('w:val'),'nextPage');final_section.append(start)
    for n in list(final_section.findall(qn('w:pgNumType'))):final_section.remove(n)
    no_section_grid(final_section)
    heading.paragraph_format.page_break_before=False
    # Body paragraph containing the section boundary must not create an extra
    # visible line before the forced next-page section.
    bp=Paragraph(boundary,doc._body);bp.paragraph_format.space_before=Pt(0);bp.paragraph_format.space_after=Pt(0)
    bp.paragraph_format.line_spacing=Pt(1);disable_grid(bp)
    note=OxmlElement('w:p');heading._p.addnext(note);np=Paragraph(note,doc._body)
    np.add_run('Complete source text is retained below. Byte-identical copies share one full listing, with both file paths identified. The accompanying archive retains every original file.')
    np.alignment=WD_ALIGN_PARAGRAPH.LEFT;np.paragraph_format.line_spacing=Pt(11.5);np.paragraph_format.space_after=Pt(5)
    disable_grid(np)
    for r in np.runs:r.font.name='Times New Roman';r.font.size=Pt(10)
    # Identify truly identical sources by their bound original bytes; retain
    # final-path text and replace only a duplicate listing with an explicit alias.
    groups=defaultdict(list)
    for index,entry in enumerate(manifest['entries'],1):groups[entry['sha256']].append((index,entry))
    aliases=[]
    for group in groups.values():
        if len(group)<2:continue
        canonical=group[-1][0]
        for index,entry in group[:-1]:
            expected=f"B.2.{index} {entry['source']}"
            ph=next(p for p in doc.paragraphs if p.text==expected)
            node=ph._p.getnext();removed=0
            while node is not None:
                p=Paragraph(node,doc._body)
                if re.match(r'^B\.2\.\d+ ',p.text):break
                if p.style.style_id=='SourceCode':
                    following=node.getnext();node.getparent().remove(node);node=following;removed+=1
                else:raise AssertionError(('Unexpected duplicate listing content',p.text))
            assert removed==entry['lines']==187
            explanation=OxmlElement('w:p');ph._p.addnext(explanation);p=Paragraph(explanation,doc._body)
            canonical_entry=manifest['entries'][canonical-1]
            p.add_run(f"This 187-line file is byte-identical to B.2.{canonical}, {canonical_entry['source']}; its complete source is printed there. The archive retains both original files.")
            p.paragraph_format.line_spacing=Pt(11.5);p.paragraph_format.space_after=Pt(5);disable_grid(p)
            for r in p.runs:r.font.name='Times New Roman';r.font.size=Pt(10)
            aliases.append(dict(section=index,source=entry['source'],canonical_section=canonical,
                                sha256=entry['sha256'],source_lines=entry['lines']))
    # Exact 9.6 pt lines for readable 8 pt code; retain blank lines, comments,
    # indentation, full numeric constants and every original source character.
    for p in doc.paragraphs:
        if p.style.style_id=='SourceCode':
            disable_grid(p);p.paragraph_format.line_spacing=Pt(9.6)
            p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.keep_with_next=False;p.paragraph_format.widow_control=False
        elif re.match(r'^B\.2\.\d+ ',p.text):
            disable_grid(p);p.paragraph_format.line_spacing=Pt(12)
            p.paragraph_format.space_before=Pt(7);p.paragraph_format.space_after=Pt(3)
            p.paragraph_format.keep_with_next=True
            for r in p.runs:r.font.size=Pt(10)
    style=doc.styles['Source Code'];style.font.name='Consolas';style.font.size=Pt(8)
    style.paragraph_format.line_spacing=Pt(9.6);style.paragraph_format.space_after=Pt(0)
    # Shared header keeps the original content-width alignment; code has more
    # horizontal room while the team/page header remains consistent across sections.
    assert len(doc.sections)==2
    assert maths==[etree.tostring(m,method='c14n') for m in doc._element.xpath('.//m:oMath')]
    printed=[p.text for p in doc.paragraphs if p.style.style_id=='SourceCode']
    assert len(printed)==9213
    doc.save(TARGET)
    with ZipFile(BASE/'Bapmcm26308942.docx') as a,ZipFile(TARGET) as b:
        media=[n for n in a.namelist() if n.startswith('word/media/')]
        assert len(media)==22 and all(a.read(n)==b.read(n) for n in media)
    report=dict(status='COMPACT_LAYOUT_BUILT',baseline_pdf_pages=286,all_original_source_paths=74,
        unique_full_listings=73,original_lines=9400,printed_unique_lines=9213,identical_source_aliases=aliases,
        source_font_pt=8,source_line_spacing_pt=9.6,source_grid_snap=False,code_section_side_margins_cm=2,
        source_characters_unchanged=True,blank_lines_and_comments_preserved=True,
        code_summary='Exact duplicate source is printed once with explicit aliases; no program is replaced by pseudocode or excerpts.')
    (HERE/'evidence/compaction_contract.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))
if __name__=='__main__':main()
