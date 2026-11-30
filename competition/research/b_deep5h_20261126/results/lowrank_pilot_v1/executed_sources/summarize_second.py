"""Aggregate saved second-batch results without selecting a winning test model.

This script performs no fit and draws no figure. Optional studies retain explicit
pending status; completed source tables are copied by hash into provenance.
"""
import argparse
import json
import time
import numpy as np
import pandas as pd
from common import ROOT,STAGE,begin,save,digest


def main(name):
    started=time.perf_counter();out=begin(name,dict(scope="Saved-result aggregation"))
    sources=[];states={}

    def read(study,filename):
        p=STAGE/"results"/study/filename
        sources.append(dict(path=str(p.relative_to(ROOT)),sha256=digest(p)))
        return pd.read_csv(p)

    def completed(study):
        path=STAGE/"results"/study/"run.json"
        if not path.exists():states[study]="pending_or_running";return False
        record=json.loads(path.read_text(encoding="utf8"))
        sources.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path)))
        states[study]=record["status"]
        return record["status"]=="complete"

    if completed("representation_v1"):
        a=read("representation_v1","macro_metrics.csv")
        a.to_csv(out/"representation_macro.csv",index=False)
        p=read("representation_v1","per_heat_metrics.csv")
        baseline=p[(p.kind=="fixed")&(p.model=="oxygen")].drop(columns=["kind","model"])
        keys=["study","horizon_s","evaluation","heat","gas"]
        cols=["rmse","absolute_relative_volume_error"]
        paired=p.merge(baseline[keys+cols],on=keys,validate="many_to_one",suffixes=("","_oxygen"))
        paired["delta_rmse"]=paired.rmse-paired.rmse_oxygen
        paired["relative_rmse_change"]=paired.rmse/paired.rmse_oxygen-1
        paired["delta_volume_error"]=paired.absolute_relative_volume_error-paired.absolute_relative_volume_error_oxygen
        paired.to_csv(out/"representation_paired_by_heat.csv",index=False)
        paired.groupby(["kind","model","horizon_s","evaluation","gas"],as_index=False).agg(
            mean_rmse_change=("delta_rmse","mean"),
            improved_heat_count=("delta_rmse",lambda v:int((v<0).sum())),
            worse_heat_count=("delta_rmse",lambda v:int((v>0).sum())),
            mean_volume_error_change=("delta_volume_error","mean"),
            largest_worsening=("delta_rmse","max"),largest_improvement=("delta_rmse","min")
        ).to_csv(out/"representation_paired_macro.csv",index=False)
        path=STAGE/"results/representation_v1/choices.json"
        sources.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path)))
        selected=[]
        for row in json.loads(path.read_text(encoding="utf8")):
            for j,gas in enumerate(["CO2","CO"]):
                selected.append(dict(held=row["held"],horizon_s=row["horizon_s"],budget=row["budget"],
                    gas=gas,selected=row["selected_CO2_CO"][j]))
        select=pd.DataFrame(selected);select.to_csv(out/"representation_choices.csv",index=False)
        select.groupby(["budget","horizon_s","gas","selected"],as_index=False).size().to_csv(out/"representation_choice_counts.csv",index=False)

    if completed("wavelength_jitter_v1"):
        a=read("wavelength_jitter_v1","macro_metrics.csv")
        ref=a[a.delta_nm==0][["model","evaluation","gas","rmse","volume_error"]]
        a=a.merge(ref,on=["model","evaluation","gas"],validate="many_to_one",suffixes=("","_nominal"))
        a["relative_rmse_change"]=a.rmse/a.rmse_nominal-1
        a.to_csv(out/"jitter_macro_relative.csv",index=False)

    if completed("gain_compare_v1"):
        a=read("gain_compare_v1","matched_cases.csv")
        cols=["repair_recall","incremental_recall","raw_threshold_recall","off_injection_new_repairs",
              "rmse_recovery","rmse_unprocessed","relative_l2"]
        by=a.groupby(["heat","case","method"],as_index=False)[cols].mean()
        by.to_csv(out/"gain_by_heat.csv",index=False)
        by.groupby(["case","method"],as_index=False)[cols].mean().to_csv(out/"gain_macro.csv",index=False)
        a.groupby("method",as_index=False).agg(cases=("case","size"),
            injected_scored=("scored_injected","sum"),additional_repairs=("off_injection_new_repairs","sum")
        ).to_csv(out/"gain_total_support.csv",index=False)

    if completed("gain_natural_v1"):
        a=read("gain_natural_v1","natural_repair_audit.csv")
        a.to_csv(out/"natural_gain_by_heat.csv",index=False)
        a.groupby("method",as_index=False).agg(nodes=("nodes","sum"),repairs=("repairs","sum"),
            cap_changed=("cap_changed","sum"),repairs_in_candidate_NaK_bands=("repairs_in_candidate_NaK_bands","sum"),
            min_fraction=("fraction","min"),max_fraction=("fraction","max"),
            mean_alteration_l2_fraction=("alteration_l2_fraction","mean")
        ).to_csv(out/"natural_gain_totals.csv",index=False)

    if completed("physical_curvature_v1"):
        a=read("physical_curvature_v1","metrics.csv")
        a.groupby("heat",as_index=False).agg(C_rmse_min=("C_rmse_m3","min"),C_rmse_max=("C_rmse_m3","max"),
            qmax_min=("q_max","min"),qmax_max=("q_max","max"),
            qp99_min=("q_p99","min"),qp99_max=("q_p99","max"),
            gradient_max=("projected_gradient_max","max"),iterations_max=("iterations","max")
        ).to_csv(out/"physical_curvature_heat_envelope.csv",index=False)
        b=a.groupby(["heat","eta"],as_index=False).agg(qmax_min=("q_max","min"),qmax_max=("q_max","max"),
            C_rmse_min=("C_rmse_m3","min"),C_rmse_max=("C_rmse_m3","max"))
        b["qmax_relative_range"]=b.qmax_max/b.qmax_min-1
        b.to_csv(out/"physical_curvature_knot_ranges.csv",index=False)

    if completed("physical_gaps_v1"):
        a=read("physical_gaps_v1","gap_metrics.csv")
        by=a.groupby(["heat","model","spacing_s"],as_index=False,dropna=False).rmse_m3.mean()
        by.to_csv(out/"physical_gaps_by_heat.csv",index=False)
        by.groupby(["model","spacing_s"],as_index=False,dropna=False).agg(rmse_m3=("rmse_m3","mean"),
            worst_heat_rmse_m3=("rmse_m3","max"),heats=("heat","nunique")).to_csv(out/"physical_gaps_macro.csv",index=False)

    save(out/"run.json",dict(status="complete",study_status=states,inputs=sources,
        source_sha256=digest(__file__),seconds=time.perf_counter()-started,
        notes=["Equal-heat summaries; all predeclared candidates retained",
               "No improvement claim inferred by choosing a lowest held-out score",
               "Pending optional experiments are not completed evidence"]))
    print(dict(output=str(out),study_status=states),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);a=p.parse_args();main(a.output)
