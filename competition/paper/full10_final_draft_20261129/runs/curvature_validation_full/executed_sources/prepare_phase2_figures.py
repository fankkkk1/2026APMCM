"""Save matched second-batch plot inputs; actual drawing is MATLAB only."""
import argparse
import json
import time
import numpy as np
import pandas as pd
from common import ROOT,STAGE,save,digest


def main(summary,clock=False):
    start=time.perf_counter();source=STAGE/"results"/summary;dest=STAGE/"figure_inputs"
    r=json.loads((source/"run.json").read_text(encoding="utf8"))
    if r["status"]!="complete":raise ValueError("Incomplete summary source")
    sources=[];profiles=[]
    mapping={"phase2_gain.csv":"gain_by_heat.csv","phase2_lowrank.csv":"lowrank_by_heat.csv",
        "phase2_representations.csv":"representation_macro.csv","phase2_jitter.csv":"jitter_macro_relative.csv"}
    if clock:
        mapping.update({"phase2_clock_profiles.csv":"clock_profiles.csv","phase2_clock_choices.csv":"clock_choices.csv",
                        "phase2_clock_paired.csv":"clock_alignment_paired.csv"})
    for output,filename in mapping.items():
        path=source/filename;target=dest/output
        if target.exists() and target.read_bytes()!=path.read_bytes():raise ValueError("Existing figure input changed: "+output)
        if not target.exists():target.write_bytes(path.read_bytes())
        sources.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path),output=str(target.relative_to(ROOT))))
        table=pd.read_csv(path)
        profiles.append(dict(file=output,rows=len(table),columns=list(table),
            missing={k:int(v) for k,v in table.isna().sum().items() if v},
            units="RMSE in problem-defined gas m3/s or recorded-intensity units; ratios dimensionless; clocks seconds/m3"))
    metric=STAGE/"results/physical_curvature_v1/metrics.csv"
    table=pd.read_csv(metric);target=dest/"phase2_curvature.csv"
    if target.exists() and target.read_bytes()!=metric.read_bytes():raise ValueError("Curvature input drift")
    if not target.exists():target.write_bytes(metric.read_bytes())
    sources.append(dict(path=str(metric.relative_to(ROOT)),sha256=digest(metric),output=str(target.relative_to(ROOT))))
    profiles.append(dict(file=target.name,rows=len(table),columns=list(table),missing=int(table.isna().sum().sum()),
                         units="C_rmse m3; q_max m3/s; eta dimensionless; spacing seconds"))
    contracts=[
      dict(id="process_q1_gain_stress",q="Q1",kind="process",height_mm=100,
          question="How do gain separation and two-direction tests change response to narrow perturbations?",
          panels=["repair recall for six declared injection cases","recovery-RMSE / unprocessed-RMSE"],
          claim="Sensitivity depends on burst length/amplitude; original observations are perturbation references, not clean truth",
          statistical_definition="Mean within heat over four matched windows, then equal mean over ten heats; ratio computed per window before averaging"),
      dict(id="result_q1_lowrank_blocks",q="Q1",kind="result",height_mm=135,
          question="Does nested SVD projection dominate interpolation on identical missing blocks and both metrics?",
          panels=["time relative L2","wavelength relative L2","time absolute RMSE","wavelength absolute RMSE"],
          claim="Small relative-error changes do not imply uniform absolute-error improvement; r is projection dimension",
          statistical_definition="Ten heat-level means, each averaging identical windows/locations; no clean-signal or latent-cap truth"),
      dict(id="result_q2_curvature_limits",q="Q2",kind="result",height_mm=100,
          question="Does physical curvature regularization remove flow sensitivity to smoothness and knot spacing?",
          panels=["high-flow heat q maximum","ordinary heat q maximum"],
          claim="More smoothing can reduce knot sensitivity but does not identify unobserved true flow",
          statistical_definition="All 24 predeclared settings per shown heat; deterministic sensitivity, not uncertainty intervals"),
      dict(id="process_q3_representation_controls",q="Q3",kind="process",height_mm=110,
          question="Do binning/baseline controls or a nested representation selector provide stable spectral gains?",
          panels=["optical controls relative to base93","fusion controls relative to oxygen on same receiver targets"],
          claim="All predeclared controls retained; nested selections can fall below the baseline despite a favorable fixed exploratory candidate",
          statistical_definition="H0 common receiver support,12389 targets,ten-heat macro RMSE; different denominators explicitly labeled"),
      dict(id="result_q3_axis_jitter",q="Q3",kind="result",height_mm=90,
          question="How do fixed models respond to a hypothetical held-heat wavelength-axis shift?",
          panels=["CO2","CO"],
          claim="This is test-axis sensitivity, not a calibrated wavelength correction",
          statistical_definition="Training delta=0,held delta=-1,-.5,0,.5,1nm; ten-heat macro RMSE / corresponding nominal RMSE"),
      dict(id="flow_overall_model",q="Q1,Q2,Q3",kind="schematic",height_mm=130,
          question="Which data and validation paths support each research conclusion?",
          panels=["offline Q1 branch","Q2 reconstruction/identifiability branch","causal Q3 branch"],
          claim="Q1 centered offline repair does not feed online Q3; evidence paths join only at reporting",
          statistical_definition="Method diagram from actual scripts, not experimental data"),
    ]
    if clock:
        contracts.append(dict(id="result_q2_clock_profiles",q="Q2,Q3",kind="result",height_mm=155,
            question="Is a response-specific predictive clock localized and does it improve fixed zero-clock predictions?",
            panels=["mean normalized inner-loss grid","per-fold 5% near-optimal count","paired heat RMSE changes versus same-state zero clock"],
            claim="A candidate-loss set is sensitivity, not a physical confidence region; model error and physical delay remain distinct",
            statistical_definition="24 candidates,three inner source-group folds,ten outer heats;10785 common receiver targets"))
    save(STAGE/f"logs/figure_contracts_phase2{'_clock' if clock else ''}.json",dict(
        status="PREPARED_NOT_VISUALLY_ACCEPTED",figures=contracts,sources=sources,profiles=profiles,
        source_sha256=digest(__file__),width_mm=160,font_pt=8,backend="MATLAB",seconds=time.perf_counter()-start))
    print(dict(status="prepared",figures=len(contracts),clock=clock),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--summary",required=True);p.add_argument("--with-clock",action="store_true")
    a=p.parse_args();main(a.summary,a.with_clock)
