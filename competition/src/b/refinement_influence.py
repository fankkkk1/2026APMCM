"""Paired heat-level descriptive influence; no refits, selection or CIs."""
from pathlib import Path
import pandas as pd
import numpy as np
from refinement_common import save,digest

ROOT=Path(__file__).resolve().parents[3]
R=ROOT/'competition/logs/repro/b_refinement_20261126_1011'


def main():
    raw=pd.read_csv(R/'fusion_fixed_v1/per_heat_metrics.csv')
    raw=raw[(raw.strategy=='pooled_rows150')&raw.budget.isin(['oxygen','optical93','fusion93_process2'])]
    wide=raw.pivot(index=['heat','evaluation','gas'],columns='budget',values='rmse').reset_index()
    assert len(wide)==36 and wide[['oxygen','optical93','fusion93_process2']].notna().all().all()
    wide['fusion_minus_oxygen_rmse']=wide.fusion93_process2-wide.oxygen
    wide['optical_minus_oxygen_rmse']=wide.optical93-wide.oxygen
    folder=R/'paired_heat_influence';folder.mkdir(exist_ok=True)
    wide.to_csv(folder/'paired_rmse.csv',index=False)
    summaries=[]
    for (evaluation,gas),part in wide.groupby(['evaluation','gas']):
        for model in ['optical93','fusion93_process2']:
            delta=(part[model]-part.oxygen).to_numpy()
            delete_one=(delta.sum()-delta)/8
            summaries.append(dict(evaluation=evaluation,gas=gas,comparison=model+' minus oxygen',
                paired_heats=len(part),improved_heats=int(np.sum(delta<0)),mean_rmse_difference=float(delta.mean()),
                fixed_prediction_delete_one_min=float(delete_one.min()),fixed_prediction_delete_one_max=float(delete_one.max()),
                scope='Descriptive influence with OOF predictions frozen; not refitted CV or confidence interval'))
    save(folder/'summary.json',dict(code_sha256=digest(__file__),input_sha256=digest(R/'fusion_fixed_v1/per_heat_metrics.csv'),results=summaries))
    print(pd.DataFrame(summaries).drop(columns='scope').to_string(index=False))


if __name__=='__main__':main()
