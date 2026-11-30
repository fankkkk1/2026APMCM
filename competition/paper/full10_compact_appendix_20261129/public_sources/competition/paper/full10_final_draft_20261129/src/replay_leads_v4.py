"""Isolated structure-matched Q3 replay; no inherited main writer is called.

Run from project root with .venv/Scripts/python.exe -B -u this_file
  --mode minimal|full --output NEW_DIRECTORY
The output directory must not exist. Stored features were computed from raw
history from t=0; receiver cropping never resets a feature's history.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
CACHE = ROOT/'competition/research/b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz'
IMPLEMENTATION = ROOT/'competition/paper/full10_second_draft_20261127/src/fusion_v2.py'
spec = importlib.util.spec_from_file_location('v4_frozen_fusion', IMPLEMENTATION)
fusion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fusion)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf8')


def read_cache():
    assert sha(CACHE) == 'a310c4559921de4e1c1f62f6f5b1bdea5dee28d82bd47a041cb00a6e54af8754'
    assert sha(IMPLEMENTATION) == '3721b34d0432d475d9841896d2ce39d847620439ef6d4a83f2ad6d6da3bd42a7'
    with np.load(CACHE) as f:
        d = {k: f[k] for k in f.files}
    assert len(d['t']) == 13589 and len(np.unique(d['g'])) == 10
    return d


def prepare(d, lead, start):
    result = {}
    for h in sorted(np.unique(d['g'])):
        ix = np.flatnonzero(d['g'] == h)
        target = ix[d['t'][ix] >= max(lead, start)]
        origin = target-int(2*lead)
        np.testing.assert_array_equal(d['g'][target], d['g'][origin])
        np.testing.assert_allclose(d['t'][target]-d['t'][origin], lead, atol=0, rtol=0)
        optical = d['x93'][origin]
        result[h] = dict(t=d['t'][target], origin=d['t'][origin], y=d['y'][target],
            C=np.maximum.accumulate(d['C'][ix])[origin-ix[0]],
            b=optical[:,89].astype(float), drop=optical[:,91].astype(float),
            tree=np.column_stack([d['C'][origin]/1000., optical[:,88:92]]).astype(np.float32),
            oxy=(d['C'][origin,None]/1000.).astype(np.float32))
    return result


def one_fold(data, held, banks, cache):
    sources = tuple(h for h in sorted(data) if h != held)
    selected, profile = fusion.select_reference(data, sources, banks, cache)
    p = {}
    for family, label in [('tree','five_tree'), ('oxy','oxygen_tree')]:
        key = (sources, family)
        if key not in cache:
            cache[key] = fusion.fit_trees(data, sources, family)
        p[label] = fusion.tree_predict(cache[key], data[held][family])
    for mode, label in [('C','process_reference'), ('CL','optical_reference')]:
        p[label] = fusion.reference([banks[s] for s in sources], data[held], selected[mode])
    p['process_mix'] = .5*(p['oxygen_tree']+p['process_reference'])
    p['optical_mix'] = .5*(p['five_tree']+p['optical_reference'])
    return p, dict(held=str(held), sources=list(sources),
        selected={k:list(v) for k,v in selected.items()},
        profiles={str(k):v for k,v in profile.items()})


def banks_for(data):
    return {h:{w:fusion.source_curve(data[h],w) for w in (40.,120.)} for h in data}


def frames_for(data, predictions):
    frames = []
    for h,pred in predictions.items():
        for model,p in pred.items():
            assert p.shape == data[h]['y'].shape and np.isfinite(p).all() and (p>=0).all()
            for g,name in enumerate(['CO2','CO']):
                frames.append(pd.DataFrame(dict(protocol='full', heat=h, model=model, gas=name,
                    time_s=data[h]['t'], truth=data[h]['y'][:,g], prediction=p[:,g])))
    return pd.concat(frames, ignore_index=True)


def study(d, lead, start, out, minimal=False):
    data = prepare(d,lead,start)
    banks, cache = banks_for(data), {}
    predictions, choices = {}, []
    tests = [sorted(data)[0]] if minimal else sorted(data)
    for held in tests:
        p, choice = one_fold(data,held,banks,cache)
        predictions[held] = p
        choices.append(choice)
    artifact = dict(t=np.concatenate([data[h]['t'] for h in tests]),
        origin=np.concatenate([data[h]['origin'] for h in tests]),
        heat=np.concatenate([np.repeat(h,len(data[h]['t'])) for h in tests]),
        truth=np.concatenate([data[h]['y'] for h in tests]))
    for model in predictions[tests[0]]:
        artifact[model] = np.concatenate([predictions[h][model] for h in tests])
    stem = f'H{lead:02d}_start{start:02d}'
    np.savez_compressed(out/(stem+'.npz'), **artifact)
    save(out/(stem+'_choices.json'), choices)
    f = frames_for(data,predictions)
    metrics,windows = fusion.score(f)
    for table in [metrics,windows]:
        table['H'],table['start'] = lead,start
    metrics.to_csv(out/(stem+'_metrics.csv'),index=False)
    windows.to_csv(out/(stem+'_windows.csv'),index=False)
    if minimal:
        held = tests[0]
        changed = {h:dict(v) for h,v in data.items()}
        changed[held]['y'] = data[held]['y']+1000.
        alt,_ = one_fold(changed,held,banks_for(changed),{})
        delta = max(float(np.max(abs(alt[m]-predictions[held][m]))) for m in alt)
        assert delta == 0
        # Verify the cached feature prefix against the raw causal feature code.
        raw = next(h for h in fusion.load_heats() if h['heat']==held)
        n=101
        prefix={k:(v if k=='wavelength_nm' else v[:n]) for k,v in raw.items()
                if k in ['time_s','wavelength_nm','intensity','oxygen_m3']}
        ix=np.flatnonzero(d['g']==held)[:n]
        np.testing.assert_array_equal(fusion.external93(prefix)[:,88:92], d['x93'][ix,88:92])
        save(out/'minimal_checks.json',dict(status='AUTHOR_PASS',held=held,
            target_label_mutation_max_prediction_difference=delta,
            cached_raw_prefix_equal=True, feature_prefix_frames=n,
            source_selection_held_excluded=all(held not in x['sources'] for x in choices),
            lead=lead,receiver_start=start,score_rows=len(artifact['t'])))
    return metrics,windows


def main():
    a=argparse.ArgumentParser()
    a.add_argument('--mode',choices=['minimal','full'],required=True)
    a.add_argument('--output',type=Path,required=True)
    args=a.parse_args()
    out=args.output.resolve()
    out.relative_to(HERE.resolve())
    out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    d=read_cache()
    combinations=[(0,60)] if args.mode=='minimal' else [(0,0)]+[(h,60) for h in range(0,61,10)]
    metrics,windows=[],[]
    with threadpool_limits(limits=2):
        for lead,start in combinations:
            m,w=study(d,lead,start,out,minimal=args.mode=='minimal')
            metrics.append(m);windows.append(w)
            print('completed',lead,start,'elapsed_s',round(time.perf_counter()-started,2),flush=True)
    metrics=pd.concat(metrics,ignore_index=True);windows=pd.concat(windows,ignore_index=True)
    macro=metrics.groupby(['H','start','model','gas'])[['rmse','r2','volume_error']].mean().reset_index()
    macro.to_csv(out/'macro_metrics.csv',index=False)
    windows.groupby(['H','start','model','gas','window_s']).volume_rmse_m3.mean().reset_index().to_csv(out/'window_macro.csv',index=False)
    if args.mode=='full':
        frozen=pd.read_csv(HERE/'results/predictions.csv').query('protocol=="full" and model in ["fusion","process"]')
        with np.load(out/'H00_start00.npz') as q:
            discrepancies=[]
            for model,label in [('optical_mix','fusion'),('process_mix','process')]:
                for j,gas in enumerate(['CO2','CO']):
                    f=frozen.query('model==@label and gas==@gas').sort_values(['heat','time_s'])
                    np.testing.assert_array_equal(f.heat.to_numpy(),q['heat'])
                    np.testing.assert_allclose(f.time_s,q['t'],rtol=0,atol=0)
                    delta=float(np.max(abs(f.prediction.to_numpy()-q[model][:,j])))
                    assert delta<1e-10,(model,gas,delta)
                    discrepancies.append(dict(model=model,gas=gas,max_abs_difference=delta))
        save(out/'frozen_prediction_comparison.json',dict(status='PASS',comparisons=discrepancies))
    manifest=dict(status='AUTHOR_PASS',mode=args.mode,elapsed_s=time.perf_counter()-started,
        code_sha256=sha(__file__),cache_sha256=sha(CACHE),implementation_sha256=sha(IMPLEMENTATION),
        leads_and_starts=combinations,independent_unit='heat',seed=20261126,
        description='Source-only selection per lead and cropped support; fixed 0.5 mixture; full-prefix features; target labels scoring only.',
        files=[dict(name=p.name,sha256=sha(p)) for p in sorted(out.iterdir()) if p.is_file()])
    save(out/'run.json',manifest)
    print(macro.query('model in ["optical_mix","process_mix"]').to_string(index=False),flush=True)
    print(json.dumps(dict(status='AUTHOR_PASS',output=str(out),elapsed_s=manifest['elapsed_s'])),flush=True)


if __name__=='__main__':
    main()
