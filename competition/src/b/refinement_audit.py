"""Independent raw-array/CSV metric and parameter replay, without model refits."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from refinement_common import LOG,load_heats,save,digest


def audit_predictions(name,heats):
    folder=LOG/name;df=pd.read_csv(folder/'oof_predictions.csv');saved=pd.read_csv(folder/'per_heat_metrics.csv')
    expected={h['heat']:h for h in heats};checks=0
    keys=['study','family','budget','heat','horizon_s']
    assert '6B03205' not in set(df.heat)
    for key,a in df.groupby(keys):
        study,family,budget,heat,H=key
        a=a.sort_values('target_time_s');v=a.target_time_s.to_numpy();origin=a.origin_time_s.to_numpy()
        index=np.rint(v/.5).astype(int)
        assert len(np.unique(index))==len(index) and np.allclose(v-origin,H,rtol=0,atol=1e-12)
        y=a[['co2_true','co_true']].to_numpy();truth=expected[heat]['gas'][index]
        assert np.allclose(y,truth,rtol=0,atol=1e-10)
        raw=a[['co2_pred_raw','co_pred_raw']].to_numpy();p=np.maximum(raw,0)
        assert np.allclose(p,a[['co2_pred','co_pred']],rtol=0,atol=1e-10)
        cut={'6C02057':376.,'6C02059':717.5}.get(heat,np.inf);q=v<cut
        assert np.array_equal(a.quality_keep.to_numpy(),q)
        for evaluation,mask in [('full',np.ones(len(a),dtype=bool)),('quality_masked',q)]:
            selected=saved[(saved.study==study)&(saved.family==family)&(saved.budget==budget)&
                (saved.heat==heat)&(saved.horizon_s==H)&(saved.evaluation==evaluation)]
            assert len(selected)==2 and np.allclose(np.diff(v[mask]),.5,atol=1e-12,rtol=0)
            for j,gas in enumerate(['CO2','CO']):
                yy,pp=y[mask,j],p[mask,j];row=selected[selected.gas==gas].iloc[0]
                var=np.sum((yy-yy.mean())**2);e=pp-yy
                values=dict(mae=np.abs(e).mean(),rmse=np.sqrt(np.mean(e**2)),r2=1-np.sum(e**2)/var,
                    negative_raw_fraction=np.mean(raw[mask,j]<0),observed_volume_m3=np.trapezoid(yy,v[mask]),
                    predicted_volume_m3=np.trapezoid(pp,v[mask]))
                for field,value in values.items():
                    assert np.isclose(row[field],value,rtol=1e-11,atol=1e-9),(name,key,evaluation,gas,field)
                checks+=1
        if family=='mean':
            ytrain=np.concatenate([h['gas'][120:] for h in heats if h['heat'] not in [heat,'6B03205']])
            assert np.allclose(raw,ytrain.mean(axis=0),atol=1e-10,rtol=0)
    macro=pd.read_csv(folder/'macro_metrics.csv')
    group=['study','family','budget','horizon_s','evaluation','gas']
    for key,part in saved.groupby(group):
        select=np.ones(len(macro),dtype=bool)
        for col,value in zip(group,key):select&=macro[col]==value
        assert select.sum()==1;row=macro[select].iloc[0]
        for metric in ['mae','rmse','r2','absolute_relative_volume_error']:
            assert np.isclose(row[metric],part[metric].mean(),rtol=1e-11,atol=1e-10)
        assert np.isclose(row.worst_rmse,part.rmse.max(),rtol=1e-11,atol=1e-10)
    return dict(run=name,oof_rows=len(df),per_heat_gas_records_checked=checks,
                oof_sha256=digest(folder/'oof_predictions.csv'),status='PASS')


def audit_choices(name):
    rows=json.loads((LOG/name/'choices.json').read_text());n=0
    for row in rows:
        assert len(row['training_heats'])==8 and row['heat'] not in row['training_heats']
        assert '6B03205' not in row['training_heats']
        if not row['trials']:continue
        best=min(row['trials'],key=lambda r:(r['inner_macro_scaled_mae'],r['components'] or 0,r['Tf_s']))
        assert best==row['selected'];n+=1
    return n


def audit_onset(heats):
    p=LOG/'onset_local_v1';events=pd.read_csv(p/'onset_events.csv');pred=pd.read_csv(p/'onset_predictions.csv')
    source={h['heat']:h for h in heats};n=0
    for (origin,threshold),part in events.groupby(['origin_s','threshold_m3_s']):
        for _,r in part.iterrows():
            h=source[r.heat];m=h['time_s']<=origin;t=h['time_s'][m];c=h['oxygen_m3'][m]
            q=((t-t.mean())@(c-c.mean()))/np.sum((t-t.mean())**2)
            assert abs(q-r.early_q_m3_s)<1e-11
            first=np.flatnonzero(h['gas'][:,0]>=threshold)[0]
            assert h['time_s'][first]==r.onset_s
        for _,r in pred[(pred.origin_s==origin)&(pred.threshold_m3_s==threshold)].iterrows():
            train=part[part.heat!=r.heat];q=train.early_q_m3_s.to_numpy();y=train.onset_s.to_numpy()
            M=np.column_stack([np.ones(len(q)),1/q]);candidates=[]
            if r.model=='constant':coef=np.array([y.mean(),0.])
            elif r.model=='progress':coef=np.array([0.,max(0,float((1/q)@y/np.sum(1/q**2)))])
            else:
                unconstrained=np.linalg.lstsq(M,y,rcond=None)[0]
                if np.all(unconstrained>=0):candidates.append(unconstrained)
                candidates.extend([np.array([y.mean(),0.]),np.array([0.,max(0,float((1/q)@y/np.sum(1/q**2)))])])
                coef=min(candidates,key=lambda b:np.sum((M@b-y)**2))
            assert np.allclose(coef,[r.tau_on_s,r.k_on_m3],atol=1e-9,rtol=1e-10)
            assert np.isclose(r.prediction_s,coef@[1.,1/r.early_q_m3_s],atol=1e-9,rtol=0)
            n+=1
    return n


def main(runs):
    heats=load_heats();results=[audit_predictions(name,heats) for name in runs]
    choices=audit_choices('causal_coarse_v1');onset=audit_onset(heats)
    output=dict(status='PASS',results=results,nested_choices_checked=choices,
        onset_predictions_independently_reestimated=onset,input_hashes_checked=10,
        scope='Independent raw-array and numeric table replay; not a full independent model refit',
        code_sha256=digest(__file__))
    save(LOG/'refinement_output_audit.json',output);print(json.dumps(output,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('runs',nargs='+');a=p.parse_args();main(a.runs)
