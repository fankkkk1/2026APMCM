"""Summarize saved results and verify the two inherited immutable deliveries."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from common import ROOT,STAGE,save,digest

DEEP=ROOT/'competition/research/b_deep5h_20261126'
OLD=ROOT/'competition/results/b_full10_20261126'


def inherited_integrity(out):
    records=[]
    for p,base,expected in [
        (OLD/'delivery_manifest.json',ROOT,'8875e4d08dbfea0e4fdf21d50b1da884bcb31b0647c3c30d0158463067a220ee'),
        (DEEP/'research_manifest.json',DEEP,'6c4ee77f24b06db4e4cb5ac1a356721fa2854d6c8f2a3eee632d72e0f8f1277b')]:
        assert digest(p)==expected
        rows=json.loads(p.read_text(encoding='utf8'))['artifacts'];bad=[]
        for r in rows:
            q=base/r['path']
            if not q.is_file() or digest(q)!=r['sha256']:bad.append(r['path'])
        records.append(dict(manifest=str(p.relative_to(ROOT)),manifest_sha256=digest(p),
                            files=len(rows),changed_or_missing=bad))
    save(out/'inherited_integrity.json',dict(status='PASS' if not any(r['changed_or_missing'] for r in records) else 'FAIL',records=records))
    assert not any(r['changed_or_missing'] for r in records)
    return records


def main(run,output):
    out=STAGE/'results'/output;out.mkdir(exist_ok=False)
    results=STAGE/'results'/run
    a=pd.read_csv(results/'macro_metrics.csv')
    old=pd.read_csv(DEEP/'results/ablation_v1/macro_metrics.csv')
    fixed95=old[(old.protocol=='full_H0')&(old.model=='fusion95')].copy()
    all_metrics=pd.concat([a,fixed95],ignore_index=True)
    all_metrics.to_csv(out/'all_macro_metrics.csv',index=False)
    primary=all_metrics[(all_metrics.protocol=='full_H0')&(all_metrics.evaluation=='full')]
    primary.to_csv(out/'primary_metrics.csv',index=False)
    p=pd.read_csv(results/'per_heat_metrics.csv')
    pp=p[(p.protocol=='full_H0')&(p.evaluation=='full')]
    pp.to_csv(out/'primary_per_heat.csv',index=False)
    contrasts=[]
    for gas in ['CO2','CO']:
        z=pp[pp.gas==gas].pivot(index='heat',columns='model',values='rmse')
        for name in ['C_brightness5','fusion_brightness6','selected_fusion','contrasts6']:
            delta=z[name]-z.oxygen
            contrasts.append(dict(gas=gas,model=name,lower_rmse_heats=int((delta<0).sum()),
                                  equal_heats=int((delta==0).sum()),higher_rmse_heats=int((delta>0).sum()),
                                  mean_paired_rmse_change=float(delta.mean()),
                                  worst_paired_rmse_change=float(delta.max())))
    pd.DataFrame(contrasts).to_csv(out/'paired_oxygen_comparison.csv',index=False)
    choices=json.loads((results/'choices.json').read_text(encoding='utf8'))
    final=next(r for r in choices if r['protocol']=='all_ten_for_new_heat')
    pd.DataFrame([dict(protocol=r['protocol'],held=r.get('held','all_sources'),selected=r['selected'])
                  for r in choices]).to_csv(out/'selected_inputs.csv',index=False)
    corr=pd.read_csv(OLD/'oxygen_gas_correlations.csv');corr=corr[corr.evaluation=='full']
    cr=corr.groupby('variable').agg(pearson_min=('pearson','min'),pearson_max=('pearson','max'),
                                   spearman_min=('spearman','min'),spearman_max=('spearman','max'))
    cr.to_csv(out/'q2_relationship_ranges.csv')
    continuous=pd.read_csv(OLD/'continuous_signals_10heats.csv')
    totals=continuous.sort_values('time_s').groupby('heat').tail(1).sort_values('heat')
    totals=totals[['heat','time_s','C_m3','G_co2_m3','G_co_m3']].copy()
    totals['CO_share_of_two_gases']=totals.G_co_m3/(totals.G_co_m3+totals.G_co2_m3)
    totals.to_csv(out/'q2_totals_by_heat.csv',index=False)
    event=pd.read_csv(DEEP/'results/inherited_context_v1/onset_descriptive_progress_scale.csv')
    onset=event.loc[event.threshold_m3_s==1.].iloc[0]
    q=np.array([2.,2.4,3.,4.,5.,6.5,7.2,9.,12.])
    pd.DataFrame(dict(q_early_m3_s=q,tau_apparent_s=float(onset.k_on_m3)/q,
        outside_observed_early_flow_span=(q<onset.early_flow_min)|(q>onset.early_flow_max))).to_csv(out/'q2_apparent_delay_scenarios.csv',index=False)
    integrity=inherited_integrity(out)
    save(out/'summary.json',dict(status='PASS_AUTHOR_SUMMARY',final_input=final['selected'],
        outer_input_counts=pd.Series([r['selected'] for r in choices if r['protocol']=='full_H0']).value_counts().to_dict(),
        scope='Complete H0, equal-heat scoring; all data are developmental',
        inputs=[dict(path=str(p.relative_to(ROOT)),sha256=digest(p)) for p in [results/'macro_metrics.csv',
            results/'predictions.csv',results/'choices.json',DEEP/'results/ablation_v1/macro_metrics.csv']],
        inherited_files_checked=sum(r['files'] for r in integrity),source_sha256=digest(__file__)))
    print(primary.to_string(index=False),flush=True)
    print('Final input:',final['selected'],'; inherited manifests intact.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',default='full_v1');p.add_argument('--output',default='summary_v1')
    a=p.parse_args();main(a.run,a.output)
