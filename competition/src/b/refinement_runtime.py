"""Measure conservative prefix-recomputed optical93 inference on this host."""
import argparse
import platform
import sys
import time
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from refinement_common import load_heats,HGB,output_dir,save,digest
from refinement_featurebank import external93


def run(out):
    heats=load_heats();blind=next(h for h in heats if h['heat']=='6B03205')
    old=[h for h in heats if h['heat']!='6B03205'];n=len(blind['time_s'])
    x=np.concatenate([external93(h) for h in old]);y=np.concatenate([h['gas'] for h in old])
    models=[]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        for j in range(2):
            model=HistGradientBoostingRegressor(**HGB);model.fit(x,y[:,j]);models.append(model)
        full=external93(blind);rows=[];predictions=[];feature_error=0.
        for end in range(1,n+1):
            start=time.perf_counter()
            prefix=dict(blind)
            prefix['intensity']=blind['intensity'][:end]
            # Only spectral arrays enter external93; no blind gas is accessed.
            feature=external93(prefix)[-1:];after_feature=time.perf_counter()
            pred=np.array([model.predict(feature)[0] for model in models]);after_predict=time.perf_counter()
            feature_error=max(feature_error,float(np.max(np.abs(feature-full[end-1:end]))))
            rows.append(dict(index=end-1,time_s=float(blind['time_s'][end-1]),
                feature_seconds=after_feature-start,prediction_seconds=after_predict-after_feature,total_seconds=after_predict-start))
            predictions.append(pred)
    if feature_error!=0:raise AssertionError('Streaming-prefix feature drift')
    predictions=np.stack(predictions);reference=pd.read_csv(Path(__file__).resolve().parents[3]/'competition/logs/repro/b_refinement_20261126_1011/blind_candidates_v1/heat_6B03205_candidates.csv')
    reference=reference[(reference.input_budget=='optical93')&(reference.training_policy=='full')].sort_values('target_time_s')
    truth=reference[['co2_pred_raw','co_pred_raw']].to_numpy()
    if predictions.shape!=truth.shape or not np.isfinite(predictions).all():raise AssertionError('Prediction shape/finite')
    error=float(np.max(np.abs(predictions-truth)))
    if error>1e-10:raise AssertionError('Frozen blind-model prediction drift')
    timings=pd.DataFrame(rows);timings.to_csv(out/'per_frame_times.csv',index=False)
    notes=[str(w.message) for w in caught]
    result=dict(status='complete' if not notes else 'warnings_need_review',warnings=notes,model='Fixed optical93 full historical training',
        rows=n,training_rows=len(x),threads=4,python=sys.version,platform=platform.platform(),processor=platform.processor(),
        prefix_feature_max_error=feature_error,prediction_max_error=error,first_frame_seconds=float(timings.total_seconds.iloc[0]),
        median_seconds=float(timings.total_seconds.median()),p95_seconds=float(timings.total_seconds.quantile(.95)),
        maximum_seconds=float(timings.total_seconds.max()),frames_exceeding_05_seconds=int((timings.total_seconds>.5).sum()),
        scope='Conservative prefix recomputation plus inference only; excludes acquisition, I/O, training, scheduling and actuation; not a hard real-time guarantee',
        code_sha256=digest(__file__))
    save(out/'run.json',result);print(result,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    with threadpool_limits(limits=4):run(output_dir(args.output))
