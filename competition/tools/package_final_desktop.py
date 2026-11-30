"""Prepare a source-bound support archive for the user's desktop request.

No modeling, software installation, paper edit or upload is performed.
The existing submission.make_support writes and extracts/verifies the ZIP.
"""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import ast
import csv
import hashlib
import importlib.util
import json
import shutil
import re
import pymupdf

ROOT=Path(__file__).resolve().parents[2]
FINAL=ROOT/'competition/paper/full10_final_draft_20261129'
WORK=ROOT/'competition/submission/desktop_package_20261129'
STAGE=WORK/'contents'
PAPER_SHA='312074043fbf90fe31bff2824cea986de676eaf47112f967331c6151333ea5c0'
STEM='Bapmcm26308942'

spec=importlib.util.spec_from_file_location('existing_submission',ROOT/'competition/tools/submission.py')
submission=importlib.util.module_from_spec(spec);spec.loader.exec_module(submission)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')

def main():
    assert sha(FINAL/f'{STEM}.pdf')==PAPER_SHA
    if (WORK/f'{STEM}fj.zip').exists():raise FileExistsError('An existing support archive must not be overwritten.')
    WORK.mkdir(parents=True,exist_ok=True);STAGE.mkdir(exist_ok=True)
    categories={};origins={};transforms=[]
    def add(source,path,category):
        source=source.resolve();assert source.is_relative_to(ROOT)
        destination=STAGE/path
        if destination.exists():
            assert sha(source)==sha(destination)
        else:
            destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,destination)
        assert sha(source)==sha(destination)
        categories[path]=category;origins[path]=source.relative_to(ROOT).as_posix()
    closure=json.loads((FINAL/'evidence/scientific_source_closure.json').read_text(encoding='utf8'))
    assert len(closure['entries'])==74
    for e in closure['entries']:
        source=FINAL/e['public'];assert sha(source)==e['sha256']
        add(source,e['source'],'paper_source_or_configuration')
    # Keep the exact 22 paper figures, not the wider set of candidates.
    structure=json.loads((FINAL/'Bapmcm26308942_structure.json').read_text(encoding='utf8'))
    assert len(structure['figures'])==22
    for f in structure['figures']:
        png=ROOT/f['path']
        for suffix in ['.png','.pdf','.fig']:
            source=png.with_suffix(suffix)
            add(source,source.relative_to(ROOT).as_posix(),'final_matlab_figure')
    # Explicitly bounded result locations. Raw workbooks, all NPZ/MAT caches,
    # entire runs, old manuscripts, source-search downloads and QA are excluded.
    result_dirs=[FINAL/'results',FINAL/'results/diagnostics_v4',
        FINAL/'runs/full_replay_final',FINAL/'runs/spectral_validation_full',
        FINAL/'runs/counter_validation_full',FINAL/'runs/gas_validation_full',
        FINAL/'runs/curvature_validation_full',FINAL/'runs/boundary_validation_full']
    for directory in result_dirs:
        for source in sorted(directory.glob('*.csv')):
            if source.name in ['predictions.csv','offline_signals.csv']:continue
            add(source,source.relative_to(ROOT).as_posix(),'computed_result_table')
    for name in ['choices.json','inference_checks.json','fusion_final.joblib']:
        source=FINAL/'results'/name
        add(source,source.relative_to(ROOT).as_posix(),'fitted_model_or_selection')
    for directory in [FINAL/'runs/full_replay_final']:
        for source in sorted(directory.glob('*_choices.json')):
            add(source,source.relative_to(ROOT).as_posix(),'selected_parameters')
    for rel in [
        'competition/logs/repro/b_full10_20261126/oxygen_replay_v1/diagnostics.csv',
        'competition/paper/full10_final_draft_20261129/sources/accepted_references.json',
        'competition/paper/full10_final_draft_20261129/evidence/paper_numbers.json',
    ]:
        add(ROOT/rel,rel,'parameters_or_paper_result_index')
    # Include computed curves/predictions without copying complete raw target
    # observation columns into the support data tables.
    prepared=[
        (FINAL/'results/predictions.csv','prediction_estimates.csv',['truth']),
        (ROOT/'competition/logs/repro/b_full10_20261126/gas_offline_v1/offline_signals.csv',
         'reconstructed_signals.csv',['co2_raw','co_raw']),
        (ROOT/'competition/logs/repro/b_full10_20261126/oxygen_replay_v1/selected_oxygen_signals.csv',
         'reconstructed_oxygen.csv',['oxygen_observed_m3']),
    ]
    for source,name,drop in prepared:
        path='competition/support_results/'+name;dest=STAGE/path;dest.parent.mkdir(parents=True,exist_ok=True)
        with source.open(encoding='utf-8-sig',newline='') as original,dest.open('w',encoding='utf8',newline='') as filtered:
            reader=csv.DictReader(original);assert set(drop)<=set(reader.fieldnames)
            kept=[key for key in reader.fieldnames if key not in drop]
            writer=csv.DictWriter(filtered,fieldnames=kept,lineterminator='\n');writer.writeheader();rows=0
            for row in reader:
                writer.writerow({key:row[key] for key in kept});rows+=1
        with source.open(encoding='utf-8-sig',newline='') as original,dest.open(encoding='utf8',newline='') as filtered:
            original_rows=csv.DictReader(original);filtered_rows=csv.DictReader(filtered)
            for before,after in zip(original_rows,filtered_rows):
                assert all(before[key]==after[key] for key in kept)
        categories[path]='derived_data_without_raw_observation_columns'
        transforms.append(dict(path=path,source=source.relative_to(ROOT).as_posix(),source_sha256=sha(source),
                               operation='Remove listed raw-observation columns; preserve every retained cell string and row ordering exactly',
                               dropped_columns=drop,rows=rows,retained_cell_strings_exact=True))
    # Minimal public root marker needed by one historical input parser. Never
    # include the project's private submission/identity configuration.
    save(STAGE/'competition/config.json',dict(team_id='apmcm26308942',problem_code='B'))
    categories['competition/config.json']='public_project_root_marker'
    save(STAGE/'SOURCE_INDEX.json',dict(source_count=74,total_lines=9400,
        files=[dict(path=e['source'],sha256=e['sha256'],lines=e['lines'],kind=e['kind']) for e in closure['entries']],
        local_import_edges=closure['local_import_edges'],external_modules=closure['external_modules']))
    categories['SOURCE_INDEX.json']='source_index'
    save(STAGE/'PACKAGE_CONTENTS.json',dict(problem='B',team='apmcm26308942',paper_file=f'{STEM}.pdf',paper_sha256=PAPER_SHA,
        scope='Exact Appendix B scientific sources/configurations, final MATLAB figures, fitted model and computed result tables.',
        original_problem_data_included=False,transformations=transforms,
        excluded=['Original attachments/workbooks and their raw numerical NPZ copies','Feature and intermediate caches',
                  'Private identity/configuration, signatures and declaration materials','Chinese translation and manuscript drafts',
                  'QA/review records, temporary files and environments'],file_categories=categories))
    categories['PACKAGE_CONTENTS.json']='package_index'
    readme='''# Supporting material for Bapmcm26308942

Companion to the complete English paper Bapmcm26308942.pdf. The paper is supplied
separately, including its software/source appendix. This archive contains the
74 scientific source/configuration files listed in Appendix B (9,400 lines),
the 22 final MATLAB figures as PNG/PDF/native FIG, fitted model parameters,
computed result tables, and derived curves/predictions. SOURCE_INDEX.json binds
the exact source bytes to the paper. MANIFEST.sha256.json binds all package files.

## Directory layout

Original project-relative paths are retained. Folder names containing earlier
draft dates identify the actual computational source locations cited by the
final paper; no earlier manuscript is included. Final results and parameter
tables are under competition/paper/full10_final_draft_20261129/. The additional
tables under competition/support_results/ omit complete raw observation columns;
PACKAGE_CONTENTS.json records their source hashes and the exact column removal.
The native MATLAB FIG files contain the saved plotted objects/data for the final
figures. SVG duplicates and unrelated candidate figures are not included.

## Inputs and prerequisites

Original contest attachments are deliberately excluded, as are raw numerical
copies and feature/intermediate caches. The supplied index.json contains only
input locations/hashes. Full numerical reruns require the user's original ten
attachments, including the replacement Attachment 1 with gas measurements, and
the original preprocessing steps. competition/src/b/audit_inputs.py reads the
ten original XLSB files; competition/src/b/full_data_update.py parses the
replacement first heat. The latter writes its captured parsing output under
full10_first_draft_20261127/input_replay/derived. Restore the corresponding
heat_6B03205.npz at the updated index location before loading all ten heats.
The other nine inputs use the B_2026 paths in the supplied updated index.
Each restored input must satisfy the recorded index hash; do not bypass checks.

The excluded Q3 feature cache is constructed by cache_data() in
competition/research/b_deep5h_20261126/src/common.py, after the indexed heat
inputs are restored and its results directory exists. The final replay entry
additionally checks the frozen feature-cache and implementation hashes. Restore
these prerequisites before invoking replay_leads_v4.py; this archive does not
claim to run a complete data-dependent study without the original inputs.
Historical plot/validation entries may require earlier fitted intermediates
listed in their code. The supplied final FIG files can be opened/re-exported
directly in MATLAB without rebuilding those historical intermediates.

Use an isolated extracted project copy for numerical execution. Several original
entry points write fixed project-relative outputs; changing the shell directory
does not relocate paths based on __file__. Do not run them against reviewed or
original workbooks. A new --output is supported only where explicitly declared.
The small public competition/config.json is a root marker; private submission
configuration and identity information are not part of the archive.

## Recorded software

Python 3.12.16; numpy 2.5.5; scipy 1.18.1; pandas 2.3.3; scikit-learn 1.9.1;
joblib 1.6.0; pywin32 312; MATLAB R2026b; Microsoft Excel/Word 16.0.
requirements-modeling.in and requirements-modeling.lock.txt document the recorded
environment. No environment, installer or software binary is supplied.
Python computes numerical results; all scientific figure drawing/export uses
MATLAB. The final fitted model uses all ten developmental heats and is not an
additional independent validation result.
'''
    (STAGE/'README.md').write_text(readme,encoding='utf8');categories['README.md']='documentation'
    entries=[];python_count=0
    for path in sorted(STAGE.rglob('*')):
        if not path.is_file():continue
        rel=path.relative_to(STAGE).as_posix()
        assert path.suffix.lower() not in {'.xls','.xlsx','.xlsb','.xlsm','.npz','.npy','.mat','.pyc','.exe','.dll','.zip','.rar','.7z'}
        assert not any(x in path.parts for x in ['private','__pycache__','.venv','snapshots'])
        if path.suffix.lower() in submission.TEXT_SUFFIXES:
            text=path.read_text(encoding='utf-8-sig')
            scan_text=text
            if path.suffix.lower()=='.json':
                # Decode JSON escapes before path checks. A relative path's
                # escaped backslashes are not a UNC network path.
                strings=[]
                def collect(value):
                    if isinstance(value,str):strings.append(value)
                    elif isinstance(value,dict):
                        for key,item in value.items():collect(key);collect(item)
                    elif isinstance(value,list):
                        for item in value:collect(item)
                collect(json.loads(text));scan_text='\n'.join(strings)
            findings=submission.text_findings(scan_text,[])+submission.text_findings(rel,[])
            assert not findings,(rel,findings)
            if path.suffix=='.py':ast.parse(text,filename=rel);python_count+=1
        entries.append(dict(path=rel,sha256=sha(path),bytes=path.stat().st_size,category=categories[rel]))
    target=WORK/f'{STEM}fj.zip'
    result=submission.make_support(STAGE,entries,target)
    assert target.stat().st_size<200_000_000
    with pymupdf.open(FINAL/f'{STEM}.pdf') as d:
        assert len(d)==286 and 'apmcm26308942' in d[0].get_text() and 'Problem Chosen' in d[0].get_text()
    report=dict(status='LOCAL_PACKAGE_BUILT',created_utc=datetime.now(timezone.utc).isoformat(),
        paper=dict(path=str(FINAL/f'{STEM}.pdf'),sha256=PAPER_SHA,bytes=(FINAL/f'{STEM}.pdf').stat().st_size,max_bytes=50_000_000),
        support=dict(path=str(target),bytes=target.stat().st_size,max_bytes=200_000_000,**result),
        source_files_exact=74,source_lines_exact=9400,final_scientific_figures=22,
        python_sources_syntax_checked=python_count,categories=dict(Counter(e['category'] for e in entries)),
        original_workbooks_and_raw_numeric_copies_excluded=True,private_configuration_excluded=True,
        uses_existing_archive_tool='competition/tools/submission.py:make_support',uploaded=False)
    save(WORK/'package_report.json',report);save(WORK/'whitelist.json',entries)
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
