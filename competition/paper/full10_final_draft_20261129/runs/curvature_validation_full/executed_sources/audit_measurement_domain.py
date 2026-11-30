"""Raw wavelength/censoring description; no cleaning, calibration or fitting."""
import argparse
import time
import numpy as np
import pandas as pd
from common import ROOT,STAGE,load_heats,begin,save,digest


def main(out):
    start=time.perf_counter();rows=[];bywave=[];inputs=[];axes=[]
    for h in load_heats():
        w,x,t=h["wavelength_nm"],h["intensity"],h["time_s"]
        inputs.append(dict(path=h["path"],sha256=h["sha256"]))
        found=[j for j,a in enumerate(axes) if np.array_equal(w,a)]
        if found:axis=found[0]+1
        else:axes.append(w.copy());axis=len(axes)
        step=np.diff(w);cap=x==65535;count=cap.sum(axis=1);total=int(count.sum())
        broad=count>=.1*len(w)
        row=dict(attachment=h["attachment"],heat=h["heat"],axis_group=axis,
            frames=len(t),channels=len(w),first_nm=w[0],last_nm=w[-1],
            step_min_nm=step.min(),step_median_nm=np.median(step),step_max_nm=step.max(),
            mean_step_nm=np.mean(step),nonuniform_step_range_nm=np.ptp(step),
            cap_nodes=total,cap_frames=int((count>0).sum()),broad_cap_frames=int(broad.sum()),
            capped_nodes_in_broad_frames=int(cap[broad].sum()),
            broad_share_of_cap_nodes=float(cap[broad].sum()/total) if total else np.nan,
            max_capped_channels_in_frame=int(count.max()),
            fully_capped_columns=int(cap.all(axis=0).sum()),
            first_three_columns_equal=bool(np.array_equal(x[:,0],x[:,1]) and np.array_equal(x[:,0],x[:,2])))
        for label,(lo,hi) in {"K_candidate":(763,772),"Na_candidate":(586,592),
                               "visible_continuum":(450,550),"long_continuum":(800,1000)}.items():
            row[label+"_cap_nodes"]=int(cap[:,(w>=lo)&(w<=hi)].sum())
        rows.append(row)
        bywave.append(pd.DataFrame(dict(heat=h["heat"],wavelength_nm=w,cap_count=cap.sum(axis=0))))
    pd.DataFrame(rows).to_csv(out/"wavelength_and_cap_audit.csv",index=False)
    pd.concat(bywave,ignore_index=True).to_csv(out/"cap_counts_by_wavelength.csv",index=False)
    save(out/"run.json",dict(status="complete",seconds=time.perf_counter()-start,source_sha256=digest(__file__),
        inputs=inputs,unique_recorded_axes=len(axes),broad_frame_definition="At least10%of2047channels are65535",
        limits=["65535 is treated as a potential censoring ceiling; no instrument calibration claimed",
                "Axis groups describe exact supplied coordinates,not hardware identity",
                "A mean wavelength step is not a uniform-grid declaration"]))
    print(dict(status="complete",unique_axes=len(axes),heats=len(rows)),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);a=p.parse_args()
    out=begin(a.output,dict(scope="Raw measurement-domain description"));main(out)
