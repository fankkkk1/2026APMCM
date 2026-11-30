"""Nonnegative integrated oxygen splines with a physical curvature integral.

The new penalty is dimensionless and explicitly different from coefficient D2.
No instantaneous flow truth is assumed. Hidden C values never set fit scales.
"""
import argparse
import time
import numpy as np
import pandas as pd
from scipy.interpolate import BSpline
from scipy.optimize import lsq_linear
from threadpoolctl import threadpool_limits
from common import ROOT,STAGE,load_heats,begin,save,digest
from refinement_counter import gap,safe_fit

Q_SCALE=5.
T_SCALE=10.
DELT=1.345
SPACINGS=[2.5,5.,10.,20.]
ETAS=[1e-7,1e-6,1e-5,1e-4,1e-3,1e-2]
_BASIS={}


def basis(t,spacing):
    t=np.asarray(t,dtype=float)
    key=(t.tobytes(),spacing)
    if key not in _BASIS:
        knots=np.r_[np.repeat(t[0],4),np.arange(t[0]+spacing,t[-1],spacing),np.repeat(t[-1],4)]
        n=len(knots)-4
        b=BSpline(knots,np.eye(n),3,axis=0,extrapolate=False)
        primitive=b.antiderivative()
        integ=primitive(t)-primitive(t[0])
        breaks=np.unique(knots)
        mid=(breaks[1:]+breaks[:-1])/2;half=np.diff(breaks)/2
        nodes=np.column_stack([mid-half/np.sqrt(3),mid+half/np.sqrt(3)]).reshape(-1)
        weights=np.repeat(half,2)
        rough=np.sqrt(T_SCALE**3*weights)[:,None]*b.derivative(2)(nodes)
        _BASIS[key]=dict(knots=knots,basis=b,primitive=primitive,integration=integ,
                         rough=rough,nodes=nodes,weights=weights)
    return _BASIS[key]


def physical_flow(t,c,spacing,eta,keep=None):
    t,c=np.asarray(t,float),np.asarray(c,float)
    if t.shape!=c.shape or np.any(np.diff(t)<=0) or not np.isfinite(t).all():raise ValueError("Input contract")
    keep=np.ones(len(t),bool) if keep is None else np.asarray(keep,bool)
    if keep.shape!=t.shape or not np.isfinite(c[keep]).all():raise ValueError("Retained input contract")
    if not keep[0] or not keep[-1]:raise ValueError("This declared gap protocol retains both endpoints")
    safe=np.interp(t,t[keep],c[keep])
    inc=np.diff(safe);positive=inc[inc>0]
    scale=max(float(np.median(positive)) if len(positive) else .01,.01)
    design=basis(t,spacing)
    A=Q_SCALE/scale*design["integration"][keep]
    y=(c[keep]-c[0])/scale
    R=design["rough"]
    weight=np.ones(keep.sum());last=np.inf;history=[];converged=False;solver=None
    for iteration in range(30):
        aa=np.vstack([np.sqrt(weight[:,None]/keep.sum())*A,np.sqrt(eta)*R])
        bb=np.r_[np.sqrt(weight/keep.sum())*y,np.zeros(R.shape[0])]
        solver=lsq_linear(aa,bb,bounds=(0,np.inf),method="bvls",tol=1e-8,max_iter=300)
        if not solver.success or not np.isfinite(solver.x).all():raise RuntimeError("Physical flow LS: "+str(solver.message))
        residual=A@solver.x-y;absolute=abs(residual)
        rho=np.where(absolute<=DELT,.5*residual**2,DELT*(absolute-.5*DELT))
        objective=float(rho.mean()+.5*eta*np.sum((R@solver.x)**2))
        history.append(objective)
        weight=np.minimum(1,DELT/np.maximum(absolute,1e-12))
        if np.isfinite(last) and abs(objective-last)<=1e-7*max(abs(last),1e-12):
            converged=True;break
        last=objective
    if not converged:raise RuntimeError("Physical flow IRLS exhausted 30 iterations")
    coefficients=Q_SCALE*solver.x
    func=BSpline(design["knots"],coefficients,3,extrapolate=False)
    primitive=func.antiderivative()
    q=func(t);fitted=c[0]+primitive(t)-primitive(t[0])
    if not np.isfinite(q).all() or q.min() < -1e-10 or np.min(np.diff(fitted)) < -1e-8:
        raise AssertionError("Physical flow constraint violation")
    psi=np.clip(residual,-DELT,DELT)
    gradient=A.T@psi/keep.sum()+eta*(R.T@(R@solver.x))
    projected=np.where(solver.x>1e-8,gradient,np.minimum(gradient,0))
    return dict(q=q,c=fitted,coefficients=coefficients,knots=design["knots"],
        function=func,primitive=primitive,iterations=iteration+1,status=int(solver.status),
        solver_message=str(solver.message),objective_history=history,scale_c=scale,
        roughness_dimensionless=float(np.sum((R@solver.x)**2)),
        projected_gradient_max=float(np.max(abs(projected))),
        spacing=spacing,eta=eta)


