"""Close actual figure provenance and freeze reviewed deliverables, never early."""
import argparse
import ast
import hashlib
import importlib.metadata
import json
import shutil
from datetime import datetime,timedelta,timezone
from pathlib import Path
import re
import numpy as np
import pandas as pd
from PIL import Image
import pymupdf

ROOT=Path(__file__).resolve().parents[3]
R=ROOT/'competition/logs/repro/b_refinement_20261126_1011'
RESULT=ROOT/'competition/results/b_refinement_20261126'
FIG=ROOT/'competition/figures/b_refinement_20261126'
TZ=timezone(timedelta(hours=8))
FINAL_VERSION='v8'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(p):return str(p.relative_to(ROOT)).replace('\\','/')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,value):p.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8',newline='\n')


def preflight():
    index_path=ROOT/'competition/data/derived/B_2026/index.json';index=read(index_path)
    for row in index:assert digest(ROOT/row['path'])==row['sha256']
    payload=read(R/'report_inputs.json')
    assert digest(ROOT/payload['report'])==payload['sha256']
    for item in payload['inputs']:assert digest(ROOT/item['path'])==item['sha256']
    assert digest(ROOT/'competition/src/b/refinement_report.py')==payload['builder_sha256']
    external=read(R/'external_source.json');assert digest(Path(external['attachment_path']))==external['sha256']
    old=ROOT/'competition/logs/repro/b_preparation_20261126'
    dependencies=[old/'prototype_config.json',old/'oxygen_smoothing_cv_v1/selected_oxygen_signals.csv',
        old/'oxygen_smoothing_cv_v1/selected_parameters.json',old/'oxygen_smoothing_cv_v1/design.json',
        old/'oxygen_smoothing_cv_v1/run.json',old/'data_audit.json',old/'data_contract.json',
        old/'reading_notes.md',old/'sources/manifest.json',ROOT/'setup_validation/environment_paths.json',
        ROOT/'requirements-modeling.in',ROOT/'requirements-modeling.lock.txt',
        ROOT/'utils/apply_publication_style.m',ROOT/'utils/export_publication_figure.m',ROOT/'utils/audit_publication_figure.m',
        ROOT/'competition/src/b/oxygen_smoothing_selection.py']
    assert digest(dependencies[-1])==read(old/'oxygen_smoothing_cv_v1/run.json')['code_sha256']
    result=dict(status='PASS',scope='Frozen input/payload/dependency integrity, no model refits',
        npz_inputs_checked=len(index),report_payloads_checked=len(payload['inputs']),external_attachment_checked=True,
        dependencies=[dict(path=rel(p),sha256=digest(p)) for p in dependencies])
    write(R/'final_integrity_preflight.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='dependencies'},ensure_ascii=False))
    return dependencies


def close_figures():
    timestamp=datetime.now(TZ).isoformat();native=read(R/'native_figure_audit.json')
    assert native['status']=='PASS' and native['series_checked']==19
    visual=dict(recorded_at=timestamp,recorded_by='Primary agent from independent-review messages',
        reviewer='Independent b_m1_review agent',status='PASS',
        standalone='Actually viewed all three color and all three grayscale exports; labels, units, marker semantics, bounds and readability checked',
        internal_embedding='Actually viewed v7 full mathematics and final v8 local index-wrap fix plus figure pages; plot/caption adjacency and final-size readability checked',
        exclusions='No final English competition manuscript or its embedding has been completed')
    write(R/'qa/figure_visual_receipt.json',visual)
    for fid,page,height in [('B_REF_Q1',3,90),('B_REF_Q2',6,100),('B_REF_Q3',9,100)]:
        file=ROOT/f'competition/logs/repro/{fid}.json';rec=read(file)
        meta=read(FIG/(fid+'.metadata.json'));svg=FIG/(fid+'.svg');png=FIG/(fid+'.png');pdf=FIG/(fid+'.pdf')
        xml=svg.read_text(encoding='utf8');assert '<image' not in xml
        doc=pymupdf.open(pdf);assert len(doc)==1
        actual_w=doc[0].rect.width/72*25.4;actual_h=doc[0].rect.height/72*25.4
        rec['plotting'].update(matlab_version=meta['matlab_version'],script_sha256=digest(ROOT/rec['plotting']['script']),
            run_record=rel(R/'matlab_figures_v3.log'),target_width_mm=180,target_height_mm=height,
            base_minimum_font_size_pt=8,vector_canvas_note='MATLAB outer bounds quantized to integer PDF points; actual dimensions saved per export')
        units={
            'B_REF_Q1':{'attachment':'Categorical attachment identifier, not continuous time','relative_l2':'Dimensionless within-heat case-average reconstruction error','iterations':'Integer algorithm iterations; not independent replicates'},
            'B_REF_Q2':{'threshold_m3_s':'CO2 onset threshold, m3/s','mae_s':'Equal-heat onset timing MAE, s','linear_trend_tau_s':'Local diagnostic delay under linear trend, s','quadratic_trend_tau_s':'Local diagnostic delay under quadratic trend, s'},
            'B_REF_Q3':{'horizon_s':'Fixed forecast horizon, s','rmse':'Equal-heat mean RMSE, m3/s','n':'Identical 11030 receiver records at all horizons','gas':'CO2 or CO, categorical target'}}
        rec['plotting']['input_variables_and_units']=units[fid]
        for source in rec['sources']:
            source_path=ROOT/source['path']
            if source_path.suffix=='.csv':
                if fid=='B_REF_Q1':defined={'heat':'Categorical heat identifier','relative_l2':'Dimensionless within-heat case-average error','axis':'Time or wavelength missing-axis category'}
                elif source_path.name=='onset_macro.csv':defined={'threshold_m3_s':'CO2 onset threshold, m3/s','mae_s':'Equal-heat timing MAE, s'}
                elif source_path.name=='local_profile_summary.csv':defined={'best_tau_s':'Local diagnostic delay, s','trend_degree':'Linear=1 or quadratic=2 trend order'}
                else:defined={'horizon_s':'Forecast horizon, s','rmse':'Equal-heat mean RMSE, m3/s','n':'Number of receiver records','gas':'Categorical CO2/CO target'}
                columns=set(pd.read_csv(source_path,nrows=0).columns)
                assert set(defined)<=columns
                source['variables_and_units']=defined
            else:
                obj=read(source_path)
                if isinstance(obj,list):source['variables_and_units']={'iterations':'Integer iteration count','converged':'Boolean numerical stopping flag','failure':'Null or failure category'}
                else:source['variables_and_units']={k:('Elapsed computational wall time, s' if k=='seconds' else 'Execution/model metadata; not process measurements') for k in ['status','seconds','scope'] if k in obj}
        rec['panels'][1]['evidence_role']={'B_REF_Q1':'different_missing_axis_validation','B_REF_Q2':'trend_model_sensitivity','B_REF_Q3':'second_target_comparison'}[fid]
        rec['exports']=[]
        for suffix in ['svg','png','pdf','fig']:
            p=FIG/(fid+'.'+suffix)
            item=dict(format=suffix,path=rel(p),sha256=digest(p),width_mm=actual_w if suffix in ['svg','pdf'] else 180,
                height_mm=actual_h if suffix in ['svg','pdf'] else height,raster_dpi=300 if suffix=='png' else None)
            if suffix=='png':
                with Image.open(p) as im:item['width_px'],item['height_px']=im.size;item['dpi_metadata']=im.info.get('dpi')
            rec['exports'].append(item)
        gray=FIG/'_qa'/(fid+'_grayscale.png')
        rec['exports'].append(dict(format='grayscale_png',path=rel(gray),sha256=digest(gray),raster_dpi=300))
        for source in rec['sources']:assert digest(ROOT/source['path'])==source['sha256']
        for t in rec['transformations']:
            assert digest(ROOT/t['script'])==t['script_sha256']
            for p,h in zip(t['output_path'],t['output_sha256']):assert digest(ROOT/p)==h
        rec['reviews'].update(data_consistency='passed_native_FIG_to_CSV_replay',automated_precheck='passed_bounded_MATLAB_precheck',
            final_size_visual='passed_at_180mm_in_internal_analysis',schematic_semantics='not_applicable',
            manuscript_embedding='not_done_final_English_competition_paper',internal_analysis_embedding='passed_'+FINAL_VERSION)
        rec['reviews']['records']=[
            dict(check='native_figure_values',status='PASS',evidence=rel(R/'native_figure_audit.json'),
                aggregate_series=19,aggregate_points=141,aggregate_maximum_absolute_difference=native['maximum_absolute_data_difference']),
            dict(check='standalone_color_and_grayscale',status='PASS',reviewer='Independent b_m1_review agent',evidence=rel(R/'qa/figure_visual_receipt.json')),
            dict(check='internal_report_180mm_embedding',status='PASS',pdf=rel(R/f'analysis_refined_{FINAL_VERSION}.pdf'),
                pdf_sha256=digest(R/f'analysis_refined_{FINAL_VERSION}.pdf'),actual_pdf_page=page,
                method='AI primary and independent reviewer visual inspection; not final English-paper acceptance')]
        rec['unresolved_issues']=['Final English competition-paper embedding and complete requested competition figure set remain unfinished.']
        write(file,rec)
    print('Actual export, source and bounded review fields filled for three figures.')


def freeze():
    now=datetime.now(TZ);session=read(R/'session.json')
    earliest=datetime.fromisoformat(session['current_planned_finish_not_before'])
    if now<earliest:raise RuntimeError('The requested two-hour active window has not ended; do not freeze early.')
    qa=read(R/'qa/M1_final.json')
    if qa.get('status')!='PASS' and qa.get('M1')!='PASS':raise RuntimeError('Final independent review not passed')
    for source in [ROOT/'题目分析报告.md',ROOT/'术语表格.md',R/'模型解释补充.md']:
        if digest(source) not in json.dumps(qa):raise RuntimeError('Final review does not bind '+rel(source))
    dependencies=preflight()
    renders=read(R/f'render_{FINAL_VERSION}.json');copies=[]
    for entry,target in zip(renders,['B_detailed_analysis_20261126.pdf','B_notation_20261126.pdf','B_mechanism_notes_20261126.pdf']):
        assert entry['returncode']==0 and not entry['stderr']
        assert digest(ROOT/entry['source'])==entry['source_sha256']
        source=ROOT/entry['output'];destination=RESULT/target
        if digest(source) not in json.dumps(qa):raise RuntimeError('Final review does not bind rendered PDF')
        shutil.copy2(source,destination);assert digest(source)==digest(destination)
        doc=pymupdf.open(destination)
        copies.append(dict(path=rel(destination),sha256=digest(destination),pages=len(doc)))
    runtime=read(R/'runtime_optical93_v1/run.json');times=pd.read_csv(R/'runtime_optical93_v1/per_frame_times.csv')
    assert len(times)==1479 and np.all(times.total_seconds>=0)
    assert np.allclose(times.feature_seconds+times.prediction_seconds,times.total_seconds,atol=1e-14,rtol=0)
    for saved,value in [('median_seconds',times.total_seconds.median()),('p95_seconds',times.total_seconds.quantile(.95)),('maximum_seconds',times.total_seconds.max())]:
        assert abs(runtime[saved]-value)<1e-12
    session['actual_finished_at']=now.isoformat();session['status']='complete'
    session['active_window_elapsed_seconds']=(now-datetime.fromisoformat(session['current_active_window_start'])).total_seconds()
    session['final_integrated_M1']='PASS';session['final_report_sha256']=digest(ROOT/'题目分析报告.md')
    if 'runtime_optical93_v1' not in session['completed_experiments']:session['completed_experiments'].append('runtime_optical93_v1')
    session['final_glossary_sha256']=digest(ROOT/'术语表格.md')
    session.setdefault('initial_M1_report_sha256',session.get('M1_report_sha256'))
    session['M1_report_sha256']=session['final_report_sha256']
    for step in session['plan']:step['status']='complete'
    session['completion_scope']='Two-hour analysis refinement, fixed developmental experiments, bounded QC and local deliverables; not full P2 or submission manuscript'
    write(R/'session.json',session)
    usage=dict(tool='Codex',version='GPT-6-based assistant; exact serving variant not exposed',developer='OpenAI',used_on='2026-11-26',
        purpose='B-problem refinement combining user-provided Claude analysis, fixed real-data experiments, code and math QC, MATLAB figures and local analysis reports',
        prompt='结合Claude的分析继续深化每个题目的细节持续两个小时',
        response='Analysis, glossary and mechanism notes; three MATLAB comparison figures; ten blind-heat candidates; all adverse and unidentified results retained.',
        adopted='Local developmental files exist; final team adoption is unconfirmed',
        human_modifications='User supplied model comparison material and confirmed blind heat purpose; no team final verification claimed',
        verification='Independent final M1 and bounded P1 checks recorded; no full P2, final English paper or submission acceptance claimed',
        body_locations='No final competition paper generated; user separately prepares disclosure',
        active_window_start=session['current_active_window_start'],completed_at=now.isoformat(),installations=[])
    write(ROOT/'competition/ai_usage/B_20261126_refinement.json',usage)
    notes='''# B题深化分析：成果入口

这是2026-11-26两小时深化研究的本地分析成果，不是正式英文参赛论文。

- B_detailed_analysis_20261126.pdf：逐问方法、真实开发结果、限制与实施细节，12页。
- B_notation_20261126.pdf：符号与术语，3页。
- B_mechanism_notes_20261126.pdf：恒等式、条件Jacobian、滤波相位与误差解释，2页。
- blind_6B03205_all_candidates.csv：附件1十个固定候选的14790条预测记录；无真值、无准确率。
- blind_candidates_metadata.json：列、单位、主键、输入来源与候选定义。

根目录的题目分析报告.md和术语表格.md为可编辑正文；所有模型源码位于competition/src/b，图件位于competition/figures/b_refinement_20261126，全部比赛图由MATLAB绘制。图源与CSV均已保留。

详细运行、独立审查、来源哈希与真实未完成事项见competition/logs/repro/b_refinement_20261126_1011。正式十炉三维图、完整Q2图组、英文论文和提交检查尚未完成；不得把本目录视为已提交或已通过正式P2的支撑包。
'''
    (RESULT/'README.md').write_text(notes,encoding='utf8',newline='\n')
    source_files=sorted(set([*list((ROOT/'competition/src/b').glob('refinement*.py')),
        ROOT/'competition/src/b/plot_refinement_evidence.m',ROOT/'competition/src/b/audit_refinement_figures.m',
        ROOT/'competition/src/b/feasibility.py',ROOT/'competition/src/b/transport_clock_study.py']))
    for p in source_files:
        if p.suffix=='.py':ast.parse(p.read_text(encoding='utf8'),filename=str(p))
    evidence=[p for p in R.rglob('*') if p.is_file() and p.suffix in ['.json','.csv','.npz'] and 'snapshots' not in p.parts and p.name!='refinement_manifest.json']
    input_files=[ROOT/item['path'] for item in read(ROOT/'competition/data/derived/B_2026/index.json')]
    files=sorted(set(source_files+evidence+dependencies+input_files+[ROOT/'题目分析报告.md',ROOT/'术语表格.md',R/'模型解释补充.md',ROOT/'competition/ai_usage/B_20261126_refinement.json']+
        [RESULT/x['path'].split('/')[-1] for x in copies]+list(RESULT.glob('*.csv'))+list(RESULT.glob('*.json'))+[RESULT/'README.md']+
        list(FIG.glob('*.*'))+list((FIG/'_qa').glob('*.png'))+
        [ROOT/f'competition/logs/repro/B_REF_Q{i}.json' for i in [1,2,3]]))
    manifest=dict(status='frozen',frozen_at=now.isoformat(),scope=session['completion_scope'],deliverables=copies,
        source_entry_points=[rel(p) for p in source_files],
        python_dependencies={name:importlib.metadata.version(name) for name in ['numpy','scipy','scikit-learn','pandas','threadpoolctl']},
        input_manifest=rel(ROOT/'competition/data/derived/B_2026/index.json'),
        input_manifest_sha256=digest(ROOT/'competition/data/derived/B_2026/index.json'),installations=[],
        files=[dict(path=rel(p),sha256=digest(p),bytes=p.stat().st_size) for p in files])
    write(R/'refinement_manifest.json',manifest)
    print(json.dumps(dict(status='complete',finished_at=now.isoformat(),active_window_seconds=session['active_window_elapsed_seconds'],
        files_hashed=len(files),deliverables=copies),ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['figures','preflight','freeze']);args=parser.parse_args()
    if args.mode=='figures':close_figures()
    elif args.mode=='preflight':preflight()
    else:freeze()
