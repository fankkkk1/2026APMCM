"""Reuse the bound timing-pilot fold, then run remaining matched clock folds.

Only execution orchestration and a fixed same-state zero-clock control are added.
The reviewed ClockData.select implementation remains unchanged.
"""
import argparse
import json
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from common import ROOT,STAGE,begin,save,digest,load_heats,fit_hgb,append_predictions,export_predictions
from clock_hgb import ClockData


def controls(data,held,budget):
    test=data.g==held;train=~test
    baseline=fit_hgb(data.proc[train,:1],data.y[train],data.proc[test,:1],config=data.config)
    x=data.x((0.,0.),budget)
    zero=fit_hgb(x[train],data.y[train],x[test],config=data.config)
    return baseline,zero


def pilot_sources(pilot):
    run=json.loads((pilot/"run.json").read_text(encoding="utf8"))
    design=json.loads((pilot/"design.json").read_text(encoding="utf8"))
    if run["status"]!="pilot_complete" or len(run["outer_heats"])!=1:
        raise ValueError("Only a completed one-fold pilot may be reused")
    if run["source_sha256"]!=digest(STAGE/"src/clock_hgb.py"):
        raise ValueError("Pilot run/source binding changed")
    for filename in ["clock_hgb.py","common.py"]:
        bound=[r for r in design["sources"] if r["path"].replace("\\","/").endswith("/src/"+filename)]
        if len(bound)!=1 or digest(STAGE/"src"/filename)!=bound[0]["sha256"]:
            raise ValueError("Pilot implementation drift: "+filename)
        if digest(pilot/"executed_sources"/filename)!=bound[0]["sha256"]:
            raise ValueError("Pilot executed-source snapshot drift: "+filename)
    return run


def validate_pilot_rows(data,pred,budget,held):
    expected=set(zip(data.g[data.g==held].astype(str),data.v[data.g==held]))
    if set(pred.model)!={budget,"oxygen_same_support"} or set(pred.gas)!={"CO2","CO"}:
        raise ValueError("Unexpected pilot gas/model set")
    if len(pred)!=4*len(expected):raise ValueError("Unexpected pilot row count")
    numeric=["target_time_s","origin_time_s","origin_C_m3","horizon_s","truth","prediction_raw","prediction"]
    if not np.isfinite(pred[numeric].to_numpy(float)).all():raise ValueError("Nonfinite pilot field")
    if not (pred.horizon_s==0).all() or not np.array_equal(pred.origin_time_s,pred.target_time_s):
        raise ValueError("Pilot is not H0 at the receiver decision time")
    if set(pred.study)!={"same_input_clock_HGB"}:raise ValueError("Unexpected pilot study")
    if not np.array_equal(pred.prediction.to_numpy(),np.maximum(pred.prediction_raw.to_numpy(),0)):
        raise ValueError("Pilot output projection mismatch")
    rawlookup={(str(h),float(v)):int(i) for h,v,i in zip(data.g,data.v,data.target)}
    for model in [budget,"oxygen_same_support"]:
        for j,gas in enumerate(["CO2","CO"]):
            z=pred[(pred.model==model)&(pred.gas==gas)]
            keys=list(zip(z.heat.astype(str),z.target_time_s))
            if len(keys)!=len(expected) or len(set(keys))!=len(keys) or set(keys)!=expected:
                raise ValueError("Pilot fold/target/model coverage mismatch")
            truth={(str(h),float(v)):y for h,v,y in zip(data.g,data.v,data.y[:,j])}
            if not np.array_equal(z.truth.to_numpy(),np.array([truth[k] for k in keys])):
                raise ValueError("Pilot truth mismatch")
            original=np.array([rawlookup[k] for k in keys])
            if not np.array_equal(z.origin_C_m3.to_numpy(),data.raw["C"][original]):
                raise ValueError("Pilot origin oxygen mismatch")
            if not np.array_equal(z.quality_keep.to_numpy(),data.raw["keep"][original]):
                raise ValueError("Pilot declared-quality scenario mismatch")
    return True


def minimal(out):
    start=time.perf_counter();heats=[]
    for h in load_heats():
        if h["attachment"] not in [1,2,5,7]:continue
        n=len(h["time_s"])
        heats.append({k:v[:600].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==n else v for k,v in h.items()})
    config=dict(max_iter=20,max_leaf_nodes=3,min_samples_leaf=20)
    data=ClockData(heats,[(0.,0.),(10.,100.),(30.,400.)],config)
    held=data.groups[0];test=data.g==held;frames=[]
    p,choice=data.select(held,"state686")
    append_predictions(frames,data.raw,data.target[test],p,study="same_input_clock_HGB",model="state686",horizon_s=0)
    b,z=controls(data,held,"state686")
    append_predictions(frames,data.raw,data.target[test],b,study="same_input_clock_HGB",model="oxygen_same_support",horizon_s=0)
    table=pd.concat(frames,ignore_index=True)
    assert validate_pilot_rows(data,table,"state686",held)
    bad=table.iloc[:-1].copy()
    try:validate_pilot_rows(data,bad,"state686",held)
    except ValueError:pass
    else:raise AssertionError("Missing pilot row did not fail")
    for field,value in [("prediction_raw",np.nan),("prediction",-1.),("quality_keep",False),
                        ("origin_time_s",-999.),("origin_C_m3",-999.),("horizon_s",1.)]:
        altered=table.copy();altered.loc[altered.index[0],field]=value
        try:validate_pilot_rows(data,altered,"state686",held)
        except ValueError:pass
        else:raise AssertionError("Invalid pilot field did not fail: "+field)
    p2=fit_hgb(data.x((0.,0.),"state686")[~test],data.y[~test],data.x((0.,0.),"state686")[test],config=config)
    assert np.array_equal(z,p2)
    data.y[test]=-1e8;b2,z2=controls(data,held,"state686")
    assert np.array_equal(b,b2) and np.array_equal(z,z2)
    save(out/"checks.json",dict(status="PASS",seconds=time.perf_counter()-start,source_sha256=digest(__file__),
        valid_mock_pilot_coverage=True,missing_pilot_row_rejected=True,held_label_control_mutation_error=0,
        zero_control_direct_refit_error=0,scope="Four real prefixes and small HGB; not the full pilot source-reuse gate"))
    print(dict(status="PASS",seconds=time.perf_counter()-start),flush=True)


