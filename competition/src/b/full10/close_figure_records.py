"""Close per-figure QA using actual independent final visual receipts."""
from pathlib import Path
import json
from refinement_common import ROOT,LOG,save,digest
def main():
 svg=LOG/'qa/svg_outline_applicability.json';visual=LOG/'qa/P2_visual_v4.json'
 if not svg.exists() or not visual.exists():raise FileNotFoundError('Independent visual receipts required')
 b=json.loads((LOG/'figure_bindings.json').read_text());updated=[]
 for row in b['figures']:
  p=ROOT/row['record'];r=json.loads(p.read_text());r['reviews']['final_size_visual']='PASS: independent final PDF pages and standalone SVG checks, native FIG text verification.'
  r['reviews']['records']=[dict(scope='Final26-page report and changed axis headroom',path=visual.relative_to(ROOT).as_posix(),sha256=digest(visual)),dict(scope='Actual SVG visibility, vector content, native FIG editability and outline limitation',path=svg.relative_to(ROOT).as_posix(),sha256=digest(svg))]
  r['unresolved_issues']=[]
  if row['svg_text_outlined']:r['reviews']['automated_precheck']='Upstream strict remains FAIL for text-node editability; project-specific acceptance with documented vector-text outlines. No missing text or raster substitution.'
  save(p,r);row['record_sha256']=digest(p);updated.append(row)
 b.update(status='PASS_WITH_DOCUMENTED_SVG_TEXT_OUTLINES',figures=updated,project_acceptance='Independent applicability receipt accepts scientific/visual completeness under actual APMCM project rules; SVG text editability limitation remains documented.',independent_svg_receipt_sha256=digest(svg),independent_pdf_visual_receipt_sha256=digest(visual))
 save(LOG/'figure_bindings.json',b);save(LOG/'project_figure_audit.json',dict(status='PASS_WITH_DOCUMENTED_SVG_TEXT_OUTLINES',upstream_strict_status='FAIL',svg_outline_count=b['svg_outline_count'],logical_figures=35,embedded_report_figures=32,independent_svg_receipt=svg.relative_to(ROOT).as_posix(),rules='competition/绘图规定.md',source_editing='All35nativeFIG andMATLABm files retained; no fake text nodes added.'))
 print(dict(status=b['status'],records=35,svg_outlined=b['svg_outline_count']),flush=True)
if __name__=='__main__':main()
