"""Independent event arithmetic and static safe-execution map for the review."""
from pathlib import Path
from datetime import datetime, timezone
import ast
import hashlib
import json

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[2]
OUT=HERE/'checks'
PAPER=ROOT/'competition/paper/full10_third_draft_20261128'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')


def events():
    index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    records=[]
    for item in index:
        with np.load(ROOT/item['path']) as z:
            t,c,y=z['time_s'],z['oxygen_m3'],z['co2_m3_s']
        known=t<=10.
        tt=t[known]-np.mean(t[known]);cc=c[known]-np.mean(c[known])
        q=float((tt@cc)/(tt@tt))
        for threshold in [.5,1.,2.,3.,5.]:
            first=int(np.flatnonzero(y>=threshold)[0])
            records.append(dict(heat=item['heat'],threshold=threshold,q10=q,onset_s=float(t[first]),
                                counter_at_crossing_m3=float(c[first]),
                                counter_increment_at_crossing_m3=float(c[first]-c[0])))
    frame=pd.DataFrame(records)
    rows=[]
    for threshold in [.5,1.,2.,3.,5.]:
        for support in ['all10','ordinary9']:
            subset=frame[frame.threshold==threshold]
            if support=='ordinary9':subset=subset[subset.heat!='6C02057']
            for _,held in subset.iterrows():
                train=subset[subset.heat!=held.heat]
                inv=1/train.q10.to_numpy();time=train.onset_s.to_numpy()
                coefficient=max(0.,float(inv@time/(inv@inv)))
                predictions=dict(inverse_flow=coefficient/held.q10,
                                 mean_constant=float(np.mean(time)),
                                 median_constant=float(np.median(time)))
                for name,value in predictions.items():
                    rows.append(dict(threshold=threshold,support=support,heat=held.heat,model=name,
                                     truth=held.onset_s,prediction=value,absolute_error=abs(value-held.onset_s)))
    predictions=pd.DataFrame(rows)
    summary=predictions.groupby(['threshold','support','model']).absolute_error.mean().reset_index()
    key=summary[summary.threshold==1.].set_index(['support','model']).absolute_error
    for name,value in {( 'all10','inverse_flow'):3.2136267097,
                       ('all10','mean_constant'):7.0666666667,
                       ('ordinary9','inverse_flow'):3.3838,
                       ('ordinary9','mean_constant'):1.8055555556,
                       ('all10','median_constant'):4.85,
                       ('ordinary9','median_constant'):1.6944444444}.items():
        assert abs(key[name]-value)<.001,(name,key[name])
    chosen=frame[frame.threshold==1.]
    inv=1/chosen.q10.to_numpy();onset=chosen.onset_s.to_numpy()
    scale=float(inv@onset/(inv@inv))
    assert abs(scale-110.8689879786)<1e-8
    frame.to_csv(OUT/'onset_independent_events.csv',index=False)
    predictions.to_csv(OUT/'onset_independent_predictions.csv',index=False)
    summary.to_csv(OUT/'onset_independent_macro.csv',index=False)
    return dict(status='PASS',onset_scale_m3=scale,
                mean_raw_crossing_counter_m3=float(chosen.counter_at_crossing_m3.mean()),
                mean_crossing_counter_increment_m3=float(chosen.counter_increment_at_crossing_m3.mean()),
                early_flow_min=float(chosen.q10.min()),early_flow_max=float(chosen.q10.max()),
                scenario_at_12_m3_s=scale/12.,
                note='Closed-form source-only leave-one-heat-out arithmetic, separately re-estimated after A5 removal. All outcomes remain developmental on the same current records.')


def settings():
    file=ROOT/'competition/logs/repro/b_preparation_20261126/oxygen_smoothing_cv_v1/selected_parameters.json'
    old=json.loads(file.read_text(encoding='utf8'))
    actual=pd.read_csv(ROOT/'competition/logs/repro/b_full10_20261126/oxygen_replay_v1/diagnostics.csv')
    rows=[]
    for _,row in actual.iterrows():
        selected=next(r for r in old if r['heat']==row.heat)
        assert row.spacing_s==selected['spacing_s'] and row.penalty==selected['penalty']
        rows.append(dict(heat=row.heat,spacing_s=float(row.spacing_s),penalty=float(row.penalty),
                         cumulative_fit_rmse_m3=float(row.cumulative_fit_rmse_m3)))
    save('delivered_oxygen_settings.json',dict(status='PASS',rows=rows,source_sha256=sha(file),
        selected_settings_source=str(file.relative_to(ROOT))))


