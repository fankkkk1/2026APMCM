"""Bind exact computational/plotting sources and actual final figure exports."""
from pathlib import Path
import ast
import copy
import hashlib
import json
import shutil
from PIL import Image

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
BASE=ROOT/'competition/paper/full10_sixth_draft_20261128'
FIG=ROOT/'competition/figures/full10_final_paper_20261129'
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,r):Path(p).write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf8')

def main():
    closure=read(BASE/'evidence/scientific_source_closure.json')
    extras=['replay_leads_v4.py','audit_reconstruction_final.py','plot_final_figures.m',
            'replay_validation_final.py','audit_raw_workbooks_final.py','verify_final_replays.py',
            'refine_raw_legend_final.m','refine_oof_spacing_final.m']
    for name in extras:
        p=HERE/'src'/name;relative=p.relative_to(ROOT).as_posix();public='public_sources/'+relative
        destination=HERE/public;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,destination)
        closure['entries'].append(dict(source=relative,public=public,sha256=sha(destination),kind=p.suffix,
            lines=len(destination.read_text(encoding='utf-8-sig').splitlines())))
    closure['complete_source_count']=len(closure['entries']);closure['total_lines']=sum(e['lines'] for e in closure['entries'])
    closure['scope']='Complete inherited scientific sources/configurations and final replay, input audit, comparison and MATLAB plotting entries; document production excluded.'
    for e in closure['entries']:assert sha(HERE/e['public'])==e['sha256']
    save(HERE/'evidence/scientific_source_closure.json',closure)
    template=read(ROOT/'competition/logs/repro/figure.template.json')
    accepted=read(BASE/'evidence/final_figure_bindings.json');records=[]
    tree=ast.parse((HERE/'src/paper_content.py').read_text(encoding='utf8'));captions={}
    for x in ast.walk(tree):
        if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='figure':
            if isinstance(x.args[1],ast.Constant) and isinstance(x.args[2],ast.Constant):captions[x.args[1].value]=x.args[2].value
    out=HERE/'evidence/figure_records';out.mkdir(exist_ok=True)
    plot=HERE/'src/plot_final_figures.m'
    for entry in accepted['figures']:
        id=entry['id'];parent=ROOT/entry['record'];r=copy.deepcopy(read(parent))
        r['record_type']='figure_record';r['figure_id']='B_FINAL_20261129_'+id
        r['inherited_accepted_record']=dict(path=parent.relative_to(ROOT).as_posix(),sha256=sha(parent))
        r['manuscript_embedding']=dict(status='PENDING_FINAL_EXPORT');r['manuscript_claims']=[]
        r['reviews']=dict(data_consistency='PENDING_INDEPENDENT_P2',automated_precheck='PENDING_FINAL_AUDIT',
            final_size_visual='PENDING_ACTUAL_MANUSCRIPT',manuscript_embedding='PENDING_FINAL_EXPORT',records=[])
        changed=id.startswith('result_q2_six_') or id in ['result_q2_progress_relations','raw_q1_coherent_change','result_q3_oof_examples']
        native=ROOT/'competition/figures/full10_sixth_paper_20261128'/f'{id}.fig'
        r['sources'].append(dict(source_id='final_native_fig',path=native.relative_to(ROOT).as_posix(),sha256=sha(native),
            source_reference='Accepted native MATLAB figure, numerical plotting arrays unchanged',variables_and_units={}))
        actual_log=HERE/'logs/matlab_final_labels_frozen.log'
        actual_plot=plot
        if id=='raw_q1_coherent_change':
            actual_plot=HERE/'src/refine_raw_legend_final.m';actual_log=HERE/'logs/matlab_layout_refinements.log'
        if id=='result_q3_oof_examples':
            actual_plot=HERE/'src/refine_oof_spacing_final.m';actual_log=HERE/'logs/matlab_layout_refinements.log'
        r['plotting'].update(backend='MATLAB',matlab_version='R2026b',script=actual_plot.relative_to(ROOT).as_posix(),script_sha256=sha(actual_plot),
            run_record=actual_log.relative_to(ROOT).as_posix(),run_record_sha256=sha(actual_log),target_width_mm=146,
            actual_action='Text/unit labels re-exported, arrays unchanged' if changed else 'Accepted MATLAB exports copied byte-for-byte')
        r['parent_transformations']=r.get('transformations',[])
        r['transformations']=[dict(step_id='final_matlab_label_export',inputs=['final_native_fig'],script=actual_plot.relative_to(ROOT).as_posix(),
            script_sha256=sha(actual_plot),run_record=actual_log.relative_to(ROOT).as_posix(),parameters=dict(numerical_refit=False,physical_width_cm=14.6),
            exclusions_and_counts='No numerical observations or plotted arrays added/removed')]
        for panel in r['panels']:
            panel['source_ids']=list(dict.fromkeys(panel.get('source_ids',[])+['final_native_fig']))
        png=FIG/f'{id}.png';im=Image.open(png);dpi=im.info['dpi'];assert min(dpi)>399
        r['exports']=[]
        for ext in ['.png','.svg','.pdf','.fig']:
            p=png.with_suffix(ext);r['exports'].append(dict(format=ext[1:],path=p.relative_to(ROOT).as_posix(),sha256=sha(p),
                width_mm=im.width/dpi[0]*25.4,height_mm=im.height/dpi[1]*25.4,raster_dpi=list(dpi) if ext=='.png' else None))
        if id in captions:r['caption']['text']=captions[id];r['supported_claim']=captions[id]
        r['unresolved_issues']=['Final P2/W2 and actual manuscript embedding review pending.','Auxiliary SVG glyph outlines and source raster components require individual disposition; final PDF mix is reported separately.']
        target=out/f'{id}.json';save(target,r)
        records.append(dict(id=id,record=target.relative_to(ROOT).as_posix(),record_sha256=sha(target),png=png.relative_to(ROOT).as_posix(),png_sha256=sha(png),
            pdf=png.with_suffix('.pdf').relative_to(ROOT).as_posix(),pdf_sha256=sha(png.with_suffix('.pdf')),relabelled=changed,embedded_planned=entry['embedded']))
    assert len(records)==25
    save(HERE/'evidence/figure_bindings.json',dict(status='EXPORTED_PENDING_FINAL_P2',figures=records))
    production=[]
    for name in ['paper_content.py','document_builder.py','build_final_equations.py','embed_matlab_figures.py',
                 'export_iteration.py','validate_manuscript.py','audit_final_document.py','finalize_final_draft.py',
                 'update_word_fields.py','anonymize_docx.py','export_docx_high_quality.py']:
        p=HERE/'src'/name;production.append(dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)))
    save(HERE/'evidence/document_production_sources.json',dict(scope='Manuscript construction and placement code; numerical/plotting scientific code is fully listed in Appendix B.',files=production))
    print('Bound',len(records),'figures;',closure['complete_source_count'],'scientific source/config files;',closure['total_lines'],'lines')

if __name__=='__main__':main()
