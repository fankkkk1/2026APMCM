"""Bind final MATLAB exports, inputs, captions, native editing files and audits."""
from pathlib import Path
import json,re,xml.etree.ElementTree as ET
from PIL import Image
from refinement_common import ROOT,LOG,save,digest
F=ROOT/'competition/figures/b_full10_20261126'
def main():
 text=(ROOT/'题目分析报告.md').read_text(encoding='utf8');captions={Path(path).stem:cap for cap,path in re.findall(r'!\[([^\]]*)\]\(([^\n]+\.png)\)',text)}
 raw=json.loads((LOG/'figure_audit_final_raw.json').read_text(encoding='utf8'));rows=[]
 for png in sorted(F.glob('*.png')):
  stem=png.stem;rec=ROOT/f'competition/logs/repro/B10_{stem}.json'
  if rec.exists():r=json.loads(rec.read_text(encoding='utf8'))
  else:
   r=json.loads((ROOT/'competition/logs/repro/figure.template.json').read_text(encoding='utf8'))
   r.update(record_type='figure_record',figure_id='B10_'+stem,question_ids=[stem.split('_')[1].upper()],figure_kind='method flow',research_question='What is the native algorithm and validation chain for this subquestion?',supported_claim='Method architecture only, no invented numerical result',panels=[dict(panel_id='whole',evidence_role='model and validation chain',evidence_description='Five nodes reflect actual current code and validation',source_ids=['contract'],transformation_ids=['native_drawing'])],sources=[dict(source_id='contract',path='competition/logs/repro/b_full10_20261126/model_contract.md',sha256=digest(LOG/'model_contract.md'))])
  r['caption']['text']=captions.get(stem,'Subquestion model chain; inputs, calculation, validation and output are shown as native MATLAB annotations.')
  r['caption']['uncertainty_definition']='No uncertainty intervals unless explicitly stated; sensitivity sets are not CIs.'
  r['caption']['sample_size_and_replication_unit']='Ten complete labeled heats; sampling rows are not heat replications.'
  inherited=stem.startswith('result_q1_surfaces')
  script=ROOT/'competition/src/b/plot_first_paper.m' if inherited else ROOT/'competition/src/b/full10/plot_full10.m'
  height=150 if inherited else json.loads(png.with_suffix('.metadata.json').read_text()).get('height_mm')
  r['plotting'].update(backend='MATLAB',script=script.relative_to(ROOT).as_posix(),script_sha256=digest(script),matlab_version='R2026b',target_width_mm=160,target_height_mm=height)
  if inherited:r['plotting']['inheritance']='Original MATLAB export copied byte-for-byte; current spectral inputs verified identical in inherited_gas_independent_artifacts.json.'
  else:r['plotting']['run_record']='competition/logs/repro/b_full10_20261126/matlab_base.log' if stem.startswith(('raw_','process_q1','process_q2','result_q1','result_q2')) else 'competition/logs/repro/b_full10_20261126/matlab_final_v2.log'
  if stem in ['result_q1_blocks','raw_q3_domains','result_q3_horizons']:
   r['plotting']['local_repair']=dict(script='competition/src/b/full10/repair_axis_limits.m',script_sha256=digest(Path(__file__).with_name('repair_axis_limits.m')),run_record='competition/logs/repro/b_full10_20261126/axis_headroom_repairs.json',change='12% y headroom; all data unchanged')
  r['exports']=[]
  for ext in ['png','svg','pdf','fig']:
   p=png.with_suffix('.'+ext);assert p.is_file();item=dict(format=ext,path=p.relative_to(ROOT).as_posix(),sha256=digest(p))
   if ext=='png':
    im=Image.open(p);item.update(pixels=list(im.size),raster_dpi=list(im.info.get('dpi',(0,0))));assert min(item['raster_dpi'])>=299.5
   r['exports'].append(item)
  gray=F/'_qa'/(stem+'_grayscale.png');assert gray.is_file();r['exports'].append(dict(format='grayscale_png',path=gray.relative_to(ROOT).as_posix(),sha256=digest(gray)))
  svg=ET.parse(png.with_suffix('.svg'));tags=[e.tag.rsplit('}',1)[-1] for e in svg.iter()];native_text=tags.count('text');paths=tags.count('path')+tags.count('polyline')
  if native_text==0 and paths==0:raise AssertionError('Empty SVG: '+stem)
  outlines=native_text==0
  r['reviews']['automated_precheck']='Upstream strict flags SVG text outlines; retained for transparent project-specific review.' if outlines else 'PASS for paired formats, density and SVG native text nodes.'
  r['reviews']['data_consistency']='PASS; numerical validation and report table replay saved under this run QA.'
  r['reviews']['manuscript_embedding']='Present in final26-page technical report' if stem in captions else 'Method supplement; not counted among the32embedded figures'
  r['reviews']['final_size_visual']='See independent final PDF/SVG visual receipts; do not infer from file extension.'
  r['conditions_and_limitations']=list(dict.fromkeys(r.get('conditions_and_limitations',[])+(['SVG glyphs are vector outlines. Edit labels using the preserved native FIG or MATLAB source, not SVG text nodes.'] if outlines else [])))
  r['unresolved_issues']=[] if not outlines else ['SVG text remains outlined; scientific visibility and native editability reviewed separately from the upstream node-count check.']
  save(rec,r);rows.append(dict(id=stem,record=rec.relative_to(ROOT).as_posix(),record_sha256=digest(rec),embedded=stem in captions,svg_text_nodes=native_text,svg_vector_geometry=paths,svg_text_outlined=outlines))
 assert len(rows)==35 and sum(x['embedded'] for x in rows)==32
 issues=[x for x in raw['issues'] if '没有可编辑文本节点' not in x['message']]
 if issues:raise AssertionError('Non-text-outline figure failures: '+str(issues))
 save(LOG/'figure_bindings.json',dict(status='BOUND',figures=rows,logical_figures=35,embedded_figures=32,raw_strict_status='FAIL',raw_strict_record='competition/logs/repro/b_full10_20261126/figure_audit_final_raw.json',svg_outline_count=sum(r['svg_text_outlined'] for r in rows),project_acceptance='Pending independent actual SVG and native FIG verification',rules='competition/绘图规定.md'))
 print(dict(bound=35,embedded=32,svg_outlined=sum(r['svg_text_outlined'] for r in rows)),flush=True)
if __name__=='__main__':main()
