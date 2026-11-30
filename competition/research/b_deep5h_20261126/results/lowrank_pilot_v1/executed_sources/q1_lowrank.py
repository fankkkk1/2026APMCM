"""Matched recorded-domain SVD projection plus linear-factor interpolation.

Projection dimension is not a rank guarantee for the completed matrix: observed
nodes are retained exactly, and only hidden predictions are clipped to the ADC
range. This routine does not infer natural saturated peak heights.
"""
import argparse
import time
import numpy as np
import pandas as pd
from scipy.linalg import svd
from threadpoolctl import threadpool_limits
from common import ROOT,STAGE,begin,save,digest
from q1_stress import interpolate_gap

RANKS=[2,4,8,16]


def svd_predictions(coord,z,hidden,ranks=RANKS):
    coord=np.asarray(coord,float);z=np.asarray(z,float);hidden=np.asarray(hidden,bool)
    observed=np.flatnonzero(~hidden);missing=np.flatnonzero(hidden)
    if z.shape[0]!=len(coord) or hidden.shape!=coord.shape or np.any(np.diff(coord)<=0):
        raise ValueError("Axis/shape contract violated")
    if not len(missing) or len(observed)<max(ranks) or z.shape[1]<max(ranks):
        raise ValueError("Insufficient retained support for declared ranks")
    if coord[missing].min()<coord[observed].min() or coord[missing].max()>coord[observed].max():
        raise ValueError("No extrapolation outside retained coordinates")
    # Hidden rows are deliberately not passed to LAPACK or any scale statistic.
    u,s,vt=svd(z[observed],full_matrices=False,check_finite=True,lapack_driver="gesdd")
    scores=u[:,:max(ranks)]*s[None,:max(ranks)]
    interpolated=np.column_stack([np.interp(coord[missing],coord[observed],scores[:,j]) for j in range(max(ranks))])
    original_linear=np.column_stack([np.interp(coord[missing],coord[observed],z[observed,j]) for j in range(z.shape[1])])
    result={};checks={}
    for rank in ranks:
        raw=interpolated[:,:rank]@vt[:rank]
        projected=(original_linear@vt[:rank].T)@vt[:rank]
        difference=float(np.max(abs(raw-projected)))
        if not np.allclose(raw,projected,atol=1e-7,rtol=1e-11):
            raise AssertionError("Projection/interpolation identity failed")
        result[rank]=np.clip(raw,0,65535)
        checks[rank]=dict(max_projection_identity_error=difference,
            below_zero_before_clip=int((raw<0).sum()),above_adc_before_clip=int((raw>65535).sum()))
    return result,checks


def inner_blocks(hidden,size):
    n=len(hidden);half=size//2
    if size%2!=1:raise ValueError("Odd block lengths required")
    used=np.asarray(hidden,bool).copy();blocks=[]
    for fraction in [.25,.75]:
        valid=[]
        for center in range(half+1,n-half-1):
            lo,hi=center-half,center+half+1
            if not used[lo-1:hi+1].any():valid.append(center)
        if not valid:raise ValueError("Two legal inner blocks unavailable")
        center=min(valid,key=lambda v:(abs(v-fraction*(n-1)),v))
        block=np.zeros(n,bool);block[center-half:center+half+1]=True
        blocks.append(block);used|=block
    return blocks


def choose_rank(coord,z,outer,size,ranks=RANKS):
    profiles={r:[] for r in ranks};blocks=inner_blocks(outer,size)
    for block in blocks:
        keep=~(outer|block)
        if np.any(keep&outer) or np.any(keep&block):raise AssertionError("Hidden training leakage")
        pred,_=svd_predictions(coord,z,~keep,ranks)
        where=np.searchsorted(np.flatnonzero(~keep),np.flatnonzero(block))
        target=z[block];denom=float(np.linalg.norm(target))
        if not np.isfinite(denom) or denom==0:raise ValueError("Invalid predeclared inner loss denominator")
        for r in ranks:profiles[r].append(float(np.linalg.norm(pred[r][where]-target)/denom))
    losses={r:float(np.mean(v)) for r,v in profiles.items()}
    best=min(losses.values());selected=min(r for r in ranks if losses[r]<=best+1e-12)
    return selected,dict(selected_rank=selected,loss_by_rank=losses,inner_losses_by_rank=profiles,
                         inner_indices=[np.flatnonzero(v) for v in blocks])


