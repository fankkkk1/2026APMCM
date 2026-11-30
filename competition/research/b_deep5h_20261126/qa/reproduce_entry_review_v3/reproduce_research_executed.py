"""Audit saved evidence, or refit the fixed study in a new sibling directory.

Default: recompute saved-prediction metrics and validate frozen/source provenance.
--refit: copy only code/contracts/gate records/public sources, then rerun models.
Accepted gate copies retain their original timestamps and are explicitly inherited,
not presented as a new independent review of the replay. No package installation.
"""
import argparse
import gc
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import pandas as pd
from common import ROOT,STAGE,load_heats,save,digest

STUDIES=["structural_v1","events_v1","oxygen_sensitivity_v1","injection_v1","spectral_blocks_v1",
         "residual_v1","gating_v1","ablation_v1","feature_selection_v1","domains_v1",
         "gain_compare_v1","gain_natural_v1","physical_curvature_v1","physical_gaps_v1",
         "representation_v1","wavelength_jitter_v1","lowrank_blocks_v1","sample_clock_v1",
         "measurement_domain_v1","inherited_context_v1","clock_hgb_full_v1","time_baseline_v1"]
GATES=["M1","P1","M1_delta2","P1_delta2","M1_deltaD","P1_deltaD","P1_deltaD_runner","M1_deltaE","P1_deltaE","M1_F","P1_F"]
MEASUREMENTS={"heat","gas","target_time_s","origin_time_s","origin_C_m3","truth",
              "prediction_raw","prediction","quality_keep"}
METRICS=["rmse","mae","r2","observed_volume_m3","predicted_volume_m3","absolute_relative_volume_error"]


def key_numeric_check(actual,expected,keys,numeric,atol=1e-9):
    assert not actual.duplicated(keys).any() and not expected.duplicated(keys).any()
    merged=actual.merge(expected,on=keys,how="outer",validate="one_to_one",indicator=True,suffixes=("_new","_saved"))
    if not (merged._merge=="both").all():raise AssertionError("Score-key coverage mismatch")
    maximum={}
    for c in numeric:
        x,y=merged[c+"_new"].to_numpy(float),merged[c+"_saved"].to_numpy(float)
        if not np.allclose(x,y,atol=atol,rtol=1e-10,equal_nan=True):raise AssertionError("Metric mismatch: "+c)
        take=np.isfinite(x)&np.isfinite(y)
        maximum[c]=float(np.max(abs(x[take]-y[take]))) if take.any() else None
    return maximum


def rescore_predictions(folder,out):
    path=folder/"predictions.csv";d=pd.read_csv(path)
    for c in ["truth","prediction_raw","prediction","target_time_s","origin_time_s"]:
        if not np.isfinite(d[c]).all():raise AssertionError("Nonfinite prediction field")
    assert np.array_equal(d.prediction.to_numpy(),np.maximum(d.prediction_raw.to_numpy(),0))
    ids=[c for c in d if c not in MEASUREMENTS]
    keys=ids+["heat","gas"];rows=[]
    assert not d.duplicated(keys+["target_time_s"]).any()
    for identity,part in d.groupby(keys,dropna=False,sort=True):
        identity=dict(zip(keys,identity if isinstance(identity,tuple) else (identity,)))
        for evaluation,mask in [("full",np.ones(len(part),bool)),("quality_masked",part.quality_keep.to_numpy(bool))]:
            p=part.loc[mask].sort_values("target_time_s")
            if not len(p):continue
            y,z,t=p.truth.to_numpy(),p.prediction.to_numpy(),p.target_time_s.to_numpy()
            e=z-y;sse=float(np.dot(e,e));center=y-y.mean();sst=float(np.dot(center,center))
            dt=np.diff(t);continuous=abs(dt-.5)<1e-9
            observed=float(np.sum(.5*(y[1:]+y[:-1])*dt*continuous))
            predicted=float(np.sum(.5*(z[1:]+z[:-1])*dt*continuous))
            rows.append(dict(**identity,evaluation=evaluation,n=len(y),rmse=float(np.sqrt(sse/len(y))),
                mae=float(np.mean(abs(e))),r2=1-sse/sst if sst else np.nan,
                observed_volume_m3=observed,predicted_volume_m3=predicted,
                absolute_relative_volume_error=abs(predicted-observed)/observed if observed else np.nan))
    a=pd.DataFrame(rows);saved=pd.read_csv(folder/"per_heat_metrics.csv")
    errors=key_numeric_check(a,saved,keys+["evaluation"],METRICS+["n"])
    group=ids+["evaluation","gas"]
    macro=a.groupby(group,dropna=False,as_index=False).agg(rmse=("rmse","mean"),mae=("mae","mean"),
        r2=("r2","mean"),worst_rmse=("rmse","max"),volume_error=("absolute_relative_volume_error","mean"),
        heats=("heat","nunique"),n=("n","sum"))
    expected=pd.read_csv(folder/"macro_metrics.csv")
    macro_errors=key_numeric_check(macro,expected,group,["rmse","mae","r2","worst_rmse","volume_error","heats","n"])
    macro.to_csv(out/(folder.name+"_macro_recomputed.csv"),index=False)
    record=dict(study=folder.name,prediction_rows=len(d),per_heat_rows=len(a),macro_rows=len(macro),
                per_heat_max_errors=errors,macro_max_errors=macro_errors)
    del d,a,saved,macro,expected;gc.collect();return record


