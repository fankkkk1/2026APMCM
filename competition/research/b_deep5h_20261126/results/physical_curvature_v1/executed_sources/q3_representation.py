"""Causal representation controls and whole-axis wavelength sensitivity.

No calibration parameter is selected on held labels or held full-heat statistics.
Source-only nested selection uses the same fixed HGB budget as the first batch.
"""
import argparse
import hashlib
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from common import (ROOT,STAGE,FROZEN,begin,save,digest,cache_data,load_heats,
                    fit_hgb,append_predictions,export_predictions)
from refinement_featurebank import external93,causal_median
from refinement_common import ema,band_weights
from q3_nested import Data,loss_by_heat

DELTAS=[-1.,-.5,0.,.5,1.]
OPTICAL=["base93","edge93","quad93","uv93","contrast6","contrast_brightness_quality11"]
FUSION=["base95","edge95","quad95","uv95","C_contrast7","C_brightness5","C_contrast_brightness_quality12","oxygen"]
ORDER={name:i for i,name in enumerate([
    "base93","quad93","edge93","uv93","contrast6","contrast_brightness_quality11",
    "base95","quad95","edge95","uv95","C_contrast7","C_brightness5",
    "C_contrast_brightness_quality12","oxygen"])}


def make93(h,variant="base93",delta=0.):
    w=h["wavelength_nm"]+delta;s=h["intensity"]
    shifted={**h,"wavelength_nm":w}
    base=external93(shifted)
    if variant=="base93":return base
    if variant=="uv93":
        region=(w>=350)&(w<=400)
        if not region.any():raise ValueError("Missing declared UV reference window")
        background=np.median(s[:,region],axis=1)
        changed=np.maximum(s-background[:,None],0)
        result=external93({**shifted,"intensity":changed})
        result[:,92]=base[:,92]
        return result
    oldedges=np.arange(350.,1007.,16.)
    oldindex=np.digitize(w,oldedges)-1
    oldboxes=causal_median(np.column_stack([s[:,oldindex==b].mean(axis=1) for b in range(41)]))
    oldbrightness=np.log(np.maximum(oldboxes.mean(axis=1),1.))
    if variant=="edge93":
        edges=np.r_[oldedges[0],oldedges[1:-1]+8,oldedges[-1]]
        index=np.digitize(w,edges)-1
        assert len(edges)==42 and np.diff(edges)[0]==24 and np.diff(edges)[-1]==8
        newboxes=np.column_stack([s[:,index==b].mean(axis=1) for b in range(41)])
    elif variant=="quad93":
        weights=np.column_stack([band_weights(w,a,b) for a,b in zip(oldedges[:-1],oldedges[1:])])
        newboxes=s@weights
    else:raise ValueError(variant)
    shape=np.log(np.maximum(causal_median(newboxes),1.))-oldbrightness[:,None]
    result=np.column_stack([ema(shape,4.),ema(shape,20.),base[:,82:]]).astype(np.float32)
    assert result.shape==base.shape and np.array_equal(result[:,82:],base[:,82:])
    if not np.isfinite(result).all():raise ValueError("Nonfinite representation")
    return result


def matrices(d,nominal):
    c=(d["C"][:,None]/1000).astype(np.float32)
    p=d["proc16"][:,[1,3]]
    banks={**nominal,"contrast6":nominal["base93"][:,82:88],
        "contrast_brightness_quality11":nominal["base93"][:,82:93],
        "oxygen":c}
    for base,fused in [("base93","base95"),("edge93","edge95"),("quad93","quad95"),("uv93","uv95")]:
        banks[fused]=np.column_stack([nominal[base],p])
    banks["C_contrast7"]=np.column_stack([c,banks["contrast6"]])
    banks["C_brightness5"]=np.column_stack([c,nominal["base93"][:,88:92]])
    banks["C_contrast_brightness_quality12"]=np.column_stack([c,banks["contrast_brightness_quality11"]])
    assert set(banks)==set(OPTICAL+FUSION)
    return banks


def cache_representations():
    source_paths=[Path(__file__).resolve(),FROZEN/"refinement_featurebank.py",FROZEN/"refinement_common.py",Path(__file__).with_name("common.py")]
    key=hashlib.sha256("".join(digest(p) for p in source_paths).encode()).hexdigest()[:12]
    path=STAGE/f"results/representations_{key}.npz";receipt=path.with_suffix(".json")
    d=cache_data()
    if path.exists():
        import json
        record=json.loads(receipt.read_text(encoding="utf8"))
        if digest(path)!=record["output_sha256"]:raise ValueError("Representation cache changed")
        for row in record["inputs"]+record["sources"]:
            if digest(ROOT/row["path"])!=row["sha256"]:raise ValueError("Representation cache provenance changed")
        with np.load(path) as z:arrays={k:z[k].copy() for k in z.files}
    else:
        pieces={};inputs=[]
        for h in load_heats():
            for name in ["base93","edge93","quad93","uv93"]:
                pieces.setdefault("nominal_"+name,[]).append(make93(h,name,0))
            for i,delta in enumerate(DELTAS):
                for name in ["base93","edge93"]:
                    pieces.setdefault(f"delta{i}_"+name,[]).append(make93(h,name,delta))
            inputs.append(dict(path=h["path"],sha256=h["sha256"]))
        arrays={k:np.concatenate(v) for k,v in pieces.items()}
        assert np.array_equal(arrays["nominal_base93"],d["x93"])
        np.savez_compressed(path,**arrays)
        save(receipt,dict(status="PASS",output_sha256=digest(path),inputs=inputs,
            sources=[dict(path=str(Path(p).relative_to(ROOT)),sha256=digest(p)) for p in source_paths],
            deltas=DELTAS,rows=len(d["t"]),base93_replayed_exact=True))
    nominal={name:arrays["nominal_"+name] for name in ["base93","edge93","quad93","uv93"]}
    jitter={delta:{name:arrays[f"delta{i}_"+name] for name in ["base93","edge93"]}
            for i,delta in enumerate(DELTAS)}
    return d,matrices(d,nominal),jitter


