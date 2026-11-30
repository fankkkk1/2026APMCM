"""Score saved predictions and export precise fourth-draft evidence; no drawing.

Use --replay <completed replay directory> --output <new directory>.
Tail omission changes scoring only. Progress cutpoints are descriptive.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[2]


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    a=argparse.ArgumentParser()
    a.add_argument('--replay',type=Path,required=True)
    a.add_argument('--output',type=Path,required=True)
    args=a.parse_args();out=args.output.resolve();out.relative_to(HERE.resolve())
    out.mkdir(parents=True,exist_ok=False)
    replay=args.replay.resolve()
    with np.load(replay/'H00_start00.npz') as f:q={k:f[k] for k in f.files}
    with np.load(ROOT/'competition/research/b_deep5h_20261126/results/feature_cache_9e4c9f16556d.npz') as f:
        np.testing.assert_array_equal(q['heat'],f['g'])
        np.testing.assert_array_equal(q['t'],f['t'])
        C=f['C'].copy()
    tail=(q['heat']=='6C02057')&(q['t']>=376.) | (q['heat']=='6C02059')&(q['t']>=717.5)
    assert tail.sum()==143
    scores=[];strata=[]
    bands=[('C<500',C<500),('500<=C<1500',(C>=500)&(C<1500)),
           ('1500<=C<2500',(C>=1500)&(C<2500)),('C>=2500',C>=2500)]
    for support,keep in [('complete',np.ones(len(C),bool)),('tails_omitted_scoring_only',~tail)]:
        for model in ['process_mix','optical_mix']:
            for h in np.unique(q['heat']):
                mask=(q['heat']==h)&keep;t=q['t'][mask];y=q['truth'][mask];p=q[model][mask]
                error=p-y;acc=cumulative_trapezoid(error,t,axis=0,initial=0)
                wrmse=np.sqrt(np.mean((acc[60:]-acc[:-60])**2,axis=0))
                for g,name in enumerate(['CO2','CO']):
                    scores.append(dict(support=support,heat=h,model=model,gas=name,
                        frames=len(t),rmse=float(np.sqrt(np.mean(error[:,g]**2))),
                        volume_error=float(abs(np.trapezoid(error[:,g],t))/np.trapezoid(y[:,g],t)),
                        window30_rmse_m3=float(wrmse[g])))
                    for band,take in bands:
                        hidden=mask&take
                        strata.append(dict(support=support,heat=h,model=model,gas=name,stratum=band,
                            frames=int(hidden.sum()),rmse=float(np.sqrt(np.mean((q[model][hidden,g]-q['truth'][hidden,g])**2)))))
    scores=pd.DataFrame(scores);scores.to_csv(out/'scoring_per_heat.csv',index=False)
    scores.groupby(['support','model','gas'])[['rmse','volume_error','window30_rmse_m3']].mean().reset_index().to_csv(out/'scoring_macro.csv',index=False)
    strata=pd.DataFrame(strata);strata.to_csv(out/'strata_per_heat.csv',index=False)
    strata.groupby(['support','model','gas','stratum']).agg(rmse=('rmse','mean'),frames=('frames','sum'),heats=('heat','nunique')).reset_index().to_csv(out/'strata_macro.csv',index=False)
    # Raw first-10-second rate and threshold events, independently of fitted gas.
    index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    events=[]
    for item in index:
        with np.load(ROOT/item['path']) as z:t,c,y=z['time_s'],z['oxygen_m3'],z['co2_m3_s']
        k=t<=10.;tt=t[k]-t[k].mean();cc=c[k]-c[k].mean();rate=float(tt@cc/(tt@tt))
        for threshold in [.5,1.,2.,3.,5.]:
            pos=np.flatnonzero(y>=threshold)[0]
            events.append(dict(heat=item['heat'],threshold=threshold,q10=rate,onset_s=float(t[pos])))
    events=pd.DataFrame(events);events.to_csv(out/'onset_events.csv',index=False)
    onset=[]
    for threshold in [.5,1.,2.,3.,5.]:
        for support in ['all10','ordinary9']:
            z=events[events.threshold==threshold]
            if support=='ordinary9':z=z[z.heat!='6C02057']
            for held in z.itertuples():
                train=z[z.heat!=held.heat];inv=1/train.q10.to_numpy();times=train.onset_s.to_numpy()
                coefficient=max(0.,float(inv@times/(inv@inv)))
                for model,pred in [('inverse_flow',coefficient/held.q10),('mean_constant',times.mean()),('median_constant',np.median(times))]:
                    onset.append(dict(threshold=threshold,support=support,heat=held.heat,model=model,
                        prediction=float(pred),truth=held.onset_s,absolute_error=float(abs(pred-held.onset_s))))
    onset=pd.DataFrame(onset);onset.to_csv(out/'onset_predictions.csv',index=False)
    onset.groupby(['threshold','support','model']).absolute_error.mean().reset_index().to_csv(out/'onset_macro.csv',index=False)
    settings=pd.read_csv(ROOT/'competition/logs/repro/b_full10_20261126/oxygen_replay_v1/diagnostics.csv')
    selected=json.loads((ROOT/'competition/logs/repro/b_preparation_20261126/oxygen_smoothing_cv_v1/selected_parameters.json').read_text(encoding='utf8'))
    for r in settings.itertuples():
        chosen=next(z for z in selected if z['heat']==r.heat)
        assert r.spacing_s==chosen['spacing_s'] and r.penalty==chosen['penalty']
    settings[['heat','spacing_s','penalty','cumulative_fit_rmse_m3']].to_csv(out/'oxygen_settings.csv',index=False)
    macro=pd.read_csv(replay/'macro_metrics.csv')
    macro.query('start==60 and model in ["optical_mix","process_mix"]').sort_values(['gas','model','H']).to_csv(out/'horizon_metrics.csv',index=False)
    report=dict(status='AUTHOR_PASS',code_sha256=sha(__file__),replay_manifest_sha256=sha(replay/'run.json'),
        tail_omission_rows=143,full_rows=len(C),scoring_only_rows=int((~tail).sum()),
        outputs=[dict(name=p.name,sha256=sha(p)) for p in sorted(out.iterdir()) if p.is_file()])
    (out/'run.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))


if __name__=='__main__':main()
