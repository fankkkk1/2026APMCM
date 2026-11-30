"""Independently recheck saved OOF targets, scores, and train-only selection.

Run from the project root with the project interpreter. This draws no figures.
It does not repeat model fitting or turn developmental scores into final tests.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
LOG=ROOT/'competition/logs/repro/b_preparation_20261126'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    records=json.loads((ROOT/'competition/data/derived/B_2026/index.json').read_text(encoding='utf-8'))
    truth={}
    for item in records:
        path=ROOT/item['path']
        assert sha(path)==item['sha256']
        with np.load(path) as a:
            truth[item['heat']]=np.column_stack([a['co2_m3_s'],a['co_m3_s']])
    checked=[];volumes=[]
    for run in ['filtering_development_v1','nested_filter_selection_v1','clock_development_v1']:
        folder=LOG/run
        table=pd.read_csv(folder/'oof_predictions.csv')
        saved=pd.read_csv(folder/'per_heat_metrics.csv')
        assert '6B03205' not in set(table.heat)
        assert set(table.heat)==set(truth)-{'6B03205'}
        isclock=run.startswith('clock_')
        keys=['model','heat'] if isclock else ['model','heat','horizon_s']
        nchecks=0
        for group,part in table.groupby(keys):
            model,heat=group[:2]
            H=0 if isclock else group[2]
            time=part.receipt_time_s.to_numpy() if isclock else part.target_time_s.to_numpy()
            idx=np.rint(time/.5).astype(int)
            assert np.max(np.abs(idx*.5-time))<1e-9
            assert len(np.unique(idx))==len(idx)
            if not isclock:
                assert np.allclose(part.target_time_s-part.origin_time_s,H,atol=1e-9,rtol=0)
                assert len(part)==len(truth[heat])-round(H/.5)
            y=part[['co2_true','co_true']].to_numpy()
            assert np.allclose(y,truth[heat][idx],atol=1e-10,rtol=0)
            raw=part[['co2_pred_raw','co_pred_raw']].to_numpy()
            p=part[['co2_pred','co_pred']].to_numpy()
            assert np.isfinite(raw).all() and np.isfinite(p).all()
            assert np.allclose(p,np.maximum(raw,0),atol=1e-10,rtol=0)
            for j,gas in enumerate(['CO2','CO']):
                match=saved[(saved.model==model)&(saved.heat==heat)&(saved.gas==gas)] if 'model' in saved else saved[(saved.heat==heat)&(saved.gas==gas)]
                if not isclock:match=match[match.horizon_s==H]
                assert len(match)==1
                row=match.iloc[0]
                rmse=float(np.sqrt(np.mean((p[:,j]-y[:,j])**2)))
                mae=float(np.mean(np.abs(p[:,j]-y[:,j])))
                assert np.isclose(row.rmse,rmse,atol=1e-10,rtol=1e-12)
                assert np.isclose(row.mae,mae,atol=1e-10,rtol=1e-12)
                nchecks+=1
                observed=float(np.trapezoid(y[:,j],time))
                predicted=float(np.trapezoid(p[:,j],time))
                volumes.append({'run':run,'model':model,'heat':heat,'horizon_s':H,'gas':gas,
                                'absolute_window_volume_error_m3':abs(predicted-observed),
                                'relative_window_volume_error':abs(predicted-observed)/observed if observed else np.nan})
        if isclock:
            for heat,part in table.groupby('heat'):
                times=[a.receipt_time_s.to_numpy() for _,a in part.groupby('model')]
                assert all(np.array_equal(times[0],a) for a in times[1:])
        checked.append({'run':run,'oof_rows':len(table),'per_heat_gas_metrics_recomputed':nchecks,
                        'oof_sha256':sha(folder/'oof_predictions.csv'),'status':'PASS'})
    choices=json.loads((LOG/'filtering_development_v1/choices.json').read_text(encoding='utf-8'))
    selected=pd.read_csv(LOG/'nested_filter_selection_v1/training_only_filter_choices.csv')
    for _,choice in selected.iterrows():
        trials=[]
        for row in choices:
            if row['heat']==choice.heat and row['H']==choice.H:
                trials.extend((i['inner_macro_scaled_mae'],i['components'],row['tau_s']) for i in row['inner'])
        best=min(trials)
        assert best[1]==choice.components and best[2]==choice.filter_tau_s
        assert np.isclose(best[0],choice.inner_macro_scaled_mae,atol=1e-12,rtol=0)
    volume=pd.DataFrame(volumes)
    volume.to_csv(LOG/'audited_window_volume_errors.csv',index=False)
    summary=volume.groupby(['run','model','horizon_s','gas'],as_index=False)[['absolute_window_volume_error_m3','relative_window_volume_error']].mean()
    summary.to_csv(LOG/'audited_window_volume_macro.csv',index=False)
    result={'status':'PASS','checks':checked,'train_only_filter_selections_checked':len(selected),
            'input_npz_hashes_checked':len(records),'blind_labels_scored':False,
            'metric_tolerance':'absolute 1e-10; relative 1e-12 for CSV round trips',
            'scope':'Independent raw-array/CSV score and clock recheck, not independent refit or physical validation',
            'code_sha256':sha(Path(__file__))}
    (LOG/'output_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
