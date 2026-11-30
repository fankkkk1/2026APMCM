"""Read-only aggregation of all first-batch results and frozen baseline errors."""
import json
import time
import numpy as np
import pandas as pd
from common import ROOT,STAGE,save,digest,begin,cache_data


def main():
    start=time.perf_counter();out=begin("phase1_summary_v1",dict(scope="saved results only, no fitting"))
    result=STAGE/"results";inputs=[]
    def read(study,name):
        p=result/study/name
        inputs.append(dict(path=str(p.relative_to(ROOT)),sha256=digest(p)))
        return pd.read_csv(p)
    inj=read("injection_v1","case_metrics.csv")
    cols=["raw_threshold_recall","repair_recall","incremental_recall","off_injection_new_fraction",
          "rmse_recovery","rmse_unprocessed","relative_l2"]
    by=inj[inj.kind=="narrow_channel"].groupby(["heat","length_frames","multiplier"],as_index=False)[cols].mean()
    by.to_csv(out/"injection_by_heat.csv",index=False)
    by.groupby(["length_frames","multiplier"],as_index=False)[cols].mean().to_csv(out/"injection_macro.csv",index=False)
    block=read("spectral_blocks_v1","block_metrics.csv")
    by=block.groupby(["heat","axis","size","method","scoring"],as_index=False)[["rmse","relative_l2"]].mean()
    by.to_csv(out/"block_by_heat.csv",index=False)
    by.groupby(["axis","size","method","scoring"],as_index=False)[["rmse","relative_l2"]].mean().to_csv(out/"block_macro.csv",index=False)
    oxygen=read("oxygen_sensitivity_v1","sensitivity_metrics.csv")
    oxygen.groupby("heat",as_index=False).agg(C_rmse_min=("cumulative_rmse_m3","min"),
        C_rmse_max=("cumulative_rmse_m3","max"),qmax_min=("flow_max","min"),qmax_max=("flow_max","max"),
        q_p99_min=("flow_p99","min"),q_p99_max=("flow_p99","max")).to_csv(out/"oxygen_parameter_envelope.csv",index=False)
    # Scores agree with the parent on the exact full-H0 protocol.
    a=read("ablation_v1","macro_metrics.csv")
    a=a[(a.protocol=="full_H0")&(a.evaluation=="full")]
    expected={"oxygen":dict(CO2=2.243392,CO=6.151816),"optical93":dict(CO2=3.761559,CO=11.265030),
              "fusion95":dict(CO2=2.439057,CO=6.886055)}
    comparison=[]
    for model,gasvalues in expected.items():
        for gas,value in gasvalues.items():
            actual=float(a.loc[(a.model==model)&(a.gas==gas),"rmse"].iloc[0])
            assert abs(actual-value)<1e-6
            comparison.append(dict(model=model,gas=gas,actual=actual,parent_rounded=value))
    save(out/"frozen_score_replay.json",dict(status="PASS",scope="same fullH0, fixed features, same targets",scores=comparison))
    # Raw tail error contribution is a pooled-SSE decomposition, not macro-RMSE.
    oldpath=ROOT/"competition/results/b_full10_20261126/prediction_curves_all10_primary.csv"
    old=pd.read_csv(oldpath);inputs.append(dict(path=str(oldpath.relative_to(ROOT)),sha256=digest(oldpath)))
    rows=[]
    for (model,heat),dd in old.groupby(["input_setting","heat"]):
        for key,gas in [("co2","CO2"),("co","CO")]:
            e=dd[key+"_pred"].to_numpy()-dd[key+"_true"].to_numpy()
            tail=~dd.quality_keep.to_numpy(bool)
            total=float(e@e)
            for phase,mask in [("full",np.ones(len(e),bool)),("retained",~tail),("declared_tail",tail)]:
                if not mask.any():continue
                rows.append(dict(model=model,heat=heat,gas=gas,phase=phase,n=int(mask.sum()),
                    sse=float(e[mask]@e[mask]),within_heat_sse_fraction=float(e[mask]@e[mask])/total,
                    rmse=float(np.sqrt(np.mean(e[mask]**2)))))
    tail=pd.DataFrame(rows);tail.to_csv(out/"tail_error_decomposition_by_heat.csv",index=False)
    pooled=tail.groupby(["model","gas","phase"],as_index=False).agg(n=("n","sum"),sse=("sse","sum"))
    total=pooled[pooled.phase=="full"][["model","gas","sse"]].rename(columns={"sse":"full_sse"})
    pooled=pooled.merge(total,on=["model","gas"],validate="many_to_one")
    pooled["pooled_sse_fraction"]=pooled.sse/pooled.full_sse
    pooled.to_csv(out/"tail_error_decomposition_pooled.csv",index=False)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,inputs=inputs,
        source_sha256=digest(__file__),macro_unit="equal-heat means; within-heat windows first averaged",
        limitations="Reference-injection metrics are not real-noise truth; tail SSE is descriptive and is not grounds for deleting targets"))
    print({"status":"complete","seconds":time.perf_counter()-start},flush=True)


if __name__=="__main__":main()
