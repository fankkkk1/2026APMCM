"""Recover as-used branches from frozen half mixtures, with no model fitting.

The historical branch is deterministic from source records and saved choices.
The clipped tree output is recovered as 2*mixture-reference. These recovered
outputs are not an independent tree execution or a new validation experiment.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import importlib.util
import json

import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid
from scipy.special import softmax

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
PAPER = ROOT / 'competition/paper/full10_third_draft_20261128'
OUT = HERE / 'checks'
CACHE = ROOT / 'competition/research/b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz'
MODULE = ROOT / 'competition/paper/full10_second_draft_20261127/src/fusion_v2.py'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scores(t, y, p):
    e = p-y
    area = np.trapezoid(e, t)
    truth_area = np.trapezoid(y, t)
    a = cumulative_trapezoid(e, t, initial=0.)
    return dict(rmse=float(np.sqrt(np.mean(e*e))),
                r2=float(1-np.sum(e*e)/np.sum((y-y.mean())**2)),
                volume_error=float(abs(area)/truth_area),
                signed_volume_error=float(area/truth_area),
                window30_rmse_m3=float(np.sqrt(np.mean((a[60:]-a[:-60])**2))))


def reference_weights(module, banks, sources, target, choice):
    values, logs = [], []
    width, mode = choice
    for name in sources:
        b = banks[name][width]
        v = np.column_stack([np.interp(target['C'], b['grid'], column)
                             for column in b['values'].T])
        outside = np.maximum.reduce([np.zeros_like(target['C']),
                    b['low']-target['C'], target['C']-b['high']])
        distance = (outside/120.)**2
        if mode == 'CL':
            distance += ((target['b']-v[:,2])/.8)**2 + ((target['drop']-v[:,3])/.8)**2
        logs.append(-.5*distance); values.append(v[:,:2])
    weights = softmax(np.stack(logs), axis=0)
    pred = np.sum(np.stack(values)*weights[:,:,None], axis=0)
    check = module.reference([banks[s] for s in sources], target, choice)
    np.testing.assert_allclose(pred, check, rtol=0., atol=1e-13)
    return pred, weights


def main():
    binding = json.loads((OUT/'existing_component_horizon_study_binding.json').read_text(encoding='utf8'))
    assert sha(CACHE) == binding['cached_inputs_sha256']
    with np.load(CACHE) as z:
        cache = {k:z[k].copy() for k in z.files}
    spec = importlib.util.spec_from_file_location('frozen_fusion_for_review', MODULE)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    data = {}
    index = json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    for item in index:
        name = item['heat']; ix = np.flatnonzero(cache['g']==name)
        with np.load(ROOT/item['path']) as z:
            np.testing.assert_array_equal(cache['t'][ix], z['time_s'])
            np.testing.assert_array_equal(cache['C'][ix], z['oxygen_m3'])
            np.testing.assert_array_equal(cache['y'][ix], np.column_stack([z['co2_m3_s'],z['co_m3_s']]))
        data[name] = dict(t=cache['t'][ix], y=cache['y'][ix],
                         C=np.maximum.accumulate(cache['C'][ix]),
                         b=cache['x93'][ix,89].astype(float),
                         drop=cache['x93'][ix,91].astype(float))
    banks = {s:{w:module.source_curve(data[s],w) for w in (40.,120.)} for s in data}
    frozen = pd.read_csv(PAPER/'results/predictions.csv')
    frozen = frozen[frozen.protocol=='full']
    choices = json.loads((PAPER/'results/choices.json').read_text(encoding='utf8'))
    rows, metrics, algebra, mixture_grid, weight_summaries = [], [], [], [], []
    max_identity = 0.
    for choice in choices:
        if choice['protocol']!='full': continue
        assert len(choice['tests'])==1
        held = choice['tests'][0]; sources = choice['sources']; target = data[held]
        assert held not in sources and len(sources)==9
        for label, model in [('CL','fusion'),('C','process')]:
            option = tuple(choice['selected'][label])
            historical, weights = reference_weights(module,banks,sources,target,option)
            coverage = np.stack([(target['C']>=banks[s][option[0]]['low']) &
                                 (target['C']<=banks[s][option[0]]['high']) for s in sources]).sum(axis=0)
            effective = 1/np.sum(weights*weights,axis=0)
            weight_summaries.append(dict(heat=held, family=label, width_m3=option[0], mode=option[1],
                mean_effective_sources=float(effective.mean()), minimum_effective_sources=float(effective.min()),
                mean_largest_weight=float(weights.max(axis=0).mean()),
                fraction_outside_all_source_progress_ranges=float(np.mean(coverage==0)),
                source_count=len(sources), support_frames=len(effective)))
            for j,gas in enumerate(['CO2','CO']):
                saved = frozen[(frozen.heat==held)&(frozen.model==model)&(frozen.gas==gas)].sort_values('time_s')
                np.testing.assert_array_equal(saved.time_s,target['t'])
                np.testing.assert_array_equal(saved.truth,target['y'][:,j])
                mix = saved.prediction.to_numpy()
                ref = historical[:,j]
                tree = 2*mix-ref
                assert tree.min() > -1e-10
                identity = float(np.max(abs(.5*(tree+ref)-mix)))
                max_identity = max(max_identity,identity)
                y,t = target['y'][:,j],target['t']
                a,b = tree-y,ref-y
                left = float(np.mean((mix-y)**2))
                right = float(.25*np.mean(a*a)+.25*np.mean(b*b)+.5*np.mean(a*b))
                assert abs(left-right)<1e-10
                algebra.append(dict(heat=held,family=label,gas=gas,mixed_mse=left,
                    component_mse_identity=right,mean_error_product=float(np.mean(a*b)),
                    tree_mse=float(np.mean(a*a)),reference_mse=float(np.mean(b*b)),
                    disagreement_mse=float(np.mean((tree-ref)**2)),
                    mean_tree_error=float(a.mean()),mean_reference_error=float(b.mean()),
                    error_correlation=float(np.corrcoef(a,b)[0,1]), identity_absolute_error=abs(left-right)))
                for branch,p in [('tree',tree),('reference',ref),('mixture',mix)]:
                    metrics.append(dict(heat=held,family=label,gas=gas,branch=branch,**scores(t,y,p)))
                for w in [0.,.25,.5,.75,1.]:
                    mixture_grid.append(dict(heat=held,family=label,gas=gas,tree_weight=w,
                                             **scores(t,y,w*tree+(1-w)*ref)))
                rows.append(pd.DataFrame(dict(heat=held,family=label,gas=gas,time_s=t,
                            truth=y,tree_recovered=tree,reference=ref,frozen_mixture=mix)))
    assert len(metrics)==120
    branch=pd.DataFrame(metrics)
    macro=branch.groupby(['family','gas','branch'])[['rmse','r2','volume_error','window30_rmse_m3']].mean().reset_index()
    expected={('CL','tree'):[2.08054,6.09513],('CL','reference'):[2.17502,5.99744],
              ('CL','mixture'):[2.00428,5.77666],('C','tree'):[2.18227,6.00911],
              ('C','mixture'):[2.19476,6.05336]}
    for (family,branch_name),values in expected.items():
        for gas,value in zip(['CO2','CO'],values):
            actual=macro.query('family==@family and branch==@branch_name and gas==@gas').rmse.item()
            assert abs(actual-value)<1e-5,(family,branch_name,gas,actual,value)
    paths=[]
    def export(name,frame):
        path=OUT/name;frame.to_csv(path,index=False);paths.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path)))
    export('recovered_branch_predictions.csv',pd.concat(rows,ignore_index=True))
    export('recovered_branch_per_heat.csv',branch)
    export('recovered_branch_macro.csv',macro)
    export('recovered_branch_error_algebra.csv',pd.DataFrame(algebra))
    export('reference_source_weight_summary.csv',pd.DataFrame(weight_summaries))
    weights=pd.DataFrame(mixture_grid)
    export('fixed_prediction_weight_grid_per_heat.csv',weights)
    export('fixed_prediction_weight_grid_macro.csv',weights.groupby(['family','gas','tree_weight'])[['rmse','r2','volume_error','window30_rmse_m3']].mean().reset_index())
    report=dict(status='PASS_FIXED_OUTPUT_RECOVERY',created_utc=datetime.now(timezone.utc).isoformat(),
        module=str(MODULE.relative_to(ROOT)),module_sha256=sha(MODULE),cache_sha256=sha(CACHE),
        frozen_predictions_sha256=sha(PAPER/'results/predictions.csv'),
        frozen_choices_sha256=sha(PAPER/'results/choices.json'),new_model_fits=0,
        recovered_branch_metric_groups=len(metrics),maximum_half_mixture_identity_error=max_identity,
        outputs=paths,
        interpretation='Algebraic recovery from frozen whole-heat-out outputs and deterministic source-only reference. The five-point weight grid is descriptive sensitivity of fixed predictions, not nested weight selection, a new independent test, or authorization to change the fixed half mixture.')
    (OUT/'branch_recovery_contract.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(macro.round(6).to_string(index=False))
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__': main()