def cases(raw,t,w):
    for size in [1,3,11]:
        mask=np.zeros(len(t),bool);mask[68-size//2:69+size//2]=True
        yield "time",size,68,t,mask,raw,0
    for wave in [450,589,767,770,900]:
        center=int(np.argmin(abs(w-wave)))
        for size in [3,9,25]:
            mask=np.zeros(len(w),bool);mask[center-size//2:center+size//2+1]=True
            yield "wavelength",size,wave,w,mask,raw.T,1


def score(pred,target):
    out=[]
    for scoring,take in [("all",np.ones(target.shape,bool)),("uncapped",target!=65535)]:
        p,y=pred[take],target[take];denom=float(np.linalg.norm(y))
        out.append(dict(scoring=scoring,n=len(y),rmse=float(np.sqrt(np.mean((p-y)**2))) if len(y) else np.nan,
            relative_l2=float(np.linalg.norm(p-y)/denom) if len(y) and denom>0 else np.nan))
    return out


def minimal(out):
    start=time.perf_counter()
    t=np.arange(81,dtype=float);loadings=np.column_stack([np.ones(24),np.linspace(.2,2.,24)])
    factors=np.column_stack([2+.1*t,5-.02*t]);z=factors@loadings.T
    hidden=np.zeros(len(t),bool);hidden[38:43]=True
    pred,check=svd_predictions(t,z,hidden,[2])
    synthetic_error=float(np.max(abs(pred[2]-z[hidden])))
    assert synthetic_error<1e-10
    fixed,ledger=choose_rank(t,z,hidden,5,[2,4,8,16])
    changed=z.copy();changed[hidden]=np.nan
    fixed2,ledger2=choose_rank(t,changed,hidden,5,[2,4,8,16])
    assert fixed==fixed2 and ledger["loss_by_rank"]==ledger2["loss_by_rank"]
    p2,_=svd_predictions(t,changed,hidden,[2]);assert np.array_equal(pred[2],p2[2])
    # An inner target may affect its validation loss, never the fit prediction.
    for block in inner_blocks(hidden,5):
        pp,_=svd_predictions(t,z,hidden|block,[2]);alt=z.copy();alt[hidden|block]=-1e12
        qq,_=svd_predictions(t,alt,hidden|block,[2]);assert np.array_equal(pp[2],qq[2])
    path=sorted((STAGE/"results/injection_v1").glob("cases_*.npz"))[0]
    rows=[];old=pd.read_csv(STAGE/"results/spectral_blocks_v1/block_metrics.csv")
    with np.load(path) as data:
        raw=data["reference"];tt=data["time_s"];w=data["wavelength_nm"]
    allcases=list(cases(raw,tt,w))
    for axis,size,location,coord,h,z,dim in [allcases[0],allcases[10],allcases[-1]]:
        selected,led=choose_rank(coord,z,h,size);pr,ch=svd_predictions(coord,z,h)
        changed=z.copy();changed[h]=np.nan
        selected2,led2=choose_rank(coord,changed,h,size);qr,_=svd_predictions(coord,changed,h)
        assert selected==selected2 and led["loss_by_rank"]==led2["loss_by_rank"]
        assert all(np.array_equal(pr[r],qr[r]) for r in RANKS)
        filled=z.copy();filled[h]=pr[selected]
        assert np.array_equal(filled[~h],z[~h])
        for method in ["linear","PCHIP"]:
            baseline=interpolate_gap(coord,raw,h,dim,method)
            if dim==1:baseline=baseline.T
            for scored in score(baseline,z[h]):
                match=old[(old.heat=="6B03205")&(old.window==0)&(old.axis==axis)&(old["size"]==size)&
                          (old.location==location)&(old.method==method)&(old.scoring==scored["scoring"])]
                assert len(match)==1 and int(match.iloc[0].n)==scored["n"]
                for value in ["rmse","relative_l2"]:
                    assert np.isclose(match.iloc[0][value],scored[value],atol=1e-9,rtol=1e-11)
        rows.append(dict(axis=axis,size=size,location=location,selection=led,identity=ch))
    save(out/"checks.json",dict(status="PASS",seconds=time.perf_counter()-start,
        synthetic_rank2_linear_factor_error=synthetic_error,
        hidden_value_mutation_invariant=True,inner_prediction_mutation_invariant=True,
        real_cases=rows,source_sha256=digest(__file__)))
    print(dict(status="PASS",seconds=time.perf_counter()-start),flush=True)


def evaluate(out,pilot=False):
    start=time.perf_counter();paths=sorted((STAGE/"results/injection_v1").glob("cases_*.npz"))
    oldpath=STAGE/"results/spectral_blocks_v1/block_metrics.csv";old=pd.read_csv(oldpath)
    sources=[dict(path=str(oldpath.relative_to(ROOT)),sha256=digest(oldpath))]
    rows=[];choices=[];identity_max=0
    for path in paths[:1] if pilot else paths:
        stamp=time.perf_counter();sources.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path)))
        heat=path.stem.split("_")[1];window=int(path.stem.rsplit("w",1)[1]);arrays={}
        with np.load(path) as data:raw=data["reference"];t=data["time_s"];w=data["wavelength_nm"]
        for case_no,(axis,size,location,coord,h,z,dim) in enumerate(cases(raw,t,w)):
            selected,choice=choose_rank(coord,z,h,size)
            prediction,checks=svd_predictions(coord,z,h)
            identity_max=max(identity_max,max(r["max_projection_identity_error"] for r in checks.values()))
            choices.append(dict(heat=heat,window=window,axis=axis,size=size,location=location,**choice,projection_checks=checks))
            target=z[h];arrays[f"case{case_no}_hidden_indices"]=np.flatnonzero(h)
            for j,inds in enumerate(choice["inner_indices"]):arrays[f"case{case_no}_inner{j}_indices"]=inds
            for rank,pred in prediction.items():arrays[f"case{case_no}_rank{rank}_prediction"]=pred
            for method,pred,rank in [(f"SVD{r}_linear",prediction[r],r) for r in RANKS]+[("SVD_nested_linear",prediction[selected],selected)]:
                for scored in score(pred,target):rows.append(dict(heat=heat,window=window,axis=axis,size=size,
                    location=location,method=method,selected_rank=rank,**scored,reference="held original recorded values"))
            for method in ["linear","PCHIP"]:
                p=interpolate_gap(coord,raw,h,dim,method)
                if dim==1:p=p.T
                for scored in score(p,target):
                    match=old[(old.heat==heat)&(old.window==window)&(old.axis==axis)&(old["size"]==size)&
                              (old.location==location)&(old.method==method)&(old.scoring==scored["scoring"])]
                    if scored["n"]==0:assert len(match)==0;continue
                    assert len(match)==1 and int(match.iloc[0].n)==scored["n"]
                    for value in ["rmse","relative_l2"]:
                        if not np.isclose(match.iloc[0][value],scored[value],atol=1e-9,rtol=1e-11):raise AssertionError("Baseline-support replay changed")
                    rows.append(dict(heat=heat,window=window,axis=axis,size=size,location=location,method=method,
                                     selected_rank=np.nan,**scored,reference="held original recorded values"))
        np.savez_compressed(out/(path.stem+"_predictions.npz"),**arrays)
        pd.DataFrame(rows).to_csv(out/"block_metrics.csv",index=False);save(out/"choices.json",choices)
        print(dict(event="lowrank_window",window=path.stem,seconds=time.perf_counter()-stamp,
                   elapsed=time.perf_counter()-start),flush=True)
    scores=pd.DataFrame(rows)
    by=scores.groupby(["heat","axis","size","method","scoring"],as_index=False)[["rmse","relative_l2"]].mean()
    by.to_csv(out/"by_heat.csv",index=False)
    by.groupby(["axis","size","method","scoring"],as_index=False).agg(rmse=("rmse","mean"),relative_l2=("relative_l2","mean"),
        heats=("heat","nunique")).to_csv(out/"macro_metrics.csv",index=False)
    save(out/"run.json",dict(status="pilot_complete" if pilot else "complete",source_sha256=digest(__file__),
        seconds=time.perf_counter()-start,windows=1 if pilot else len(paths),sources=sources,
        max_projection_identity_error=identity_max,ranks=RANKS,
        scope="Recorded-domain projection/interpolation; no latent peak reconstruction"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["minimal","evaluate"])
    p.add_argument("--output",required=True);p.add_argument("--pilot",action="store_true");a=p.parse_args()
    out=begin(a.output,dict(mode=a.mode,ranks=RANKS,pilot=a.pilot))
    with threadpool_limits(limits=4):
        minimal(out) if a.mode=="minimal" else evaluate(out,a.pilot)
