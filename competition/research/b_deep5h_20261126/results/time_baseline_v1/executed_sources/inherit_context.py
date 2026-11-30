"""Replay fixed-origin events and bind inherited diagnostics without rewriting them.

The old saturation-iteration trajectories and local FOPDT profiles are copied by
hash, not refitted in this study. Their numerical/physical scope stays explicit.
"""
import argparse
import time
import numpy as np
import pandas as pd
from common import ROOT,STAGE,begin,save,digest,load_heats
from refinement_dynamics import onset


def main(out):
    start=time.perf_counter();heats=load_heats();sources=[]
    base=ROOT/"competition/logs/repro/b_full10_20261126/onset_local_v1"
    files={"onset_macro.csv":base/"onset_macro.csv",
           "local_profile_summary.csv":base/"local_profile_summary.csv",
           "saturation_iteration_budget_inherited.csv":ROOT/"competition/logs/repro/b_refinement_20261126_1011/saturation_budget_v1/budget_metrics.csv",
           "prelabel_all_scores_inherited.csv":ROOT/"competition/results/b_full10_20261126/prelabel_frozen_prediction_validation.csv"}
    for name,path in files.items():
        (out/name).write_bytes(path.read_bytes());sources.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path)))
    events,pred=onset(heats)
    oldpath=base/"onset_predictions.csv";old=pd.read_csv(oldpath,float_precision="round_trip")
    sources.append(dict(path=str(oldpath.relative_to(ROOT)),sha256=digest(oldpath)))
    keys=["heat","origin_s","threshold_m3_s","model"]
    a=pred.sort_values(keys).reset_index(drop=True);b=old.sort_values(keys).reset_index(drop=True)
    assert len(a)==len(b)==450 and np.array_equal(a[keys].to_numpy(),b[keys].to_numpy())
    errors={}
    for field in ["tau_on_s","k_on_m3","prediction_s","truth_s","error_s","early_q_m3_s"]:
        error=float(np.max(abs(a[field]-b[field])));errors[field]=error
        assert np.allclose(a[field],b[field],atol=1e-10,rtol=1e-12)
    assert np.array_equal(a.training_heats.to_numpy(),b.training_heats.to_numpy())
    pred.to_csv(out/"replayed_onset_predictions.csv",index=False)
    events.to_csv(out/"replayed_onset_events.csv",index=False)
    macro=pred.assign(abs_error=abs(pred.error_s)).groupby(["origin_s","threshold_m3_s","model"],as_index=False).agg(
        mae_s=("abs_error","mean"),max_abs_error_s=("abs_error","max"),
        extrapolated_heats=("extrapolation","sum"),before_origin_predictions=("prediction_before_origin","sum"))
    macro.to_csv(out/"replayed_onset_macro.csv",index=False)
    macro[macro.threshold_m3_s==1].to_csv(out/"early_flow_origin_sensitivity.csv",index=False)
    description=[]
    for threshold in [.5,1.,2.,3.,5.]:
        z=events[(events.origin_s==10)&(events.threshold_m3_s==threshold)]
        x=1/z.early_q_m3_s.to_numpy();y=z.onset_s.to_numpy()
        description.append(dict(threshold_m3_s=threshold,k_on_m3=float(x@y/(x@x)),
            mean_onset_progress_m3=float(z.onset_progress_m3.mean()),
            early_flow_min=float(z.early_q_m3_s.min()),early_flow_max=float(z.early_q_m3_s.max()),
            note="Descriptive all-ten fit, not another held-out score or physical transport estimate"))
    pd.DataFrame(description).to_csv(out/"onset_descriptive_progress_scale.csv",index=False)
    loc=pd.read_csv(base/"local_profile_summary.csv")
    cols=["heat","gas","best_tau_s","best_T_s","best_condition","K","gain_vs_trend"]
    first=loc[loc.trend_degree==1][cols];second=loc[loc.trend_degree==2][cols]
    joined=first.merge(second,on=["heat","gas"],validate="one_to_one",suffixes=("_linear_trend","_quadratic_trend"))
    joined["absolute_tau_change_s"]=abs(joined.best_tau_s_linear_trend-joined.best_tau_s_quadratic_trend)
    joined["gain_sign_changed"]=np.sign(joined.K_linear_trend)!=np.sign(joined.K_quadratic_trend)
    joined.to_csv(out/"inherited_local_trend_choice_changes.csv",index=False)
    for h in heats:sources.append(dict(path=h["path"],sha256=h["sha256"]))
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,source_sha256=digest(__file__),
        onset_replay_max_abs_errors=errors,inputs=sources,
        replayed="Fixed-origin onset predictions only; all450rows compared to frozen result",
        inherited_not_refitted=["Saturation20/100/300iteration budgets","Retrospective local FOPDT profiles","Historical prelabel scores"],
        scope="Research context with explicit chronology; not extra independent replications"))
    print(dict(status="complete",onset_rows=len(pred),local_pairs=len(joined),max_tau_change=float(joined.absolute_tau_change_s.max())),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);a=p.parse_args()
    out=begin(a.output,dict(scope="Inherited diagnostic context and fixed-origin event replay"));main(out)
