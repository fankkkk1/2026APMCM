"""Word construction using the supplied 2026 template and installed helpers."""
import copy
import json
import re
import sys
from pathlib import Path
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH,WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement,parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm,Pt,RGBColor

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
DEEP=ROOT/'competition/research/b_deep5h_20261126'
SKILL=Path('C:/Users/DELL/.codex/skills/math-modeling/tools/docx/scripts')
sys.path.insert(0,str(SKILL))
import paper_format as pf
from equations import latex2omml
sys.path.insert(0,str(ROOT/'competition/tools'))
from build_templates import make_table

TEMPLATE=ROOT/'research/apmcm_2026_submission_package_20261125/originals/2026 APMCM Summary Sheet.docx'
TEAM=json.loads((ROOT/'competition/config.json').read_text(encoding='utf8'))['team_id']


def math_into(p,latex):p._p.append(parse_xml(latex2omml(latex.replace('\\widehat','\\hat'))))

def typography(text):
    text=str(text)
    for old,new in [('CO2','CO₂'),('m3','m³'),('log10','log₁₀'),('10−12','10⁻¹²'),('10−5','10⁻⁵'),('10−3','10⁻³'),('10−1','10⁻¹')]:
        text=text.replace(old,new)
    return re.sub(r'\bR2\b','R²',text)

def rich(p,text,size=None):
    for n,chunk in enumerate(re.split(r'\$([^$]+)\$',str(text))):
        if n%2:math_into(p,chunk)
        elif chunk:
            r=p.add_run(chunk)
            if size:r.font.size=Pt(size)