def representation_data(d,banks,H=0,config=None):
    data=Data(d,H,True,config)
    data.x={k:v[data.origin] for k,v in banks.items()}
    return data


def select_outer(data,held):
    S=tuple(h for h in data.groups if h!=held);train=data.mask(S)
    indices=np.flatnonzero(train);g=data.g[train]
    oof={k:np.full_like(data.y,np.nan) for k in data.x}
    fold_ledger=[]
    for fit,valid in GroupKFold(3).split(indices,groups=g):
        A=tuple(np.unique(g[fit]));V=tuple(np.unique(g[valid]));take=data.mask(V)
        assert held not in A and held not in V and not set(A)&set(V)
        for name in data.x:oof[name][take]=data.pool(A,name)[take]
        fold_ledger.append(dict(training=A,validation=V))
    selected={};choices=[]
    for budget,names in [("optical",OPTICAL),("fusion",FUSION)]:
        trials=[dict(bank=name,dimension=data.x[name].shape[1],
             loss=loss_by_heat(data.y[train],oof[name][train],g).tolist()) for name in names]
        chosen=[]
        for gas in range(2):
            best=min(r["loss"][gas] for r in trials)
            near=[r for r in trials if r["loss"][gas]<=best+1e-12]
            chosen.append(min(near,key=lambda r:(r["dimension"],ORDER[r["bank"]],r["bank"]))["bank"])
        test=data.g==held;p=np.empty((test.sum(),2))
        for gas,name in enumerate(chosen):p[:,gas]=data.pool(S,name)[test,gas]
        selected[budget]=p
        choices.append(dict(held=held,sources=S,budget=budget,selected_CO2_CO=chosen,
                            trials=trials,inner_folds=fold_ledger))
    return selected,choices


def evaluate(out):
    start=time.perf_counter();d,banks,_=cache_representations();frames=[];choices=[]
    for H in [0,20,60]:
        data=representation_data(d,banks,H)
        for held in data.groups:
            S=tuple(h for h in data.groups if h!=held);test=data.g==held
            for name in data.x:
                pred=data.pool(S,name)[test]
                append_predictions(frames,d,data.target[test],pred,origin=data.origin[test],
                    study="representation",kind="fixed",model=name,horizon_s=H)
            selections,choice=select_outer(data,held)
            for budget,pred in selections.items():
                append_predictions(frames,d,data.target[test],pred,origin=data.origin[test],
                    study="representation",kind="nested",model=budget,horizon_s=H)
            choices.extend([dict(horizon_s=H,**row) for row in choice])
            save(out/"choices.json",choices)
            print(dict(event="representation_outer",H=H,held=held,seconds=time.perf_counter()-start),flush=True)
        save(out/f"fit_ledger_H{H}.json",data.ledger)
        export_predictions(out,frames)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),optical_candidates=OPTICAL,fusion_candidates=FUSION,
         note="All fixed candidates and nested selector reported; dataset repeatedly used for development"))


def jitter_study(out):
    start=time.perf_counter();d,banks,jitter=cache_representations();frames=[];ledger=[]
    data=representation_data(d,banks,0)
    c=(d["C"][:,None]/1000).astype(np.float32)
    for held in data.groups:
        test=data.g==held;train=~test
        for name in ["base93","edge93","contrast6","C_contrast7"]:
            cases=[]
            for delta in DELTAS:
                if name in ["base93","edge93"]:x=jitter[delta][name]
                elif name=="contrast6":x=jitter[delta]["base93"][:,82:88]
                else:x=np.column_stack([c,jitter[delta]["base93"][:,82:88]])
                cases.append(x[data.origin[test]])
            p=fit_hgb(data.x[name][train],data.y[train],np.concatenate(cases))
            split=p.reshape(len(DELTAS),test.sum(),2)
            for j,delta in enumerate(DELTAS):
                append_predictions(frames,d,data.target[test],split[j],origin=data.origin[test],
                    study="test_axis_perturbation",model=name,horizon_s=0,delta_nm=delta)
            ledger.append(dict(held=held,bank=name,source_heats=list(np.unique(data.g[train])),
                training_delta_nm=0,test_deltas_nm=DELTAS,target_rows=int(test.sum()),fit_count_per_gas=1))
        print(dict(event="jitter_heat",held=held,seconds=time.perf_counter()-start),flush=True)
    export_predictions(out,frames);save(out/"fit_ledger.json",ledger)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),scope="Hypothetical test-axis error sensitivity; no actual calibration inferred"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["evaluate","jitter"]);p.add_argument("--output",required=True)
    a=p.parse_args();out=begin(a.output,dict(mode=a.mode,deltas_nm=DELTAS,optical=OPTICAL,fusion=FUSION))
    with threadpool_limits(limits=4):{"evaluate":evaluate,"jitter":jitter_study}[a.mode](out)
