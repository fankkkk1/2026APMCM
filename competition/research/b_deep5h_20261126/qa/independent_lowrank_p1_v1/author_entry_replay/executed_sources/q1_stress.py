"""Declared raw-reference stress tests, not real-noise detection accuracy.

Case arrays are stored losslessly as reference + sparse injection/repair patches.
MATLAB alone is responsible for drawing/exporting figures.
"""
import argparse
import time
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from common import ROOT, STAGE, SEED, begin, load_heats, save, digest


def rule(raw):
    win=np.lib.stride_tricks.sliding_window_view(np.pad(raw,((4,4),(0,0)),mode="edge"),9,axis=0)
    med=np.median(win,axis=-1)
    mad=np.median(abs(win-med[...,None]),axis=-1)
    z=(raw-med)/np.maximum(1.4826*mad,1.)
    threshold=abs(z)>6
    broad=threshold.mean(axis=1)>=.25
    pad=np.pad(z,((0,0),(2,2)))
    support=np.zeros(raw.shape,np.uint8)
    for shift in [-2,-1,1,2]:
        near=pad[:,2+shift:2+shift+raw.shape[1]]
        support+=((near*z>0)&(abs(near)>=3))
    repaired=threshold&(raw!=65535)&~broad[:,None]&(support<2)
    clean=raw.copy();clean[repaired]=med[repaired]
    assert np.array_equal(clean[~repaired],raw[~repaired])
    return clean,repaired,threshold


def injection_positions(raw,length,rng,count=64):
    eligible=(raw>=100)&(raw<=16000)
    margin=4+length
    eligible[:margin]=False;eligible[-margin:]=False
    eligible[:,:3]=False;eligible[:,-3:]=False
    if length>1:
        eligible &= np.all(np.stack([np.roll((raw>=100)&(raw<=16000),-j,axis=0)
                                   for j in range(length)]),axis=0)
    candidates=np.argwhere(eligible)
    if not len(candidates):return np.zeros((0,2),int)
    candidates=candidates[rng.permutation(len(candidates))]
    points=[]
    for r,c in candidates:
        if all(abs(r-rr)>length+8 or abs(c-cc)>5 for rr,cc in points):
            points.append((int(r),int(c)))
            if len(points)==count:break
    return np.array([(r+j,c) for r,c in points for j in range(length)],dtype=int).reshape(-1,2)


def apply_injection(raw,indices,multiplier):
    x=raw.copy();r,c=indices.T
    x[r,c]=np.round(multiplier*raw[r,c])
    if np.any(x>65535):raise AssertionError("Uncensored point-injection contract violated")
    mask=np.zeros(raw.shape,bool);mask[r,c]=True
    return x,mask


def summarize_case(raw,inj,clean,A,D,Dp,Tp,identity):
    n=int(A.sum());novel=A&~D
    e=clean[A]-raw[A];before=inj[A]-raw[A]
    denom=np.sum(raw[A]**2)
    return dict(**identity,n_injected=n,original_repairs=int(D.sum()),
        raw_threshold_recall=float(Tp[A].mean()) if n else np.nan,
        repair_recall=float(Dp[A].mean()) if n else np.nan,
        incremental_recall=float(Dp[novel].mean()) if novel.any() else np.nan,
        off_injection_new_repairs=int((Dp&~D&~A).sum()),
        off_injection_new_fraction=float((Dp&~D&~A).sum()/(raw.size-n)),
        rmse_recovery=float(np.sqrt(np.mean(e**2))) if n else np.nan,
        rmse_unprocessed=float(np.sqrt(np.mean(before**2))) if n else np.nan,
        relative_l2=float(np.sqrt(np.sum(e**2)/denom)) if denom else np.nan,
        new_capped_points=int(((inj==65535)&(raw!=65535)).sum()))


def save_case(arrays,key,raw,inj,clean,A,D,Dp,T,Tp):
    # Lossless reconstruction is checked, not merely assumed from sparse counts.
    ir,ic=np.where(A);rr,rc=np.where(Dp)
    arrays[key+"_injection_rc"]=np.column_stack([ir,ic])
    arrays[key+"_injection_values"]=inj[ir,ic]
    arrays[key+"_repair_rc"]=np.column_stack([rr,rc])
    arrays[key+"_repair_values"]=clean[rr,rc]
    for name,mask in [("A",A),("D",D),("Dp",Dp),("T",T),("Tp",Tp)]:
        arrays[key+"_"+name]=np.packbits(mask.reshape(-1))
    replay=raw.copy();replay[ir,ic]=arrays[key+"_injection_values"]
    assert np.array_equal(replay,inj)
    replay[rr,rc]=arrays[key+"_repair_values"]
    assert np.array_equal(replay,clean)


def interpolate_gap(coord,data,hidden,dim,method):
    observed=np.flatnonzero(~hidden)
    y=np.take(data,observed,axis=dim)
    if method=="linear":
        return np.apply_along_axis(lambda a:np.interp(coord[hidden],coord[observed],a),dim,y)
    return PchipInterpolator(coord[observed],y,axis=dim,extrapolate=False)(coord[hidden])