def relations():
    p=PAPER/'figure_inputs/continuous_signals.csv';f=pd.read_csv(p)
    rows=[]
    for heat,z in f.groupby('heat'):
        for variable in ['co2_fit','co_fit','G_co2_m3','G_co_m3']:
            rows.append(dict(heat=heat,variable=variable,pearson=float(np.corrcoef(z.C_m3,z[variable])[0,1])))
    a=pd.DataFrame(rows)
    fractions=[]
    for heat,z in f.groupby('heat'):
        z=z.sort_values('time_s');two=z.G_co2_m3.iloc[-1];one=z.G_co_m3.iloc[-1]
        fractions.append(dict(heat=heat,CO_fraction=float(one/(one+two))))
    save('independent_relation_summary.json',dict(status='PASS',input_sha256=sha(p),
        pearson_ranges=a.groupby('variable').pearson.agg(['min','max']).reset_index().to_dict('records'),
        CO_fraction_range=[min(r['CO_fraction'] for r in fractions),max(r['CO_fraction'] for r in fractions)],
        fractions=fractions,scope='Relationships among the saved fitted receiving-window curves, not a causal or material-balance validation.'))


def execution():
    entries=[
      ('competition/paper/full10_second_draft_20261127/src/fusion_v2.py','FIXED_WRITER',
       'main fixes HERE/results and writes CSV/JSON/joblib names; no run/output argument or overwrite rejection.'),
      ('competition/paper/full10_third_draft_20261128/src/q1_boundary_resolution.py','FIXED_WRITER',
       'main and natural/injections write fixed results and figure_inputs; no output argument.'),
      ('competition/paper/full10_third_draft_20261128/src/prepare_paper_data.py','FIXED_WRITER',
       'default preparation rewrites fixed figure_inputs. The minimal flag changes support, not overwrite protection.'),
      ('competition/paper/full10_third_draft_20261128/src/prepare_figures_v3.py','CHECK_OR_FIXED_WRITER',
       '--check only reads/hashes; default main rewrites fixed display inputs.'),
      ('competition/research/b_integrated_20261126/src/reproduce_integration.py','NAMED_RUN_ENTRY',
       '--name passes new run identifiers to begin-guarded integration and summary routines.'),
      ('competition/src/b/full10/oxygen_replay.py','GUARDED_ALL_ENTRY',
       'all first mkdir(exist_ok=False); requires earlier selected parameters. smoke does not emit the complete curves.'),
      ('competition/src/b/audit_inputs.py','FIXED_DERIVED_DATA_WRITER',
       'read-only Excel inputs, but fixed derived NPZ/index outputs are rewritten. Do not confuse workbook read-only with all-output safety.')
    ]
    result=[]
    for name,kind,explanation in entries:
        p=ROOT/name;code=p.read_text(encoding='utf8');tree=ast.parse(code)
        functions=[dict(name=n.name,line=n.lineno) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        result.append(dict(path=name,sha256=sha(p),execution_kind=kind,explanation=explanation,functions=functions))
    save('safe_execution_map.json',dict(status='STATIC_ENTRYPOINT_AUDIT',entries=result,
         executed_writers=False,
         recommendation='Use a separate staged project root for fixed writers until explicit output-root/guard support is authorized. Merely inventing --output for these files will not work. Preserve the frozen release and its input/source hashes.'))


if __name__=='__main__':
    event=events();settings();relations();execution()
    save('events_and_execution_receipt.json',dict(created_utc=datetime.now(timezone.utc).isoformat(),
        source_sha256=sha(__file__),event=event,paper_modified=False,
        scope='Independent event arithmetic, saved-curve relationships and static execution documentation; no predictive-model refit or figure export.'))
    print(json.dumps(event,ensure_ascii=False))
