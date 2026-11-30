"""Fixed information ablations, group-only selection and prefix/grid-domain transfer."""
import argparse
import time
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from common import (begin,cache_data,feature_sets,paired,fit_hgb,append_predictions,
                    export_predictions,save,digest)
from q3_nested import Data,loss_by_heat

CANDIDATES={
    "process":["oxygen","process2","process16"],
    "optical":["optical93","shape82","brightness4","contrasts6","shape_brightness86","optical_no_caps92"],
    "fusion":["fusion95","fusion_shape84","fusion_brightness6"],
}


def fixed(out):
    start=time.perf_counter();d=cache_data();banks=feature_sets(d);frames=[];ledger=[]
    for protocol,H,common_support in [("full_H0",0,False),("common_H0",0,True),("common_H20",20,True),("common_H60",60,True)]:
        origin,target=paired(d,H,common_support);g=d["g"][target]
        for name,x in banks.items():
            xx=x[origin]
            for held in np.unique(g):
                test=g==held;train=~test
                pred=fit_hgb(xx[train],d["y"][target[train]],xx[test])
                append_predictions(frames,d,target[test],pred,origin=origin[test],
                    study="fixed_ablation",protocol=protocol,model=name,horizon_s=H)
                ledger.append(dict(protocol=protocol,bank=name,outer_held=held,
                    source_heats=list(np.unique(g[train])),training_rows=int(train.sum()),test_rows=int(test.sum())))
            print(dict(event="ablation",protocol=protocol,bank=name,seconds=time.perf_counter()-start),flush=True)
        save(out/"fit_ledger.json",ledger)
        # Save complete protocols as checkpoints without claiming later protocols done.
        export_predictions(out,frames)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),fits=len(ledger)*2,
         interpretation="All fixed candidates reported. They are developmental diagnostics, not outer-score-based final selection."))


def nested(out,horizons):
    start=time.perf_counter();d=cache_data();frames=[];choices=[]
    for H in horizons:
        data=Data(d,H,True)
        for held in data.groups:
            S=tuple(h for h in data.groups if h!=held);train=data.mask(S)
            ix=np.flatnonzero(train);gt=data.g[train]
            folds=list(GroupKFold(3).split(ix,groups=gt))
            oof={name:np.full_like(data.y,np.nan) for names in CANDIDATES.values() for name in names}
            fold_ledger=[]
            for tr,va in folds:
                A=tuple(np.unique(gt[tr]));V=tuple(np.unique(gt[va]));valid=data.mask(V)
                assert held not in A and held not in V and not set(A)&set(V)
                for name in oof:oof[name][valid]=data.pool(A,name)[valid]
                fold_ledger.append(dict(training_heats=A,validation_heats=V))
            for budget,names in CANDIDATES.items():
                trials=[dict(bank=name,dimension=data.x[name].shape[1],
                        loss=loss_by_heat(data.y[train],oof[name][train],gt).tolist()) for name in names]
                losses=np.array([r["loss"] for r in trials]);chosen=[]
                for j in range(2):
                    best=np.min(losses[:,j]);near=[r for r in trials if r["loss"][j]<=best+1e-12]
                    chosen.append(min(near,key=lambda r:(r["dimension"],r["bank"]))["bank"])
                test=data.g==held;pred=np.empty((test.sum(),2))
                for j,name in enumerate(chosen):pred[:,j]=data.pool(S,name)[test,j]
                append_predictions(frames,d,data.target[test],pred,origin=data.origin[test],
                    study="nested_feature_selection",protocol="common",model=budget,horizon_s=H)
                choices.append(dict(horizon_s=H,held=held,sources=S,budget=budget,
                                    selected_CO2_CO=chosen,trials=trials,inner_folds=fold_ledger))
            save(out/"choices.json",choices)
            print(dict(event="nested_features",H=H,held=held,seconds=time.perf_counter()-start),flush=True)
        save(out/f"fit_ledger_H{H:g}.json",data.ledger)
        export_predictions(out,frames)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),horizons=horizons,candidates=CANDIDATES,
        metric="Inner equal-heat RMSE, separately per gas; near ties prefer fewer features/name"))


def cross_domain(out):
    start=time.perf_counter();d=cache_data();frames=[];ledger=[]
    for H in [0,20,60]:
        origin,target=paired(d,H,True);g=d["g"][target]
        for source,target_prefix in [("6B","6C"),("6C","6B")]:
            train=np.char.startswith(g,source);test=np.char.startswith(g,target_prefix)
            assert not np.any(train&test)
            for name in ["oxygen","process2","process16","optical93","fusion95"]:
                x=feature_sets(d)[name][origin]
                pred=fit_hgb(x[train],d["y"][target[train]],x[test])
                append_predictions(frames,d,target[test],pred,origin=origin[test],
                    study="grid_prefix_domain_transfer",protocol=source+"_to_"+target_prefix,
                    model=name,horizon_s=H)
                ledger.append(dict(horizon_s=H,source_domain=source,target_domain=target_prefix,
                    bank=name,source_heats=list(np.unique(g[train])),target_heats=list(np.unique(g[test])),
                    training_rows=int(train.sum()),test_rows=int(test.sum())))
            print(dict(event="cross_domain",H=H,source=source,seconds=time.perf_counter()-start),flush=True)
    export_predictions(out,frames);save(out/"fit_ledger.json",ledger)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),fits=len(ledger)*2,
         caveat="Two observed native-grid/heat-prefix groups; hardware identity and cause unverified. No target-domain calibration."))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["fixed","nested","domains"]);p.add_argument("--output",required=True)
    p.add_argument("--horizons",nargs="+",type=float,default=[0,20,60]);a=p.parse_args()
    out=begin(a.output,dict(mode=a.mode,candidates=CANDIDATES,horizons=a.horizons))
    with threadpool_limits(limits=4):
        if a.mode=="fixed":fixed(out)
        elif a.mode=="nested":nested(out,a.horizons)
        else:cross_domain(out)