def gate_sources():
    result=[]
    for name in GATES:
        p=STAGE/"qa"/(name+".json");r=json.loads(p.read_text(encoding="utf8"))
        if r["status"]!="PASS":raise AssertionError("Required source gate did not pass: "+name)
        checks=[]
        # Accepted receipts use explicit singular/plural schemas. Do not
        # silently skip an inherited dependency or a singleton source.
        for field in ["source_snapshots", "source_snapshot", "inherited_source_snapshots",
                      "inherited_first_batch_source_snapshots", "additional_inherited_dependency_snapshots"]:
            rows=r.get(field,[])
            if isinstance(rows,dict):rows=[rows]
            if not isinstance(rows,list):raise TypeError("Invalid source binding: "+name+"/"+field)
            for row in rows:
                source=ROOT/row["path"]
                if digest(source)!=row["sha256"]:raise AssertionError("Bound source changed: "+str(source))
                checks.append(dict(field=field,**row))
        result.append(dict(gate=name,receipt_sha256=digest(p),bound_sources_checked=len(checks)))
    return result


def audit(output=None,fast=False,pending=False):
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out=STAGE/"qa"/(output or "evidence_replay_"+stamp);out.mkdir(exist_ok=False)
    start=time.perf_counter();frozen=ROOT/"competition/results/b_full10_20261126/delivery_manifest.json"
    accepted=json.loads((STAGE/"研究时钟.json").read_text(encoding="utf8"))
    for row in accepted["frozen"]:
        if digest(ROOT/row["path"])!=row["sha256"]:raise AssertionError("Frozen authority changed")
    original=json.loads(frozen.read_text(encoding="utf8"));bad=[]
    for row in original["artifacts"]:
        if not (ROOT/row["path"]).is_file() or digest(ROOT/row["path"])!=row["sha256"]:bad.append(row["path"])
    if bad:raise AssertionError("Frozen artifact drift: "+repr(bad))
    gates=gate_sources();studies=[];predictions=[]
    for name in STUDIES:
        folder=STAGE/"results"/name;run=folder/"run.json"
        if not run.exists():
            if pending and name=="clock_hgb_full_v1":continue
            raise FileNotFoundError(run)
        r=json.loads(run.read_text(encoding="utf8"))
        if r["status"]!="complete":raise AssertionError("Core study not complete: "+name)
        studies.append(dict(study=name,run_sha256=digest(run)))
        if (folder/"design.json").exists():
            design=json.loads((folder/"design.json").read_text(encoding="utf8"))
            for source in design.get("sources",[]):
                snap=folder/"executed_sources"/Path(source["path"]).name
                if digest(snap)!=source["sha256"]:raise AssertionError("Executed source snapshot changed")
        if (folder/"predictions.csv").exists() and not fast:
            predictions.append(rescore_predictions(folder,out))
    heats=load_heats();assert len(heats)==10 and sum(len(h["time_s"]) for h in heats)==13589
    newmanifest=STAGE/"research_manifest.json";newcount=0
    if newmanifest.exists():
        m=json.loads(newmanifest.read_text(encoding="utf8"))
        for row in m["artifacts"]:
            if digest(STAGE/row["path"])!=row["sha256"]:raise AssertionError("Research delivery changed: "+row["path"])
            newcount+=1
    save(out/"checks.json",dict(status="PASS_AUDIT",seconds=time.perf_counter()-start,source_sha256=digest(__file__),
        frozen_artifact_count=len(original["artifacts"]),frozen_manifest_sha256=digest(frozen),
        gates=gates,studies=studies,prediction_replays=predictions,research_manifest_artifacts=newcount,
        fast=fast,allow_pending_clock=pending,full_model_refit_performed=False,
        limits="Recomputes saved-output metrics/provenance; representative and full model runs are separately logged,not inferred from this audit"))
    print(dict(status="PASS_AUDIT",output=str(out),seconds=time.perf_counter()-start,
               prediction_rows=sum(r["prediction_rows"] for r in predictions)),flush=True)


