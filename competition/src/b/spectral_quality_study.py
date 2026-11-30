"""Q1 observed-data block reconstruction and candidate-coherence diagnostics.

Held-out observed values are noisy observations, never claimed clean truth.
All actual figure drawing remains in MATLAB.
"""
from __future__ import annotations
import time
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator, interp1d
from threadpoolctl import threadpool_limits
from feasibility import LOG,CONFIG,load_heats,digest,save_json
from pathlib import Path


def error_summary(truth,prediction):
    error=prediction-truth
    return {"n_values":int(truth.size),"mae":float(np.mean(np.abs(error))),
            "rmse":float(np.sqrt(np.mean(error**2))),
            "relative_l2":float(np.linalg.norm(error)/max(np.linalg.norm(truth),1e-12)),
            "max_abs_error":float(np.max(np.abs(error)))}


def main():
    started=time.perf_counter();out=LOG/"spectral_quality_v1";out.mkdir(exist_ok=False)
    design={"scope":"Q1 developmental checks, no known noise-free truth and no sensor-label use",
            "time_missing_point_counts":[2,4,10],"time_block_center_fractions":[.2,.5,.8],
            "wavelength_block_centers_nm":[403,600,800],"wavelength_missing_channels":10,
            "interpolants":["piecewise_linear","PCHIP"],"no_extrapolation":True,
            "heldout_leakage_rule":"Remove whole held-out blocks before interpolant construction; no full-data cleaning is used for block validation",
            "coherence_candidate_rule":"strict 9-point temporal MAD, abs z>6, keep if >=2 same-sign neighbours within +-2 wavelengths exceed abs z=3; also keep broad rows and 65535 platforms",
            "coherence_interpretation":"support pattern only, not proof of physical spectral line or true noise",
            "code_sha256":digest(Path(__file__))}
    save_json(out/"design.json",design)
    errors=[];summary=[];examples=[]
    with threadpool_limits(limits=4):
        for heat in load_heats():
            raw,t,wave=heat["intensity"],heat["time_s"],heat["wavelength_nm"]
            window=9;half=4
            frames=np.lib.stride_tricks.sliding_window_view(np.pad(raw,((half,half),(0,0)),mode="edge"),window,axis=0)
            center=np.median(frames,axis=-1)
            mad=np.median(np.abs(frames-center[...,None]),axis=-1)
            z=(raw-center)/np.maximum(1.4826*mad,1)
            candidate=np.abs(z)>6
            saturation=raw==65535
            broad=candidate.mean(axis=1)>=.25
            padded=np.pad(z,((0,0),(2,2)),mode="constant")
            support=np.zeros_like(raw,dtype=np.uint8)
            for shift in [-2,-1,1,2]:
                neighbour=padded[:,2+shift:2+shift+raw.shape[1]]
                support+=((neighbour*z>0)&(np.abs(neighbour)>=3))
            old=candidate&~saturation&~broad[:,None]
            conservative=old&(support<2)
            info={"heat":heat["heat"],"observations":raw.shape[0],"channels":raw.shape[1],
                  "candidates":int(candidate.sum()),"saturated":int(saturation.sum()),
                  "broad_transient_rows":int(broad.sum()),"old_candidate_repairs":int(old.sum()),
                  "candidate_repairs_after_local_support":int(conservative.sum()),
                  "locally_coherent_candidates_retained":int((old&~conservative).sum()),
                  "interpretation":"Counts are flags and exploratory alternatives, not true outlier counts or measured denoising accuracy"}
            summary.append(info)
            # Save a small readable neighbourhood for later MATLAB/manual inspection.
            for label,mask in [("isolated_candidate",conservative),("locally_supported_candidate",old&~conservative)]:
                ranked=np.where(mask,np.abs(z),-np.inf)
                if not np.isfinite(ranked).any():continue
                row,col=np.unravel_index(np.argmax(ranked),raw.shape)
                for ri in range(max(0,row-4),min(len(t),row+5)):
                    for ci in range(max(0,col-5),min(len(wave),col+6)):
                        examples.append({"heat":heat["heat"],"case":label,"center_time_s":t[row],
                                         "center_wavelength_nm":wave[col],"time_s":t[ri],"wavelength_nm":wave[ci],
                                         "raw_intensity":raw[ri,ci],"local_median":center[ri,ci],
                                         "robust_z":z[ri,ci],"same_sign_neighbour_support":support[ri,ci]})
            del frames,center,mad,z,padded,support,old,conservative,candidate,saturation,broad
            for count in [2,4,10]:
                for fraction in [.2,.5,.8]:
                    first=int(round((len(t)-1)*fraction))-count//2
                    hidden=np.arange(first,first+count)
                    keep=np.ones(len(t),dtype=bool);keep[hidden]=False
                    truth=raw[hidden]
                    for name,cls in [("piecewise_linear",interp1d),("PCHIP",PchipInterpolator)]:
                        if name=="PCHIP":
                            f=cls(t[keep],raw[keep],axis=0,extrapolate=False)
                        else:
                            f=cls(t[keep],raw[keep],axis=0,kind="linear",bounds_error=True)
                        prediction=f(t[hidden])
                        errors.append({"heat":heat["heat"],"axis":"time","method":name,
                           "hidden_count":count,"center_fraction":fraction,
                           "first_hidden_coordinate":float(t[hidden[0]]),"last_hidden_coordinate":float(t[hidden[-1]]),
                           "bracketing_gap":float(t[hidden[-1]+1]-t[hidden[0]-1]),**error_summary(truth,prediction)})
                        del f,prediction
            for center_wave in [403,600,800]:
                midpoint=int(np.argmin(np.abs(wave-center_wave)))
                hidden=np.arange(midpoint-5,midpoint+5)
                keep=np.ones(len(wave),dtype=bool);keep[hidden]=False
                truth=raw[:,hidden]
                for name in ["piecewise_linear","PCHIP"]:
                    f=(PchipInterpolator(wave[keep],raw[:,keep],axis=1,extrapolate=False) if name=="PCHIP"
                       else interp1d(wave[keep],raw[:,keep],axis=1,kind="linear",bounds_error=True))
                    prediction=f(wave[hidden])
                    errors.append({"heat":heat["heat"],"axis":"wavelength","method":name,"hidden_count":10,
                                   "center_fraction":None,"fixed_center_nm":center_wave,
                                   "first_hidden_coordinate":float(wave[hidden[0]]),
                                   "last_hidden_coordinate":float(wave[hidden[-1]]),
                                   "bracketing_gap":float(wave[hidden[-1]+1]-wave[hidden[0]-1]),
                                   **error_summary(truth,prediction)})
                    del f,prediction
            print(info,flush=True)
    pd.DataFrame(errors).to_csv(out/"block_reconstruction_errors.csv",index=False)
    pd.DataFrame(summary).to_csv(out/"candidate_coherence_counts.csv",index=False)
    pd.DataFrame(examples).to_csv(out/"inspection_neighbourhoods.csv",index=False)
    table=pd.DataFrame(errors)
    per_heat=table.groupby(["heat","axis","method"],as_index=False)[["mae","rmse","relative_l2"]].mean()
    per_heat.to_csv(out/"per_heat_reconstruction_summary.csv",index=False)
    macro=per_heat.groupby(["axis","method"],as_index=False)[["mae","rmse","relative_l2"]].mean()
    macro.to_csv(out/"macro_reconstruction_summary.csv",index=False)
    save_json(out/"run.json",{"status":"complete","elapsed_seconds":time.perf_counter()-started,
              "code_sha256":digest(Path(__file__)),"design_sha256":digest(out/"design.json"),
              "scope":"Observed block interpolation and candidate patterns; no clean-signal accuracy established",
              "heats":10,"block_comparisons":len(errors)})
    print(macro.to_string(index=False),flush=True)


if __name__=="__main__":
    main()
