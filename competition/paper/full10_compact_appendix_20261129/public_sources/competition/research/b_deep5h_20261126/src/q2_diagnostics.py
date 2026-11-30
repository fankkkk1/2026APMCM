"""Conditional identifiability, raw-event audit and oxygen regularization sensitivity."""
import argparse
import time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from common import (ROOT, STAGE, begin, load_heats, save, digest, quality_mask)
from feasibility import oxygen_spline


def equivalence(c,k=100.,delta=50.):
    def f(z):return 12 + .003*z + 2*np.sin(z/300)
    a=f(c-k)
    b=f((c-(k+delta))+delta)
    return a,b


def structural(out):
    start=time.perf_counter();rows=[];examples=[]
    for h in load_heats():
        c=np.maximum.accumulate(h["oxygen_m3"])
        keep=c>=c[0]+450
        for k in [0.,50.,100.,200.,400.]:
            a,b=equivalence(c[keep],k,50.)
            err=float(np.max(abs(a-b)))
            assert err < 1e-12
            rows.append(dict(heat=h["heat"],k_m3=k,delta_m3=50.,n=int(keep.sum()),
                             maximum_output_difference=err,source="actual counter; artificial response"))
        use=np.flatnonzero(keep)[::20]
        a,b=equivalence(c[use])
        examples.append(pd.DataFrame(dict(heat=h["heat"],time_s=h["time_s"][use],
            C_available_m3=c[use],response=a,translated_response=b)))
    pd.DataFrame(rows).to_csv(out/"equivalence_checks.csv",index=False)
    pd.concat(examples,ignore_index=True).to_csv(out/"equivalent_curves.csv",index=False)
    # Distinct latent values have exactly the same capped recorded observation.
    capped=[]
    for excess in [0.,1e3,1e4,1e5,1e6,1e9]:
        latent=65535+excess;observed=min(latent,65535)
        assert observed==65535
        capped.append(dict(excess=excess,latent=latent,recorded=observed))
    pd.DataFrame(capped).to_csv(out/"cap_nonidentification_examples.csv",index=False)
    # Interval-integral counterexample: triangular pulses of unbounded height,
    # decreasing support width preserve the same positive cumulative increment.
    pulses=[]
    for increment in [1.,5.,10.]:
        for height in [50.,500.,5000.]:
            width=2*increment/height
            assert width<=.5 and abs(.5*width*height-increment)<1e-12
            pulses.append(dict(interval_s=.5,increment_m3=increment,
                               height_m3_s=height,support_width_s=width,integral_m3=.5*width*height))
    pd.DataFrame(pulses).to_csv(out/"flow_nonidentification_examples.csv",index=False)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),warning="Analytic invariances and constructed examples, not measured physical delays/flows or natural cap truth"))


def event_audit(out):
    start=time.perf_counter();events=[];scan=[];windows=[]
    cutoffs={"6C02057":376.,"6C02059":717.5}
    for h in load_heats():
        t,c,y=h["time_s"],h["oxygen_m3"],h["gas"]
        bright=h["intensity"].mean(axis=1)
        caps=np.mean(h["intensity"]==65535,axis=1)
        dc=np.r_[0,np.diff(c)]
        for i in np.flatnonzero(dc>0):
            prev=dc[max(1,i-40):i];pos=prev[prev>0]
            if len(pos)<5:continue
            typical=float(np.median(pos))
            before=np.median(y[max(0,i-20):i],axis=0)
            ratio=y[i]/np.maximum(before,.05)
            fold=dc[i]/typical
            if fold>=3 or np.max(abs(y[i]-before))>=10:
                scan.append(dict(heat=h["heat"],time_s=t[i],counter_jump_m3=dc[i],
                    prior_positive_increment_median_m3=typical,jump_fold=fold,
                    co2_ratio_to_previous10s=ratio[0],co_ratio_to_previous10s=ratio[1],
                    simultaneous_large_drop=bool(fold>=3 and (ratio<.2).all())))
        if h["heat"] in cutoffs:
            cut=cutoffs[h["heat"]];i=int(np.flatnonzero(t==cut)[0])
            before=(t>=cut-10)&(t<cut);after=(t>=cut)&(t<cut+10)
            pos=dc[max(1,i-40):i];pos=pos[pos>0]
            row=dict(heat=h["heat"],time_s=cut,counter_jump_m3=dc[i],
                prior_positive_increment_median_m3=float(np.median(pos)),
                brightness_ratio_after_before=float(np.median(bright[after])/np.median(bright[before])),
                cap_fraction_before=float(np.median(caps[before])),cap_fraction_after=float(np.median(caps[after])),
                post_rows=int((t>=cut).sum()),cause="unknown; descriptive audit only")
            for j,g in enumerate(["co2","co"]):
                row[g+"_before_median"]=float(np.median(y[before,j]))
                row[g+"_after_median"]=float(np.median(y[after,j]))
            events.append(row)
            use=(t>=cut-30)&(t<=cut+30)
            windows.append(pd.DataFrame(dict(heat=h["heat"],time_s=t[use],C_m3=c[use],
                counter_increment_m3=dc[use],co2_m3_s=y[use,0],co_m3_s=y[use,1],
                brightness=bright[use],cap_fraction=caps[use])))
    pd.DataFrame(events).to_csv(out/"tail_events.csv",index=False)
    pd.DataFrame(scan).to_csv(out/"joint_change_scan.csv",index=False)
    pd.concat(windows,ignore_index=True).to_csv(out/"tail_windows.csv",index=False)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),thresholds="counterincrement>=3*past20spositiveincrementmedian and both gases<.2*past10smedian; descriptive, not repair"))


