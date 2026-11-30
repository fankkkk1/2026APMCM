"""Bind the fourth draft to actual inherited and replayed scientific evidence."""
import ast
import copy
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
PARENT=ROOT/'competition/paper/full10_third_draft_20261128'
FIG=ROOT/'competition/figures/full10_fourth_paper_20261128'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):return Path(p).relative_to(ROOT).as_posix()


def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def save(p,r):Path(p).write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf8')


def main():
    contract=read(HERE/'evidence/revision_contract.json')
    for e in contract['preserve_parent']:assert sha(ROOT/e['path'])==e['sha256']
    manifest=read(PARENT/'evidence/scientific_source_closure.json')
    for e in manifest['entries']:assert sha(HERE/e['public'])==e['sha256']
    additions=[]
    for name in ['replay_leads_v4.py','prepare_diagnostics_v4.py','plot_horizons_v4.m']:
        p=HERE/'src'/name;public=HERE/'public_sources'/p.relative_to(ROOT)
        public.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,public)
        e=dict(source=rel(p),public=public.relative_to(HERE).as_posix(),sha256=sha(p),
            lines=len(p.read_text(encoding='utf-8-sig').splitlines()),kind=p.suffix)
        additions.append(e)
    manifest['entries'].extend(additions)
    manifest.update(complete_source_count=len(manifest['entries']),total_lines=sum(e['lines'] for e in manifest['entries']),
        v4_additions=additions,scope='Complete inherited scientific sources and configurations plus actual fourth-draft replay, diagnostics and MATLAB drawing source; internal document production excluded.')
    save(HERE/'evidence/scientific_source_closure.json',manifest)
    captions={}
    for n in ast.walk(ast.parse((HERE/'src/paper_content.py').read_text(encoding='utf8'))):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='figure' and len(n.args)>2:
            if isinstance(n.args[1],ast.Constant) and isinstance(n.args[2],ast.Constant):captions[n.args[1].value]=n.args[2].value
    upstream=read(PARENT/'evidence/final_figure_bindings_v3.json')
    dest=HERE/'evidence/figure_records';dest.mkdir(exist_ok=True)
    bindings=[]
    for b in upstream['figures']:
        fid=b['id'];image=FIG/(fid+'.png');prior=ROOT/b['record']
        assert sha(prior)==b['record_sha256']
        if fid!='process_q3_horizons':
            assert sha(image)==b['png_sha256']
            r=copy.deepcopy(read(prior))
            r['inheritance_v4']=dict(record=rel(prior),sha256=sha(prior),image_unchanged=True,
                scientific_acceptance='Inherited byte-identical MATLAB image; caption reviewed in current manuscript.')
        else:
            r=read(ROOT/'competition/logs/repro/figure.template.json')
            r.update(record_type='figure_record',question_ids=['q3'],figure_kind='process',
                research_question=read(HERE/'evidence/horizon_figure_contract.json')['research_question'])
            inp=HERE/'results/diagnostics_v4/horizon_metrics.csv'
            script=HERE/'src/plot_horizons_v4.m';log=HERE/'logs/matlab_v4_horizons.log'
            r['panels']=[dict(panel_id=chr(97+j),evidence_role=f'{gas} predictive lead response',
                evidence_description='Equal-heat held-heat RMSE on common receiver targets',source_ids=['metrics']) for j,gas in enumerate(['CO2','CO'])]
            r['sources']=[dict(source_id='metrics',path=rel(inp),sha256=sha(inp),variables_and_units={'H':'s','rmse':'m3/s'},
                source_reference='Saved source-only seven-lead replay; ten current heats')]
            r['transformations']=[dict(step_id='lead_replay',script=rel(HERE/'src/replay_leads_v4.py'),
                script_sha256=sha(HERE/'src/replay_leads_v4.py'),run_record=rel(HERE/'runs/full_01/run.json'),
                run_record_sha256=sha(HERE/'runs/full_01/run.json'),parameters={'leads_s':list(range(0,61,10)),'start_s':60,'mixture_weight':.5},
                exclusions_and_counts='Same 12,389 receiver targets at each lead, each from ten held heats; full-prefix origin features.')]
            r['plotting'].update(backend='MATLAB',matlab_version='R2026b',script=rel(script),script_sha256=sha(script),
                inputs=[rel(inp)],run_record=rel(log),run_record_sha256=sha(log),target_width_mm=146,target_height_mm=77,
                font_names=['Arial'],minimum_font_size_pt=8)
            r['conditions_and_limitations']=['Developmental reuse of ten heats; no invented interval.',
                'Separate refit at each lead/cropped support, not a complete H0 frozen bundle rollout.',
                'The CO adverse comparison at H=60 remains visible; no physical lag estimate is inferred.']
            r['reviews'].update(data_consistency='PENDING_P2',final_size_visual='PENDING_FINAL_PAGE',manuscript_embedding='PENDING_EXPORT')
        r.update(figure_id='B_PAPER28_V4_'+fid,supported_claim=captions.get(fid,read(prior).get('supported_claim')))
        r['caption']['text']=captions.get(fid,r['caption'].get('text'))
        im=Image.open(image);dpi=im.info.get('dpi',(0,0));assert min(dpi)>299
        r['exports']=[dict(format=suffix[1:],path=rel(image.with_suffix(suffix)),sha256=sha(image.with_suffix(suffix)),
            width_mm=im.width/dpi[0]*25.4,height_mm=im.height/dpi[1]*25.4,raster_dpi=list(dpi) if suffix=='.png' else None) for suffix in ['.png','.pdf','.svg','.fig']]
        r['manuscript_claims']=[];r['manuscript_embedding']=dict(status='PENDING_FOURTH_DRAFT_EXPORT')
        record=dest/(fid+'.json');save(record,r)
        bindings.append(dict(id=fid,revised=fid=='process_q3_horizons',record=rel(record),record_sha256=sha(record),png=rel(image),png_sha256=sha(image)))
    save(HERE/'evidence/figure_bindings_v4.json',dict(status='PENDING_P2_AND_EMBEDDING',figures=bindings,
        changed_candidates=1,total_candidates=len(bindings)))
    print(json.dumps(dict(source_files=len(manifest['entries']),source_lines=manifest['total_lines'],figure_candidates=len(bindings))))


if __name__=='__main__':main()