class Paper:
    def __init__(self):
        self.doc=pf.new_document(template_path=TEMPLATE,preserve_template_content=False)
        self.math_bank=Document(HERE/'evidence/final_equation_bank.docx')._element.xpath('//m:oMath')
        self.eqn=0;self.figs=[];self.tables=[];self.narrative=[]
        d=self.doc
        definitions=[('Normal',11),('Title',16),('Heading 1',13),('Heading 2',11.5),('Heading 3',11),('Caption',9.2),('Source Code',8)]
        for name,size in definitions:
            if name not in d.styles:d.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
            s=d.styles[name];s.font.name='Consolas' if name=='Source Code' else 'Times New Roman';s.font.size=Pt(size)
            s.font.color.rgb=RGBColor(0,0,0)
            s.paragraph_format.space_after=Pt(4 if name=='Normal' else 3)
            s.paragraph_format.line_spacing=1.03 if name=='Normal' else 1.
            if name.startswith('Heading'):
                s.font.bold=True;s.paragraph_format.keep_with_next=True;s.paragraph_format.space_before=Pt(8)
                ppr=s.element.get_or_add_pPr();old=ppr.find(qn('w:outlineLvl'))
                if old is None:old=OxmlElement('w:outlineLvl');ppr.append(old)
                old.set(qn('w:val'),str(int(name[-1])-1))
        for s in d.sections:
            s.different_first_page_header_footer=False
            for part in [s.header,s.footer]:
                for p in part.paragraphs:p.clear()
            p=s.header.paragraphs[0];p.style=d.styles['Normal'];p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(14.65),WD_TAB_ALIGNMENT.RIGHT)
            p.add_run(TEAM+'\t');p.add_run('Page ')
            f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),' PAGE ');p._p.append(f)
            for r in p.runs:r.font.size=Pt(9)
            for n in list(s._sectPr.findall(qn('w:pgNumType'))):s._sectPr.remove(n)
        d.core_properties.author=d.core_properties.last_modified_by=d.core_properties.comments=''
        d.core_properties.title='Spectral Reconstruction, Integral-Consistent Signals, and Causal Gas Soft Sensing in Converter Steelmaking'
        d.core_properties.subject='2026 APMCM Problem B'

    def p(self,text):
        text=typography(text)
        for piece in text.strip().split('\n\n'):
            p=self.doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
            rich(p,' '.join(piece.split()));self.narrative.append(' '.join(piece.split()))

    def h(self,text,level=1,page=False):
        p=self.doc.add_paragraph(text,style=f'Heading {level}')
        if page:p.paragraph_format.page_break_before=True
        self.narrative.append(text)

    def eq(self,latex):
        from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
        self.eqn+=1
        table=self.doc.add_table(rows=1,cols=2)
        table.autofit=False
        for cell,width in zip(table.rows[0].cells,[13.6,1.0]):cell.width=Cm(width)
        borders=OxmlElement('w:tblBorders')
        for edge in ['top','left','bottom','right','insideH','insideV']:
            e=OxmlElement('w:'+edge);e.set(qn('w:val'),'nil');borders.append(e)
        table._tbl.tblPr.append(borders)
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        p=table.cell(0,0).paragraphs[0]
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        para=OxmlElement('m:oMathPara')
        pr=OxmlElement('m:oMathParaPr');jc=OxmlElement('m:jc');jc.set(qn('m:val'),'center');pr.append(jc);para.append(pr)
        eq=copy.deepcopy(self.math_bank[self.eqn-1])
        for nary in eq.findall('.//'+qn('m:nary')):
            pr=nary.find(qn('m:naryPr'))
            if pr is None:pr=OxmlElement('m:naryPr');nary.insert(0,pr)
            char=pr.find(qn('m:chr'))
            if char is not None and char.get(qn('m:val')) in ['∑','∏']:
                lim=pr.find(qn('m:limLoc'))
                if lim is None:lim=OxmlElement('m:limLoc');pr.append(lim)
                lim.set(qn('m:val'),'undOvr')
        para.append(eq);p._p.append(para)
        number=table.cell(0,1);number.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
        np=number.paragraphs[0];np.alignment=WD_ALIGN_PARAGRAPH.RIGHT
        np.add_run(f'({self.eqn})').font.size=Pt(9)
        for cell in table.rows[0].cells:
            for pp in cell.paragraphs:
                pp.paragraph_format.space_after=Pt(3)
                pp.paragraph_format.space_before=Pt(1)
                pp.paragraph_format.line_spacing=1

    def table(self,caption,header,rows,widths=None,math_columns=()):
        caption=typography(caption);header=[typography(x) for x in header]
        rows=[[v if ci in math_columns else typography(v) for ci,v in enumerate(row)] for row in rows]
        n=len(self.tables)+1;c=self.doc.add_paragraph(f'Table {n}. {caption}','Caption');c.paragraph_format.keep_with_next=True
        t=make_table(self.doc,[header]+[['' for _ in header] for _ in rows])
        for ri,values in enumerate(rows,1):
            for ci,value in enumerate(values):
                p=t.cell(ri,ci).paragraphs[0];p.clear()
                if ci in math_columns:math_into(p,str(value))
                else:rich(p,str(value),9)
        for ri,row in enumerate(t.rows):
            pr=row._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_after=Pt(2);p.paragraph_format.space_before=Pt(2);p.paragraph_format.line_spacing=1
                    p.paragraph_format.keep_with_next=ri<len(t.rows)-1
                    p.alignment=WD_ALIGN_PARAGRAPH.LEFT
                    for r in p.runs:r.font.size=Pt(9)
        if widths:
            t.autofit=False
            for row in t.rows:
                for cell,w in zip(row.cells,widths):cell.width=Cm(w)
        self.tables.append(dict(number=n,caption=caption,header=header,rows=rows))

    def fig(self,path,caption,width=14.6):
        caption=typography(caption)
        n=len(self.figs)+1;p=self.doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next=True;p.paragraph_format.space_after=Pt(2)
        path=Path(path);path=path if path.is_absolute() else ROOT/path
        p.add_run().add_picture(str(path),width=Cm(width))
        c=self.doc.add_paragraph(f'Figure {n}. {caption}','Caption');c.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
        c.paragraph_format.keep_with_next=False
        self.figs.append(dict(number=n,path=str(path.relative_to(ROOT)),caption=caption,width_cm=width))

    def front(self,title,abstract):
        self.doc.core_properties.title=title
        p=self.doc.add_paragraph('2026 APMCM Summary Sheet');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].bold=True;p.runs[0].font.size=Pt(13)
        t=make_table(self.doc,[['Team Number',TEAM],['Problem Chosen','B']])
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_after=Pt(1)
                    for r in p.runs:r.font.size=Pt(10)
        # This front sheet table is not a scientific numbered table.
        p=self.doc.add_paragraph(title,'Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p=self.doc.add_paragraph('Abstract');p.runs[0].bold=True
        self.p(abstract)
        self.p('Keywords: flame spectrum; nonnegative reconstruction; oxygen-progress clock; causal soft sensing; heat-wise validation')
        self.doc.add_page_break();self.doc.add_paragraph('Contents','Title')
        p=self.doc.add_paragraph();f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),' TOC \\o "1-2" \\h \\z \\u ');p._p.append(f)
        self.doc.add_page_break()

    def source(self,label,text):
        self.h(label,3)
        for line in text.splitlines():
            p=self.doc.add_paragraph(style='Source Code');p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.keep_with_next=False;p.paragraph_format.widow_control=False
            p.add_run(line.expandtabs(4))

    def save(self,name):
        path=HERE/name
        if path.exists():raise FileExistsError(path)
        self.doc.save(path)
        (HERE/(Path(name).stem+'_structure.json')).write_text(json.dumps(dict(equations=self.eqn,
            figures=self.figs,tables=self.tables,narrative=self.narrative),ensure_ascii=False,indent=2),encoding='utf8')
        return path


if __name__=='__main__':
    p=Paper();p.front('Integral-Consistent Reconstruction and Causal Gas Soft Sensing',
        'Ten converter heats are used to reconstruct flame spectra, oxygen supply and receiving-analyzer gas signals. A nonnegative spline flow and its integral share one parameterization. Current and past optical features are evaluated with complete heats withheld, and the gas targets retain their stated volumetric-flow units.')
    p.h('1 Model and Data');p.p('The nonnegative oxygen-flow model and its cumulative volume are linked by integration. Figure 1 is an existing MATLAB evidence figure used to test the document export chain.')
    p.eq(r'\hat C(t)=C(0)+\int_0^t q(s)\,ds,\qquad q(t)\geq0.')
    p.fig(DEEP/'figures/result_q2_clock_profiles.png','An existing same-state clock comparison, included only in this layout check.')
    p.h('References');p.p('[1] APMCM Organizing Committee. 2026 APMCM Problem B and Attachments 1–10. 2026.')
    print(p.save('layout_smoke.docx'))
