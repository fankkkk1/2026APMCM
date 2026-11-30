"""New scoring-only diagnostics and inspection of declared source entrypoints."""
from pathlib import Path
import ast
import hashlib
import json
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
PAPER = ROOT / 'competition/paper/full10_third_draft_20261128'


def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p, x): Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=2), encoding='utf-8')


def scoring_only():
    p = pd.read_csv(PAPER / 'results/predictions.csv')
    p = p[(p.protocol == 'full') & p.model.isin(['fusion', 'process'])].copy()
    cutoffs = {'6C02057': 376., '6C02059': 717.5}
    rows = []
    for keys, g in p.groupby(['heat', 'model', 'gas']):
        heat, model, gas = keys
        g = g.sort_values('time_s')
        for scope in ['complete', 'tails_omitted_scoring_only']:
            z = g if scope == 'complete' else g[g.time_s < cutoffs.get(heat, float('inf'))]
            t, y, pred = [z[c].to_numpy() for c in ['time_s', 'truth', 'prediction']]
            assert np.all(np.diff(t) == .5)
            e = pred-y
            area = .25*(e[:-1]+e[1:])
            cumulative = np.r_[0., np.cumsum(area)]
            delta = cumulative[60:]-cumulative[:-60]
            raw_volume = .25*np.sum(y[:-1]+y[1:])
            rows.append(dict(heat=heat, model=model, gas=gas, scope=scope, scored_frames=len(z),
                omitted_frames=len(g)-len(z), rmse=float(np.sqrt(np.mean(e**2))),
                signed_volume_error_m3=float(area.sum()), volume_error=float(abs(area.sum())/raw_volume),
                window30_rmse_m3=float(np.sqrt(np.mean(delta**2)))))
    frame = pd.DataFrame(rows)
    frame.to_csv(HERE/'checks/frozen_scoring_sensitivity_per_heat.csv', index=False)
    macro = frame.groupby(['scope', 'model', 'gas'])[['rmse', 'volume_error', 'window30_rmse_m3']].mean().reset_index()
    macro.to_csv(HERE/'checks/frozen_scoring_sensitivity_macro.csv', index=False)
    count = frame[(frame.scope=='tails_omitted_scoring_only') & (frame.model=='fusion') & (frame.gas=='CO2')].scored_frames.sum()
    assert count == 13446
    save(HERE/'checks/frozen_scoring_sensitivity_contract.json', dict(status='PASS', total_scored_frames=int(count),
        training_changed=False, predictions_changed=False, model_selected=False,
        input=str((PAPER/'results/predictions.csv').relative_to(ROOT)), input_sha256=digest(PAPER/'results/predictions.csv'),
        meaning='Score already frozen whole-heat-out predictions on the named prefix support. This is not masked-training refitting, fault identification, or an independent test.'))
    print(macro.round(6).to_string(index=False), flush=True)


def sources():
    manifest=json.loads((PAPER/'evidence/scientific_source_closure.json').read_text(encoding='utf-8'))
    writes, imports, static = [], [], []
    declared = {Path(e['source']).stem for e in manifest['entries'] if Path(e['source']).suffix=='.py'}
    project = {p.stem for p in (ROOT/'competition').rglob('*.py')}
    for e in manifest['entries']:
        p=PAPER/e['public']
        assert digest(p)==e['sha256']
        if p.suffix!='.py':continue
        text=p.read_text(encoding='utf-8-sig');tree=ast.parse(text);lines=text.splitlines()
        has_guard='exist_ok=False' in text or 'FileExistsError' in text
        static.append(dict(source=e['source'], source_sha256=e['sha256'], contains_some_output_guard=has_guard,
                           note='A guard somewhere in the file does not prove that every output is protected.'))
        for n in ast.walk(tree):
            if isinstance(n,(ast.Import,ast.ImportFrom)):
                names=[x.name.split('.')[0] for x in n.names] if isinstance(n,ast.Import) else [str(n.module).split('.')[0]]
                for name in names:
                    if name in project and name not in declared:
                        imports.append(dict(source=e['source'], line=n.lineno, module=name,
                                            status='inspect resolution before declaring a missing local dependency'))
            if isinstance(n,ast.Call):
                f=n.func;name=f.attr if isinstance(f,ast.Attribute) else f.id if isinstance(f,ast.Name) else ''
                if name in ['write_text','write_bytes','to_csv','dump','savez_compressed','savemat']:
                    writes.append(dict(source=e['source'], line=n.lineno, operation=name,
                                       statement=ast.get_source_segment(text,n)[:350], some_guard_in_file=has_guard))
    save(HERE/'checks/source_entrypoint_inventory.json',dict(sources=static, write_calls=writes,
        local_imports_not_declared=imports, interpretation='Static inspection inventory; neither a runtime proof nor a list of confirmed faults.'))
    print(json.dumps(dict(declared_python_files=len(static), write_calls=len(writes), unresolved_local_imports=len(imports))))


def old_study_binding():
    path=ROOT/'competition/research/b_paper_review_20261127/runs/forecast_checks/manifest.json'
    m=json.loads(path.read_text(encoding='utf-8'))
    task=next(x for x in m['tasks'] if x['analysis']=='q3_process_templates')
    log=path.parent/task['log']
    assert digest(log)==task['sha256'] and task['returncode']==0
    source=ROOT/'competition/research/b_paper_review_20261127/src/q3_process_templates.py'
    assert digest(source)==m['scripts'][str(source.relative_to(ROOT)).replace('\\','/')]
    cache=ROOT/'competition/research/b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz'
    assert digest(cache)==m['inputs'][str(cache.relative_to(ROOT)).replace('\\','/')]
    save(HERE/'checks/existing_component_horizon_study_binding.json',dict(status='PASS_SAVED_RUN_BINDINGS',
        source=str(source.relative_to(ROOT)),source_sha256=digest(source),log=str(log.relative_to(ROOT)),
        log_sha256=digest(log),returncode=task['returncode'],cached_inputs=str(cache.relative_to(ROOT)),cached_inputs_sha256=digest(cache),
        new_model_fitted=False,note='The old run already contains equal-heat tree/reference/mixture, final-architecture lead and tail-scoring diagnostics. Reuse this evidence after checking correspondence; do not relabel the old fixed companion Figure 14 as these results.'))


if __name__=='__main__':
    scoring_only();sources();old_study_binding()
