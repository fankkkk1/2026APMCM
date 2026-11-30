"""Collect ten already-computed blind candidates without refitting models."""
import json
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
R=ROOT/'competition/logs/repro/b_refinement_20261126_1011'
OUT=ROOT/'competition/results/b_refinement_20261126'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    a=R/'blind_candidates_v1/heat_6B03205_candidates.csv'
    b=R/'blind_oxygen_v1/heat_6B03205_oxygen_baselines.csv'
    optical=pd.read_csv(a);optical['training_weighting']='rows'
    oxygen=pd.read_csv(b).rename(columns={'budget':'input_budget','weighting':'training_weighting'})
    cols=['heat','input_budget','training_policy','training_weighting','origin_time_s','target_time_s','horizon_s',
        'co2_pred_raw','co_pred_raw','co2_pred','co_pred','G_co2_m3','G_co_m3']
    data=pd.concat([optical[cols],oxygen[cols]],ignore_index=True)
    data.insert(0,'candidate_id',data.input_budget+'__'+data.training_policy+'__'+data.training_weighting)
    data.insert(2,'Sequence',np.rint(data.target_time_s/.5).astype(int)+1)
    data=data.sort_values(['candidate_id','target_time_s']).reset_index(drop=True)
    assert len(data)==14790 and data.candidate_id.nunique()==10
    assert not data.duplicated(['candidate_id','Sequence']).any()
    for key,part in data.groupby('candidate_id'):
        assert len(part)==1479 and np.array_equal(part.Sequence,np.arange(1,1480))
        assert np.array_equal(part.target_time_s,np.arange(1479)*.5)
        assert np.array_equal(part.horizon_s,np.zeros(1479))
        for gas in ['co2','co']:
            p=part[gas+'_pred'].to_numpy();raw=part[gas+'_pred_raw'].to_numpy()
            assert np.array_equal(p,np.maximum(raw,0))
            assert np.all(np.diff(part['G_'+gas+'_m3'])>=-1e-10)
            assert abs(np.trapezoid(p,part.target_time_s)-part['G_'+gas+'_m3'].iloc[-1])<1e-8
    OUT.mkdir(exist_ok=True,parents=True)
    file=OUT/'blind_6B03205_all_candidates.csv';data.to_csv(file,index=False)
    metadata=dict(code_sha256=digest(Path(__file__)),output=str(file.relative_to(ROOT)).replace('\\','/'),sha256=digest(file),
        rows=len(data),candidates=10,observations_per_candidate=1479,heat='6B03205',blind_truth_available=False,
        time_start_s=0,time_end_s=739,dt_s=.5,horizon_s=0,
        columns={'candidate_id':'Input budget, historical training policy and row/heat weighting; categorical identifier',
            'Sequence':'Original one-based sequence, not a feature containing future duration',
            'origin_time_s':'Current/past input cutoff; seconds from first record',
            'target_time_s':'Receiver-clock target time in seconds',
            'co2_pred_raw':'Raw model CO2 prediction, m3/s','co_pred_raw':'Raw model CO prediction, m3/s',
            'co2_pred':'Nonnegative CO2 prediction, m3/s','co_pred':'Nonnegative CO prediction, m3/s',
            'G_co2_m3':'Trapezoid cumulative prediction on receiver clock, m3','G_co_m3':'Trapezoid cumulative prediction on receiver clock, m3'},
        sources=[dict(path=str(p.relative_to(ROOT)).replace('\\','/'),sha256=digest(p)) for p in [a,b]],
        notes=['No observed gas labels or accuracy scores exist for this heat.',
            'Candidate spread is sensitivity to inputs/weighting/training policy, not a prediction interval.',
            'Optical marginal coverage diagnostics are stored separately in blind_candidates_v1, and are not error probabilities.'])
    (OUT/'blind_candidates_metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(dict(status='assembled_and_checked',rows=len(data),candidates=10,sha256=digest(file)),indent=2))


if __name__=='__main__':main()
