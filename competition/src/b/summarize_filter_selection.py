"""Select filter/component using saved inner folds only, then score outer rows.

Selection rule is fixed in filter_nested_selection_rule.json before the full
filter experiment. No outer target is used to choose the filter or component.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from feasibility import LOG,metrics,digest,save_json


def select_from_inner(choices):
    groups=sorted({(row["heat"],row["H"]) for row in choices})
    selected=[]
    for held,H in groups:
        subset=[row for row in choices if row["heat"]==held and row["H"]==H]
        trials=[{"heat":held,"H":H,"filter_tau_s":row["tau_s"],**inner}
                for row in subset for inner in row["inner"]]
        best=min(trials,key=lambda row:(row["inner_macro_scaled_mae"],row["components"],row["filter_tau_s"]))
        match=next(row for row in subset if row["tau_s"]==best["filter_tau_s"])
        if match["components"]!=best["components"]:
            raise AssertionError("Chosen inner component has no matching outer-fit prediction")
        selected.append(best)
    return selected


def main():
    source=LOG/"filtering_development_v1";out=LOG/"nested_filter_selection_v1";out.mkdir(exist_ok=False)
    if not (source/"run.json").exists():
        raise RuntimeError("Full fixed-filter experiment must complete before joint selection")
    rule=json.loads((LOG/"filter_nested_selection_rule.json").read_text(encoding="utf-8"))
    choices=json.loads((source/"choices.json").read_text(encoding="utf-8"))
    selections=select_from_inner(choices)
    predictions=pd.read_csv(source/"oof_predictions.csv")
    output=[];scores=[]
    for choice in selections:
        name=f"optical_PLS_ewm{choice['filter_tau_s']}"
        subset=predictions[(predictions.model==name)&(predictions.heat==choice["heat"])
                           &(predictions.horizon_s==choice["H"])].copy()
        if not len(subset):raise AssertionError("Missing matched outer predictions")
        subset=subset.sort_values("origin_time_s")
        if not np.allclose(np.diff(subset.target_time_s),.5,atol=1e-9,rtol=0):
            raise AssertionError("Target spacing changed")
        truth=subset[["co2_true","co_true"]].to_numpy()
        raw=subset[["co2_pred_raw","co_pred_raw"]].to_numpy()
        for row in metrics(truth,raw):
            scores.append({"heat":choice["heat"],"horizon_s":choice["H"],
                           "selected_filter_tau_s":choice["filter_tau_s"],
                           "selected_components":choice["components"],**row})
        subset["model"]="nested_selected_optical_PLS"
        subset["selected_filter_tau_s"]=choice["filter_tau_s"]
        subset["selected_components"]=choice["components"]
        output.append(subset)
    pd.DataFrame(selections).to_csv(out/"training_only_filter_choices.csv",index=False)
    pd.DataFrame(scores).to_csv(out/"per_heat_metrics.csv",index=False)
    pd.concat(output,ignore_index=True).to_csv(out/"oof_predictions.csv",index=False)
    macro=pd.DataFrame(scores).groupby(["horizon_s","gas"],as_index=False)[["mae","rmse","r2"]].mean()
    macro.to_csv(out/"macro_metrics.csv",index=False)
    save_json(out/"run.json",{"status":"complete","code_sha256":digest(Path(__file__)),
              "source_run_sha256":digest(source/"run.json"),
              "predeclared_rule_sha256":digest(LOG/"filter_nested_selection_rule.json"),
              "selection_input":"choices.json inner losses only; no outer target or outer score",
              "scope":"nested selection inside fixed filter set; iterative overall research remains development",
              "rule":rule})
    print(macro.to_string(index=False),flush=True)


if __name__=="__main__":
    main()
