"""Gain-normalized robust alternatives; matched, original-reference stress cases."""
import argparse
import time
import numpy as np
import pandas as pd
from common import ROOT,STAGE,begin,save,digest,load_heats
from q1_stress import rule,save_case

METHODS=["M0_raw_T9","M1_gain_T9","M2_gain_T5_W7","M3_gain_T31_W7"]


def _nan_median(v):
    valid=np.any(np.isfinite(v),axis=-1)
    safe=np.where(valid[...,None],v,0.)
    return np.nanmedian(safe,axis=-1),valid


def rolling_stats(a,width,axis=0):
    half=width//2
    pad=[(0,0),(0,0)];pad[axis]=(half,half)
    windows=np.lib.stride_tricks.sliding_window_view(np.pad(a,pad,mode="edge"),width,axis=axis)
    med=np.empty_like(a);mad=np.empty_like(a);valid=np.empty(a.shape,bool)
    n=a.shape[1] if axis==0 else a.shape[0]
    for start in range(0,n,128 if axis==0 else 32):
        end=min(n,start+(128 if axis==0 else 32))
        sl=(slice(None),slice(start,end)) if axis==0 else (slice(start,end),slice(None))
        v=windows[sl]
        m,ok=_nan_median(v)
        deviation,_=_nan_median(abs(v-m[...,None]))
        med[sl]=m;mad[sl]=deviation;valid[sl]=ok
    return med,mad,valid


def gain_methods(raw):
    if not np.isfinite(raw).all() or np.any(raw<0):raise ValueError("Invalid observed intensity")
    cap=raw==65535
    L=np.log1p(raw);masked=L.copy();masked[cap]=np.nan
    reference,_,reference_valid=rolling_stats(masked,31,0)
    difference=np.where(~cap&reference_valid,L-reference,np.nan)
    g,gv=_nan_median(difference)
    g=np.where(gv,g,0.)
    R=L-g[:,None];R[cap]=np.nan
    wave_med,wave_mad,wave_valid=rolling_stats(R,7,1)
    zw=np.divide(R-wave_med,np.maximum(1.4826*wave_mad,.005))
    zw=np.where(wave_valid&~cap,zw,0.)
    clean0,D0,T0=rule(raw)
    result={METHODS[0]:(clean0,D0,T0,dict(gain_fallback_rows=0,invalid_statistics=0))}
    for method,width,dual in [(METHODS[1],9,False),(METHODS[2],5,True),(METHODS[3],31,True)]:
        med,mad,valid=rolling_stats(R,width,0)
        z=(R-med)/np.maximum(1.4826*mad,.005)
        z=np.where(valid&~cap,z,0.)
        temporal=abs(z)>6
        threshold=temporal&(abs(zw)>6) if dual else temporal
        pad=np.pad(z,((0,0),(2,2)))
        support=np.zeros(raw.shape,np.uint8)
        for shift in [-2,-1,1,2]:
            near=pad[:,2+shift:2+shift+raw.shape[1]]
            support+=((near*z>0)&(abs(near)>=3))
        broad=temporal.mean(axis=1)>=.25
        repair=threshold&~cap&valid&(support<2)&~broad[:,None]
        if dual:repair &= wave_valid
        cleaned=raw.copy()
        predicted=np.expm1(g[:,None]+med)
        clipped=int(np.sum(repair&((predicted<0)|(predicted>65535))))
        cleaned[repair]=np.clip(predicted[repair],0,65535)
        assert np.array_equal(cleaned[~repair],raw[~repair])
        assert np.array_equal(cleaned[cap],raw[cap])
        result[method]=(cleaned,repair,threshold,dict(gain=g,
            gain_invalid=~gv,invalid_time=~valid,invalid_wave=~wave_valid,
            gain_fallback_rows=int((~gv).sum()),invalid_statistics=int((~valid).sum()),
            invalid_wave_statistics=int((~wave_valid).sum()),
            replacement_range_clips=clipped))
    return result


def unpack(z,key,shape):
    return np.unpackbits(z[key])[:np.prod(shape)].reshape(shape).astype(bool)