def oxygen_sensitivity(out):
    start=time.perf_counter();rows=[];curves=[];details=[]
    old=pd.read_csv(ROOT/"competition/logs/repro/b_full10_20261126/oxygen_replay_v1/diagnostics.csv")
    cutoffs={"6C02057":376.,"6C02059":717.5}
    for h in load_heats():
        t,c=h["time_s"],h["oxygen_m3"]
        pars=old.loc[old.heat==h["heat"]].iloc[0]
        for spacing_factor in [.5,1.,2.]:
            for penalty_factor in [.1,1.,10.]:
                fit=oxygen_spline(t,c,float(pars.spacing_s)*spacing_factor,float(pars.penalty)*penalty_factor)
                if fit["iterations"]>=30:raise RuntimeError("Unresolved IRLS termination")
                if np.min(fit["q"]) < -1e-10:raise AssertionError("Negative flow")
                row=dict(heat=h["heat"],spacing_factor=spacing_factor,penalty_factor=penalty_factor,
                    spacing_s=fit["spacing_s"],penalty=fit["penalty"],
                    cumulative_rmse_m3=float(np.sqrt(np.mean((fit["c"]-c)**2))),
                    flow_min=float(fit["q"].min()),flow_max=float(fit["q"].max()),
                    flow_p99=float(np.percentile(fit["q"],99)),
                    flow_total_variation=float(np.sum(abs(np.diff(fit["q"])))),
                    solver_status=fit["status"],irls_iterations=fit["iterations"])
                rows.append(row);details.append(dict(**row,objective=fit["objective_history"]))
                curves.append(pd.DataFrame(dict(heat=h["heat"],variant="raw",spacing_factor=spacing_factor,
                    penalty_factor=penalty_factor,time_s=t,C_raw=c,C_fit=fit["c"],q_fit=fit["q"])))
        if h["heat"] in cutoffs:
            i=int(np.flatnonzero(t==cutoffs[h["heat"]])[0]);dc=np.diff(c)
            prev=dc[max(0,i-41):i-1];prev=prev[prev>0]
            excess=max(0,c[i]-c[i-1]-np.median(prev))
            alternative=c.copy();alternative[i:]-=excess
            fit=oxygen_spline(t,alternative,float(pars.spacing_s),float(pars.penalty))
            if fit["iterations"]>=30:raise RuntimeError("Alternative-level IRLS termination unresolved")
            if fit["q"].min() < -1e-10:raise AssertionError("Alternative-level negative flow")
            details.append(dict(heat=h["heat"],variant="counter_excess_level_shift_sensitivity",
                subtracted_volume_m3=float(excess),assumption="Unverified instrument-level shift; not a repair or new oxygen truth",
                objective=fit["objective_history"],solver_status=fit["status"],iterations=fit["iterations"]))
            curves.append(pd.DataFrame(dict(heat=h["heat"],variant="unverified_level_shift",spacing_factor=1.,
                penalty_factor=1.,time_s=t,C_raw=alternative,C_fit=fit["c"],q_fit=fit["q"])))
        pd.DataFrame(rows).to_csv(out/"sensitivity_metrics.csv",index=False)
        save(out/"solver_details.json",details)
        print(dict(event="oxygen_sensitivity",heat=h["heat"],fits=len(rows),seconds=time.perf_counter()-start),flush=True)
    pd.concat(curves,ignore_index=True).to_csv(out/"sensitivity_curves.csv",index=False)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),fits=len(rows),truth="No instantaneous oxygen-flow ground truth"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["structural","events","oxygen"]);p.add_argument("--output",required=True)
    a=p.parse_args();out=begin(a.output,dict(mode=a.mode))
    with threadpool_limits(limits=4):
        {"structural":structural,"events":event_audit,"oxygen":oxygen_sensitivity}[a.mode](out)