def refit(with_figures=False,plan=False):
    jobs=[
        ["run_studies.py","signals"],["run_studies.py","predictions"],["summarize_phase1.py"],
        ["run_second.py","signals"],["run_second.py","representations"],
        ["q1_lowrank.py","evaluate","--output","lowrank_blocks_v1"],
        ["audit_sample_clock.py","--output","sample_clock_v1"],
        ["audit_measurement_domain.py","--output","measurement_domain_v1"],
        ["inherit_context.py","--output","inherited_context_v1"],
        ["clock_hgb.py","--output","clock_pilot_v1","--pilot","--budgets","state686","state_process688"],
        ["run_clock_remaining.py","evaluate","--output","clock_hgb_full_v1"],
        ["q3_time_baseline.py","evaluate","--output","time_baseline_v1"],
        ["summarize_second.py","--output","phase2_summary_v3"],
    ]
    gate_sources()
    if plan:
        print(json.dumps(dict(mode="PLAN_ONLY",jobs=jobs,with_figures=with_figures,
            note="No refit or file copying performed; full refit costs hours and writes a new sibling directory"),ensure_ascii=False,indent=2));return
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    dest=STAGE.parent/("b_deep5h_replay_"+stamp);dest.mkdir(exist_ok=False)
    for directory in ["src","qa","logs","results","figure_inputs","figures"]:(dest/directory).mkdir()
    for path in sorted((STAGE/"src").iterdir()):
        if path.suffix in [".py",".m"]:
            target=dest/"src"/path.name;shutil.copy2(path,target);assert digest(path)==digest(target)
    for name in ["题目分析报告.md","术语表格.md","第二批研究合同.md","时钟响应器增量合同.md",
                 "时钟执行补充.md","低秩缺口对照增量合同.md","时间基线补充合同.md","机理与评价口径澄清.md","研究时钟.json"]:
        shutil.copy2(STAGE/name,dest/name)
    shutil.copytree(STAGE/"sources",dest/"sources")
    for gate in GATES:shutil.copy2(STAGE/"qa"/(gate+".json"),dest/"qa"/(gate+".json"))
    save(dest/"qa/acceptance_reuse.json",dict(scope="Original fixed-source gate records inherited by byte; not a new independent acceptance",
        source_study=str(STAGE.relative_to(ROOT)),created_utc=datetime.now(timezone.utc).isoformat()))
    records=[]
    def run(command,label):
        started=time.perf_counter();log=dest/"logs"/(label+".log")
        with log.open("w",encoding="utf8") as f:r=subprocess.run(command,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
        records.append(dict(command=command,returncode=r.returncode,seconds=time.perf_counter()-started,log=str(log.relative_to(ROOT))))
        save(dest/"logs/refit_execution.json",records)
        if r.returncode:raise RuntimeError("Replay failed; prior outputs retained: "+str(log))
    for index,job in enumerate(jobs):
        run([sys.executable,"-B","-X","utf8",str(dest/"src"/job[0]),*job[1:]],f"refit_{index:02d}")
    if with_figures:
        for script,args in [("prepare_phase1_figures.py",[]),("prepare_phase2_figures.py",["--summary","phase2_summary_v3","--with-clock"])]:
            run([sys.executable,"-B","-X","utf8",str(dest/"src"/script),*args],script.removesuffix(".py"))
        paths=json.loads((ROOT/"setup_validation/environment_paths.json").read_text(encoding="utf8"))
        q=lambda p:str(p).replace("\\","/").replace("'","''")
        code=f"addpath('{q(dest/'src')}');plot_phase1('{q(ROOT)}','{q(dest)}');plot_phase2('{q(ROOT)}','{q(dest)}','controls');plot_phase2('{q(ROOT)}','{q(dest)}','clock');"
        run([paths["matlab"],"-batch",code,"-logfile",str(dest/"logs/matlab_refit.log")],"matlab_launch")
        for job in [["build_deep_report.py","--summary","phase2_summary_v3","--output","五小时深化研究报告.md"],
                    ["build_revision_notes.py","--summary","phase2_summary_v3"]]:
            run([sys.executable,"-B","-X","utf8",str(dest/"src"/job[0]),*job[1:]],job[0].removesuffix(".py"))
    print(dict(status="REFIT_NUMERICAL_RUNS_COMPLETE",output=str(dest),independent_acceptance="Not renewed for this replay"),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--refit",action="store_true");p.add_argument("--with-figures",action="store_true")
    p.add_argument("--plan",action="store_true");p.add_argument("--fast",action="store_true");p.add_argument("--allow-pending-clock",action="store_true")
    p.add_argument("--output");a=p.parse_args()
    if a.refit:refit(a.with_figures,a.plan)
    elif a.plan:raise ValueError("Use --refit --plan for a non-executing refit plan")
    else:audit(a.output,a.fast,a.allow_pending_clock)
