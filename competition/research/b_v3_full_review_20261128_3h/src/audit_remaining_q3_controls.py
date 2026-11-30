"""Rescore the remaining published legacy controls from saved outputs.

This expands coverage beyond the final-fusion check; no model is rerun.
"""
from pathlib import Path
import hashlib
import json
from datetime import datetime,timezone

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2];OUT=HERE/'checks'
PAPER=ROOT/'competition/paper/full10_third_draft_20261128'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    numbers=json.loads((PAPER/'evidence/paper_numbers.json').read_text(encoding='utf8'))
    expected=[r for key in ['primary','time_controls','horizons','clock'] for r in numbers[key]
              if r.get('evaluation')=='full']
    desired={(r['study'],r.get('protocol',''),r['model'],r['horizon_s'],r['gas']) for r in expected}
    sources=[ROOT/p for p in [
        'competition/research/b_integrated_20261126/results/full_v1/predictions.csv',
        'competition/research/b_deep5h_20261126/results/ablation_v1/predictions.csv',
        'competition/research/b_deep5h_20261126/results/time_baseline_v1/predictions.csv',
        'competition/research/b_deep5h_20261126/results/clock_hgb_full_v1/predictions.csv']]
    index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    raw={}
    for item in index:
        with np.load(ROOT/item['path']) as z:
            raw[item['heat']]={k:z[k] for k in ['time_s','oxygen_m3','co2_m3_s','co_m3_s']}
    groups=[];bindings=[];max_truth=0.;max_origin=0.;max_clip=0.
    for path in sources:
        pieces=[]
        for chunk in pd.read_csv(path,chunksize=120000):
            if 'protocol' not in chunk:chunk['protocol']=''
            tuples=list(zip(chunk.study,chunk.protocol,chunk.model,chunk.horizon_s,chunk.gas))
            take=np.fromiter((key in desired for key in tuples),dtype=bool,count=len(chunk))
            if take.any():pieces.append(chunk.loc[take])
        if not pieces:raise ValueError('No intended published controls: '+str(path))
        chosen=pd.concat(pieces,ignore_index=True)
        for key,z in chosen.groupby(['study','protocol','model','horizon_s','heat','gas'],dropna=False):
            study,protocol,model,horizon,heat,gas=key
            z=z.sort_values('target_time_s');t=z.target_time_s.to_numpy()
            assert not z.target_time_s.duplicated().any()
            d=raw[heat];ix=np.rint(t/.5).astype(int)
            observed=d['co2_m3_s' if gas=='CO2' else 'co_m3_s'][ix]
            y=z.truth.to_numpy();p=z.prediction.to_numpy();e=p-y
            discrepancy=float(np.max(abs(y-observed)));max_truth=max(max_truth,discrepancy)
            assert discrepancy<1e-12
            # Clock aligned-state origin_time_s records a source clock, not a
            # forecast lead, so only ordinary forecast controls use this test.
            if study!='same_input_clock_HGB':
                origin=float(np.max(abs(t-z.origin_time_s.to_numpy()-horizon)))
                assert origin<1e-12;max_origin=max(max_origin,origin)
            clip=float(np.max(abs(p-np.maximum(z.prediction_raw.to_numpy(),0.))))
            assert clip<1e-12;max_clip=max(max_clip,clip)
            total=float(np.trapezoid(y,t));difference=float(np.trapezoid(e,t))
            groups.append(dict(study=study,protocol=protocol,model=model,horizon_s=int(horizon),heat=heat,gas=gas,
                n=len(y),rmse=float(np.sqrt(np.mean(e*e))),mae=float(abs(e).mean()),
                r2=float(1-(e@e)/np.sum((y-y.mean())**2)),volume_error=abs(difference)/total))
        bindings.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path),selected_rows=len(chosen)))
    detail=pd.DataFrame(groups)
    # The same oxygen outputs appear under distinct study names, which are
    # retained intentionally; no duplicate group is pooled twice.
    assert not detail.duplicated(['study','protocol','model','horizon_s','heat','gas']).any()
    macro=detail.groupby(['study','protocol','model','horizon_s','gas'],dropna=False).agg(
        rmse=('rmse','mean'),mae=('mae','mean'),r2=('r2','mean'),volume_error=('volume_error','mean'),
        worst_rmse=('rmse','max'),heats=('heat','nunique'),n=('n','sum')).reset_index()
    errors=[]
    for target in expected:
        z=macro[(macro.study==target['study'])&(macro.protocol==target.get('protocol',''))&
                (macro.model==target['model'])&(macro.horizon_s==target['horizon_s'])&(macro.gas==target['gas'])]
        assert len(z)==1,(target,z)
        row=z.iloc[0]
        for field in ['rmse','mae','r2','volume_error','worst_rmse']:
            if field in target:
                error=abs(float(row[field])-target[field]);errors.append(error)
                assert error<1e-8,(target['study'],target['model'],target['gas'],field,error)
        assert row.heats==target['heats'] and row.n==target['n']
    detail.to_csv(OUT/'remaining_q3_control_metrics_per_heat.csv',index=False)
    macro.to_csv(OUT/'remaining_q3_control_metrics_macro.csv',index=False)
    result=dict(status='PASS_SAVED_CONTROL_RESCORING',created_utc=datetime.now(timezone.utc).isoformat(),
        input_sources=bindings,paper_number_records_checked=len(expected),per_heat_groups=len(detail),
        max_paper_number_rounding_difference=max(errors),max_raw_truth_difference=max_truth,
        max_forecast_origin_difference=max_origin,max_nonnegative_clipping_difference=max_clip,
        model_refits=0,
        scope='Legacy control and clock-HGB arithmetic from saved outputs and current raw labels; fixed companion controls are kept distinct from final optical fusion and from physical-delay identification.')
    (OUT/'remaining_q3_controls_receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