def compare(out):
    start=time.perf_counter();rows=[];sources=[]
    paths=sorted((STAGE/"results/injection_v1").glob("cases_*.npz"))
    for path in paths:
        sources.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path)))
        with np.load(path) as z:
            raw=z["reference"];wave=z["wavelength_nm"]
            baseline=gain_methods(raw)
            arrays=dict(reference=raw,time_s=z["time_s"],wavelength_nm=wave)
            keys=sorted(k[:-len("_injection_rc")] for k in z.files if k.endswith("_injection_rc"))
            for case in keys:
                A=unpack(z,case+"_A",raw.shape)
                ij=z[case+"_injection_rc"];inj=raw.copy();inj[ij[:,0],ij[:,1]]=z[case+"_injection_values"]
                actual=gain_methods(inj)
                # Replay M0 from the actual first-batch sparse representation.
                old=inj.copy();oldij=z[case+"_repair_rc"]
                old[oldij[:,0],oldij[:,1]]=z[case+"_repair_values"]
                assert np.array_equal(actual[METHODS[0]][0],old)
                assert np.array_equal(actual[METHODS[0]][1],unpack(z,case+"_Dp",raw.shape))
                evaluate=A.copy();evaluate[:30]=False;evaluate[-30:]=False
                interior=np.zeros(raw.shape,bool);interior[30:-30]=True
                if not evaluate.any():raise ValueError("Empty common-context injection support")
                for method,(clean,Dp,Tp,meta) in actual.items():
                    _,D,T,_=baseline[method]
                    novel=evaluate&~D;denom=np.sum(raw[evaluate]**2)
                    rows.append(dict(window_file=path.stem,heat=path.stem.split("_")[1],case=case,method=method,
                        total_injected=int(A.sum()),scored_injected=int(evaluate.sum()),
                        repair_recall=float(Dp[evaluate].mean()),
                        incremental_recall=float(Dp[novel].mean()) if novel.any() else np.nan,
                        raw_threshold_recall=float(Tp[evaluate].mean()),
                        off_injection_new_repairs=int((Dp&~D&~A&interior).sum()),
                        off_injection_new_repairs_all_rows=int((Dp&~D&~A).sum()),
                        rmse_recovery=float(np.sqrt(np.mean((clean[evaluate]-raw[evaluate])**2))),
                        rmse_unprocessed=float(np.sqrt(np.mean((inj[evaluate]-raw[evaluate])**2))),
                        relative_l2=float(np.sqrt(np.sum((clean[evaluate]-raw[evaluate])**2)/denom)),
                        **{k:v for k,v in meta.items() if np.ndim(v)==0}))
                    key=case+"_"+method
                    save_case(arrays,key,raw,inj,clean,A,D,Dp,T,Tp)
                    arrays[key+"_Aeval"]=np.packbits(evaluate.reshape(-1))
                    for name in ["gain_invalid","invalid_time","invalid_wave"]:
                        if name in meta:arrays[key+"_"+name]=np.packbits(meta[name].reshape(-1))
                    if "gain" in meta:arrays[key+"_gain"]=meta["gain"]
            np.savez_compressed(out/path.name,**arrays)
        pd.DataFrame(rows).to_csv(out/"matched_cases.csv",index=False)
        print(dict(event="gain_window",window=path.stem,rows=len(rows),seconds=time.perf_counter()-start),flush=True)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
        source_sha256=digest(__file__),sources=sources,reference="Recorded observations, not clean truth",
        common_original_context_frames_each_side=30,array_encoding="Lossless sparse reference/injection/repair plus packed masks"))


def natural(out):
    start=time.perf_counter();rows=[];inputs=[]
    for h in load_heats():
        inputs.append(dict(path=h["path"],sha256=h["sha256"]))
        raw=h["intensity"];w=h["wavelength_nm"];bands=((w>=586)&(w<=592))|((w>=763)&(w<=772))
        methods=gain_methods(raw)
        arrays=dict(time_s=h["time_s"],wavelength_nm=w)
        for method,(clean,D,T,meta) in methods.items():
            r,c=np.where(D)
            arrays[method+"_repair_rc"]=np.column_stack([r,c]);arrays[method+"_repair_values"]=clean[r,c]
            for name in ["gain_invalid","invalid_time","invalid_wave"]:
                if name in meta:arrays[method+"_"+name]=np.packbits(meta[name].reshape(-1))
            if "gain" in meta:arrays[method+"_gain"]=meta["gain"]
            rows.append(dict(heat=h["heat"],method=method,nodes=raw.size,repairs=int(D.sum()),fraction=float(D.mean()),
                repairs_in_candidate_NaK_bands=int(D[:,bands].sum()),candidate_NaK_nodes=int(len(raw)*bands.sum()),
                alteration_l2_fraction=float(np.linalg.norm(clean-raw)/np.linalg.norm(raw)),
                cap_changed=int(np.sum(clean[raw==65535]!=65535)),
                **{k:v for k,v in meta.items() if np.ndim(v)==0}))
        np.savez_compressed(out/f"natural_{h['heat']}.npz",**arrays)
        pd.DataFrame(rows).to_csv(out/"natural_repair_audit.csv",index=False)
        print(dict(event="gain_natural",heat=h["heat"],seconds=time.perf_counter()-start),flush=True)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,
         source_sha256=digest(__file__),inputs=inputs,warning="Natural repair masks are method outputs, not measured false positives or true noise"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["compare","natural"]);p.add_argument("--output",required=True)
    a=p.parse_args();out=begin(a.output,dict(mode=a.mode,methods=METHODS,log_scale_floor=.005))
    {"compare":compare,"natural":natural}[a.mode](out)