def evaluate(out,pilot_name,budget):
    start=time.perf_counter();pilot=STAGE/"results"/pilot_name
    pilotrun=pilot_sources(pilot);data=ClockData();first=data.groups[0]
    if pilotrun["outer_heats"]!=[first] or budget not in pilotrun["budgets"]:
        raise ValueError("Pilot first-fold/input budget mismatch")
    support=json.loads((pilot/"support.json").read_text(encoding="utf8"))
    if len(data.y)!=10785 or support["rows"]!=len(data.y) or support["counter_envelope_changes"]!=data.changed_counter_rows:
        raise ValueError("Pilot receiving support changed")
    old=pd.read_csv(pilot/"predictions.csv",float_precision="round_trip")
    retained=old[old.model.isin([budget,"oxygen_same_support"])].copy()
    validate_pilot_rows(data,retained,budget,first)
    frames=[retained]
    choices=[r for r in json.loads((pilot/"choices.json").read_text(encoding="utf8")) if r["budget"]==budget]
    timing=[r for r in json.loads((pilot/"timing.json").read_text(encoding="utf8")) if r["budget"]==budget]
    control_ledger=[]
    if len(choices)!=1 or choices[0]["held"]!=first:raise ValueError("Pilot-choice coverage mismatch")
    # Fixed zero-clock control is evaluated on all ten folds, including pilot.
    for held in data.groups:
        clock=time.perf_counter();test=data.g==held
        if held!=first:
            p,choice=data.select(held,budget);choices.append(choice)
            append_predictions(frames,data.raw,data.target[test],p,study="same_input_clock_HGB",model=budget,horizon_s=0)
        b,z=controls(data,held,budget)
        control_ledger.append(dict(held=held,training_heats=list(np.unique(data.g[~test])),
            training_rows=int((~test).sum()),test_rows=int(test.sum()),
            zero_candidate=[0.,0.],zero_features=int(data.x((0.,0.),budget).shape[1]),
            oxygen_features=1,configuration=data.config,receiving_support="same complete candidate intersection"))
        if held!=first:
            append_predictions(frames,data.raw,data.target[test],b,study="same_input_clock_HGB",model="oxygen_same_support",horizon_s=0)
        else:
            # The one extra oxygen refit verifies pilot-reuse agreement, not a replicate.
            reference=retained[retained.model=="oxygen_same_support"]
            for j,gas in enumerate(["CO2","CO"]):
                a=reference[reference.gas==gas].sort_values("target_time_s").prediction_raw.to_numpy()
                if not np.allclose(a,b[:,j],atol=1e-12,rtol=0):raise AssertionError("Pilot oxygen reuse drift")
        append_predictions(frames,data.raw,data.target[test],z,study="same_input_clock_HGB",model="zero_"+budget,horizon_s=0)
        timing.append(dict(held=held,budget=budget,seconds=time.perf_counter()-clock,
            reused_selected_clock=(held==first),zero_clock_control=True))
        save(out/"choices.json",choices);save(out/"timing.json",timing);save(out/"control_ledger.json",control_ledger)
        export_predictions(out,frames)
        print(dict(event="clock_full_outer",held=held,budget=budget,seconds=time.perf_counter()-clock,
                   completed_folds=len(choices),elapsed=time.perf_counter()-start),flush=True)
    assert sorted(r["held"] for r in choices)==sorted(data.groups)
    save(out/"fit_ledger.json",choices)
    inherited=[dict(path=str(p.relative_to(ROOT)),sha256=digest(p)) for p in sorted(pilot.glob("*.json"))]
    inherited.append(dict(path=str((pilot/"predictions.csv").relative_to(ROOT)),sha256=digest(pilot/"predictions.csv")))
    save(out/"support.json",support)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),clock_source_sha256=digest(STAGE/"src/clock_hgb.py"),
        inputs=inherited,budgets=[budget],outer_heats=list(data.groups),reused_first_fold=True,
        note="Pilot is the first official fold and counted once; fixed zero clock is a control, not a tuned physical delay"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["minimal","evaluate"]);p.add_argument("--output",required=True)
    p.add_argument("--pilot-input",default="clock_pilot_v1");p.add_argument("--budget",choices=["state686"],default="state686")
    a=p.parse_args();out=begin(a.output,dict(mode=a.mode,pilot=a.pilot_input,budget=a.budget))
    with threadpool_limits(limits=4):
        minimal(out) if a.mode=="minimal" else evaluate(out,a.pilot_input,a.budget)
