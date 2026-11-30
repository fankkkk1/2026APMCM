"""Same 24 clocks / instantaneous source state, fixed nonlinear response map.

Clock alignment uses oxygen. This is not a completely oxygen-free optical model.
The decision time is the receiving time v, never the interpolated source time u.
"""
import argparse
import json
import time
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits
from common import (ROOT,STAGE,load_heats,cache_data,begin,save,digest,fit_hgb,
                    append_predictions,export_predictions)
from refinement_clock import CANDIDATES
from refinement_common import process_state
from transport_clock_study import assemble,source_time,optical_state,sample_available_state,generalized_inverse


class ClockData:
    def __init__(self,heats=None,candidates=None,config=None):
        self.heats=load_heats() if heats is None else heats
        self.candidates=CANDIDATES if candidates is None else candidates
        self.config=config or {}
        self.changed_counter_rows={}
        safe=[]
        for h in self.heats:
            c=np.maximum.accumulate(h["oxygen_m3"])
            self.changed_counter_rows[h["heat"]]=int(np.sum(c!=h["oxygen_m3"]))
            safe.append({**h,"oxygen_m3":c})
        self.all_x,self.y,self.g,self.v,self.us,self.support=assemble(safe,self.candidates)
        self.groups=tuple(np.unique(self.g))
        proc=[]
        for h in self.heats:
            v=self.v[self.g==h["heat"]];ix=np.searchsorted(h["time_s"],v)
            assert np.array_equal(h["time_s"][ix],v)
            proc.append(process_state(h)[ix][:,[1,3]])
        self.proc=np.concatenate(proc)
        self.raw=cache_data()
        lookup={(str(h),float(t)):i for i,(h,t) in enumerate(zip(self.raw["g"],self.raw["t"]))}
        self.target=np.array([lookup[str(h),float(v)] for h,v in zip(self.g,self.v)])
        assert np.array_equal(self.raw["y"][self.target],self.y)
        self.ledger=[]
        assert all(x.shape[1]==686 for x in self.all_x.values())

    def x(self,candidate,budget):
        x=self.all_x[candidate]
        return x if budget=="state686" else np.column_stack([x,self.proc])

    def select(self,held,budget):
        train=self.g!=held;test=~train
        if len(np.unique(self.g[train]))<3:raise ValueError("Three inner groups required")
        yg,gg=self.y[train],self.g[train]
        folds=list(GroupKFold(3).split(yg,groups=gg));trials=[]
        for candidate in self.candidates:
            xt=self.x(candidate,budget)[train];losses=[];fold_ledger=[]
            for fit,valid in folds:
                p=fit_hgb(xt[fit],yg[fit],xt[valid],config=self.config)
                scale=np.maximum(yg[fit].std(axis=0,ddof=1),.01)
                for h in np.unique(gg[valid]):
                    m=gg[valid]==h
                    losses.append(float(np.mean(abs(np.maximum(p[m],0)-yg[valid][m])/scale)))
                fold_ledger.append(dict(training_heats=list(np.unique(gg[fit])),validation_heats=list(np.unique(gg[valid])),scale=scale))
            trials.append(dict(tau0_s=candidate[0],k_m3=candidate[1],loss=float(np.mean(losses))))
        minimum=min(r["loss"] for r in trials)
        chosen=min((r for r in trials if r["loss"]<=minimum+1e-12),key=lambda r:(r["tau0_s"],r["k_m3"]))
        near=[r for r in trials if r["loss"]<=1.05*minimum]
        candidate=(chosen["tau0_s"],chosen["k_m3"])
        x=self.x(candidate,budget)
        pred=fit_hgb(x[train],self.y[train],x[test],config=self.config)
        ledger=dict(held=held,budget=budget,source_heats=list(np.unique(self.g[train])),
            selected=chosen,minimum_loss=minimum,near_optimal=near,trials=trials,inner_folds=fold_ledger,
            decision_time="receiver v; source brackets must be available by v",features=x.shape[1])
        self.ledger.append(ledger)
        return pred,ledger


def evaluate(out,budgets,pilot=False):
    start=time.perf_counter();data=ClockData();frames=[];choices=[];timing=[]
    parent=pd.read_csv(ROOT/"competition/logs/repro/b_full10_20261126/clock_expanded_v2/oof_predictions.csv")
    parent=parent[parent.model=="zero_clock"].sort_values(["heat","receipt_time_s"])
    actual=pd.DataFrame(dict(heat=data.g,receipt_time_s=data.v,co2_true=data.y[:,0],co_true=data.y[:,1])).sort_values(["heat","receipt_time_s"])
    assert len(actual)==10785
    assert np.array_equal(parent[["heat","receipt_time_s"]].to_numpy(),actual[["heat","receipt_time_s"]].to_numpy())
    assert np.allclose(parent[["co2_true","co_true"]],actual[["co2_true","co_true"]],atol=1e-12,rtol=0)
    save(out/"support.json",dict(status="PASS",rows=len(data.y),same_keys_as_parent=True,
         counter_envelope_changes=data.changed_counter_rows,support=data.support,
         dimensions=[686,688],candidates=data.candidates))
    helds=data.groups[:1] if pilot else data.groups
    for held in helds:
        test=data.g==held;train=~test
        for budget in budgets:
            begin_time=time.perf_counter()
            p,choice=data.select(held,budget)
            choices.append(choice)
            timing.append(dict(held=held,budget=budget,seconds=time.perf_counter()-begin_time,
                inner_scalar_fits=len(data.candidates)*3*2,outer_scalar_fits=2))
            append_predictions(frames,data.raw,data.target[test],p,
                 study="same_input_clock_HGB",model=budget,horizon_s=0)
            save(out/"choices.json",choices);save(out/"timing.json",timing)
            print(dict(event="clock_outer",held=held,budget=budget,seconds=timing[-1]["seconds"],
                       selected=choice["selected"],near=len(choice["near_optimal"])),flush=True)
        p=fit_hgb(data.proc[train,:1],data.y[train],data.proc[test,:1],config=data.config)
        append_predictions(frames,data.raw,data.target[test],p,
             study="same_input_clock_HGB",model="oxygen_same_support",horizon_s=0)
        export_predictions(out,frames)
    save(out/"fit_ledger.json",data.ledger)
    save(out/"run.json",dict(status="pilot_complete" if pilot else "complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),budgets=budgets,outer_heats=list(helds),
         expected_full_heats=10,scope="Timing pilot only, not another independent replicate" if pilot else "Developmental nonlinear clock calibration; not identified physical transport"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--pilot",action="store_true")
    p.add_argument("--budgets",nargs="+",choices=["state686","state_process688"],default=["state686"])
    a=p.parse_args();out=begin(a.output,dict(candidates=CANDIDATES,budgets=a.budgets,pilot=a.pilot))
    with threadpool_limits(limits=4):evaluate(out,a.budgets,a.pilot)