def injection_study(out):
    start=time.perf_counter();rows=[];inputs=[]
    for h in load_heats():
        inputs.append(dict(path=h["path"],sha256=h["sha256"]))
        for iw,fraction in enumerate([.1,.35,.6,.85]):
            center=int(round((len(h["time_s"])-1)*fraction))
            lo=max(0,min(center-68,len(h["time_s"])-137));hi=lo+137
            raw=h["intensity"][lo:hi].copy();base,D,T=rule(raw)
            arrays=dict(reference=raw,time_s=h["time_s"][lo:hi],wavelength_nm=h["wavelength_nm"])
            for length in [1,3,5]:
                rng=np.random.default_rng(np.random.SeedSequence([SEED,h["attachment"],iw,length]))
                positions=injection_positions(raw,length,rng)
                if not len(positions):raise ValueError("No declared-range injection support")
                for m in [.25,.5,1.5,2.5,4.]:
                    inj,A=apply_injection(raw,positions,m);clean,Dp,Tp=rule(inj)
                    key=f"L{length}_M{str(m).replace('.','p')}"
                    ident=dict(heat=h["heat"],window=iw,fraction=fraction,
                               kind="narrow_channel",length_frames=length,multiplier=m)
                    rows.append(summarize_case(raw,inj,clean,A,D,Dp,Tp,ident))
                    save_case(arrays,key,raw,inj,clean,A,D,Dp,T,Tp)
            for width in [129,raw.shape[1]]:
                A=np.zeros(raw.shape,bool);r=68
                c=(raw.shape[1]-width)//2;A[r,c:c+width]=True
                inj=raw.copy();inj[A]=np.minimum(65535,np.round(2*raw[A]))
                clean,Dp,Tp=rule(inj)
                key=f"coherent_W{width}"
                ident=dict(heat=h["heat"],window=iw,fraction=fraction,
                           kind="coherent_band_or_frame",length_frames=1,multiplier=2.,width=width)
                rows.append(summarize_case(raw,inj,clean,A,D,Dp,Tp,ident))
                save_case(arrays,key,raw,inj,clean,A,D,Dp,T,Tp)
            np.savez_compressed(out/f"cases_{h['heat']}_w{iw}.npz",**arrays)
        pd.DataFrame(rows).to_csv(out/"case_metrics.csv",index=False)
        print(dict(event="injection_heat",heat=h["heat"],cases=len(rows),seconds=time.perf_counter()-start),flush=True)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
        inputs=inputs,source_sha256=digest(__file__),rows=len(rows),
        reference="Original observations, not clean truth",
        array_encoding="Each reference plus sparse injection and final-repair patches; full A/D/Dp/T/Tp masks bitpacked; exact array roundtrip assertions passed"))


def block_study(out):
    start=time.perf_counter();rows=[]
    for h in load_heats():
        for iw,fraction in enumerate([.1,.35,.6,.85]):
            center=int(round((len(h["time_s"])-1)*fraction))
            lo=max(0,min(center-68,len(h["time_s"])-137));hi=lo+137
            x=h["intensity"][lo:hi];t=h["time_s"][lo:hi];w=h["wavelength_nm"]
            cases=[]
            for size in [1,3,11]:
                hidden=np.zeros(len(t),bool);hidden[68-size//2:69+size//2]=True
                cases.append(("time",size,68,t,hidden,x,0))
            for wave in [450,589,767,770,900]:
                c=int(np.argmin(abs(w-wave)))
                for size in [3,9,25]:
                    hidden=np.zeros(len(w),bool);hidden[c-size//2:c+size//2+1]=True
                    cases.append(("wavelength",size,wave,w,hidden,x,1))
            for axis,size,location,coord,hidden,data,dim in cases:
                for method in ["linear","PCHIP"]:
                    # Only retained coordinates/values enter interpolation.
                    pred=interpolate_gap(coord,data,hidden,dim,method)
                    target=np.take(data,np.flatnonzero(hidden),axis=dim)
                    for scoring,keep in [("all",np.ones(target.shape,bool)),("uncapped",target!=65535)]:
                        a,b=pred[keep],target[keep]
                        if not len(a):continue
                        rows.append(dict(heat=h["heat"],window=iw,axis=axis,size=size,
                            location=location,method=method,scoring=scoring,n=len(a),
                            rmse=float(np.sqrt(np.mean((a-b)**2))),
                            relative_l2=float(np.linalg.norm(a-b)/np.linalg.norm(b)),
                            reference="held original recorded values"))
        pd.DataFrame(rows).to_csv(out/"block_metrics.csv",index=False)
        print(dict(event="block_heat",heat=h["heat"],cases=len(rows),seconds=time.perf_counter()-start),flush=True)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),no_hidden_values_read_in_interpolation=True))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["injection","blocks"]);p.add_argument("--output",required=True)
    a=p.parse_args();out=begin(a.output,dict(mode=a.mode,seed=SEED))
    (injection_study if a.mode=="injection" else block_study)(out)