def sensitivity(out):
    start=time.perf_counter();rows=[];curves=[];details=[]
    for h in load_heats():
        t,c=h["time_s"],h["oxygen_m3"]
        for spacing in SPACINGS:
            for eta in ETAS:
                f=physical_flow(t,c,spacing,eta)
                row=dict(heat=h["heat"],spacing_s=spacing,eta=eta,
                    C_rmse_m3=float(np.sqrt(np.mean((f["c"]-c)**2))),
                    q_min=float(f["q"].min()),q_max=float(f["q"].max()),q_p99=float(np.percentile(f["q"],99)),
                    q_total_variation=float(np.sum(abs(np.diff(f["q"])))),
                    projected_gradient_max=f["projected_gradient_max"],iterations=f["iterations"],
                    roughness_dimensionless=f["roughness_dimensionless"],status=f["status"])
                rows.append(row);details.append(dict(**row,objective_history=f["objective_history"]))
                curves.append(pd.DataFrame(dict(heat=h["heat"],time_s=t,spacing_s=spacing,eta=eta,
                    C_raw=c,C_fit=f["c"],q_fit=f["q"])))
                np.savez_compressed(out/f"coeff_{h['heat']}_{spacing:g}_{eta:g}.npz",
                                    knots=f["knots"],coefficients=f["coefficients"])
        pd.DataFrame(rows).to_csv(out/"metrics.csv",index=False);save(out/"solver_details.json",details)
        print(dict(event="curvature_heat",heat=h["heat"],fits=len(rows),seconds=time.perf_counter()-start),flush=True)
    pd.concat(curves,ignore_index=True).to_csv(out/"curves.csv",index=False)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,source_sha256=digest(__file__),
        fits=len(rows),instantaneous_flow_truth=False,penalty="eta*Tscale^3/(2*Qscale^2)*integral(q_second_derivative^2)"))


def gaps(out):
    start=time.perf_counter();rows=[];choices=[]
    old=pd.read_csv(ROOT/"competition/logs/repro/b_refinement_20261126_1011/counter_nested_v1/outer_block_metrics.csv")
    for h in load_heats():
        t,c=h["time_s"],h["oxygen_m3"]
        for fraction in [.2,.4,.6,.8]:
            hidden=gap(len(t),fraction)
            for spacing in SPACINGS:
                trial=[]
                for eta in ETAS:
                    losses=[]
                    for inner_fraction in [.32,.68]:
                        inner=gap(len(t),inner_fraction)&~hidden
                        keep=~(hidden|inner)
                        f=physical_flow(t,c,spacing,eta,keep)
                        losses.append(float(np.sqrt(np.mean((f["c"][inner]-c[inner])**2))))
                    trial.append(dict(eta=eta,inner_rmse_m3=float(np.mean(losses))))
                best=min(r["inner_rmse_m3"] for r in trial)
                chosen=max((r for r in trial if r["inner_rmse_m3"]<=best+1e-12),key=lambda r:r["eta"])
                f=physical_flow(t,c,spacing,chosen["eta"],~hidden)
                choices.append(dict(heat=h["heat"],outer_fraction=fraction,spacing_s=spacing,
                    selected_eta=chosen["eta"],trials=trial,hidden_rows=np.flatnonzero(hidden)))
                rows.append(dict(heat=h["heat"],outer_fraction=fraction,model="physical_curvature",
                    spacing_s=spacing,eta=chosen["eta"],rmse_m3=float(np.sqrt(np.mean((f["c"][hidden]-c[hidden])**2))),
                    q_max=float(f["q"].max()),iterations=f["iterations"],projected_gradient_max=f["projected_gradient_max"]))
            pars=old.loc[(old.heat==h["heat"])&(old.model=="positive_integrated")&
                         np.isclose(old.outer_fraction,fraction,atol=1e-12,rtol=0)].iloc[0]
            f=safe_fit(h,~hidden,float(pars.chosen_spacing_s),float(pars.chosen_penalty))
            lin=np.interp(t,t[~hidden],c[~hidden])
            assert abs(np.sqrt(np.mean((f["c"][hidden]-c[hidden])**2))-pars.rmse_m3)<1e-8
            for model,pred in [("old_integrated_prior_nested_choice",f["c"]),("linear",lin)]:
                rows.append(dict(heat=h["heat"],outer_fraction=fraction,model=model,spacing_s=np.nan,eta=np.nan,
                    rmse_m3=float(np.sqrt(np.mean((pred[hidden]-c[hidden])**2)))))
        pd.DataFrame(rows).to_csv(out/"gap_metrics.csv",index=False);save(out/"choices.json",choices)
        print(dict(event="curvature_gaps",heat=h["heat"],seconds=time.perf_counter()-start),flush=True)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),note="C gap error only; old choices were already nested within these identical held gaps and verified oxygen inputs. Candidate budgets differ: new24, old9."))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["sensitivity","gaps"]);p.add_argument("--output",required=True)
    a=p.parse_args();out=begin(a.output,dict(mode=a.mode,spacing_s=SPACINGS,eta=ETAS,Qscale=Q_SCALE,Tscale=T_SCALE))
    with threadpool_limits(limits=4):{"sensitivity":sensitivity,"gaps":gaps}[a.mode](out)
