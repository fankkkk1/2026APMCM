"""Prepare the paper's ten native-grid surfaces and auditable local repairs.
No figure drawing occurs in Python. All numerical experiments remain frozen.
Run: .venv/Scripts/python.exe -B -X utf8 competition/src/b/paper_figure_data.py
"""
from pathlib import Path
import json, time
import numpy as np
import pandas as pd
from scipy.io import savemat
from feasibility import load_heats, digest, ROOT

OUT=ROOT/'competition/paper/first_draft_20261126'
DATA=OUT/'figure_inputs'

def flag_and_repair(raw):
    windows=np.lib.stride_tricks.sliding_window_view(np.pad(raw,((4,4),(0,0)),mode='edge'),9,axis=0)
    med=np.median(windows,axis=-1)
    mad=np.median(np.abs(windows-med[...,None]),axis=-1)
    z=(raw-med)/np.maximum(1.4826*mad,1.)
    candidates=np.abs(z)>6
    cap=raw==65535
    broad=candidates.mean(axis=1)>=.25
    pad=np.pad(z,((0,0),(2,2)))
    support=np.zeros(raw.shape,dtype=np.uint8)
    for shift in [-2,-1,1,2]:
        neighbour=pad[:,2+shift:2+shift+raw.shape[1]]
        support+=((neighbour*z>0)&(np.abs(neighbour)>=3))
    mask=candidates&~cap&~broad[:,None]&(support<2)
    clean=raw.copy();clean[mask]=med[mask]
    assert np.array_equal(clean[~mask],raw[~mask])
    assert np.array_equal(clean[cap],raw[cap])
    return clean,mask,z,support,broad

def main():
    started=time.perf_counter();DATA.mkdir(parents=True,exist_ok=True)
    rows=[];audit=[];arrays={};inputs=[]
    for h in load_heats():
        x=h['intensity'];t=h['time_s'];w=h['wavelength_nm'];key=h['heat'];a=h['attachment']
        c,m,z,s,b=flag_and_repair(x)
        rr,cc=np.where(m)
        audit.append(pd.DataFrame(dict(heat=key,Sequence=rr+1,time_s=t[rr],channel_1based=cc+1,
           wavelength_nm=w[cc],original=x[rr,cc],replacement=c[rr,cc],robust_z=z[rr,cc],
           neighbour_support=s[rr,cc],reason='isolated_temporal_deviation_without_local_coherence')))
        np.savez_compressed(DATA/f'cleaned_{key}.npz',time_s=t,wavelength_nm=w,intensity=c,repair_mask=m)
        # Rendering mesh is decimated; the complete native-grid reconstruction is retained above.
        it=np.unique(np.r_[np.arange(0,len(t),5),len(t)-1]);iw=np.unique(np.r_[np.arange(0,len(w),8),len(w)-1])
        arrays[f't{a}']=t[it];arrays[f'w{a}']=w[iw];arrays[f'z{a}']=np.log10(1+c[np.ix_(it,iw)])
        arrays[f'heat{a}']=key
        cap=np.argwhere(x==65535);step=max(1,len(cap)//100)
        cap=cap[::step]
        arrays[f'cap_t{a}']=t[cap[:,0]];arrays[f'cap_w{a}']=w[cap[:,1]]
        rows.append(dict(attachment=a,heat=key,rows=len(t),end_s=t[-1],start_nm=w[0],end_nm=w[-1],
           flagged=int(m.sum()),fraction=float(m.mean()),capped=int((x==65535).sum()),broad_rows=int(b.sum())))
        inputs.append(dict(path=h['path'],sha256=h['sha256']))
    pd.concat(audit,ignore_index=True).to_csv(DATA/'spectral_repair_audit.csv',index=False)
    pd.DataFrame(rows).to_csv(DATA/'heat_summary.csv',index=False)
    previous=pd.read_csv(ROOT/'competition/logs/repro/b_preparation_20261126/spectral_quality_v1/candidate_coherence_counts.csv')
    for row in rows:
        assert row['flagged']==int(previous.loc[previous.heat==row['heat'],'candidate_repairs_after_local_support'].iloc[0])
    savemat(DATA/'surfaces.mat',arrays,do_compression=True)
    (OUT/'figure_data_run.json').write_text(json.dumps(dict(status='PASS',seconds=time.perf_counter()-started,
       rows=rows,raw_inputs=inputs,script_sha256=digest(Path(__file__)),
       display_time_stride=5,display_wavelength_stride=8,complete_arrays_saved=True,
       cleaning_accuracy='unknown; conservative flags, no clean truth'),indent=2),encoding='utf-8')
    print(pd.DataFrame(rows).to_string(index=False),flush=True)

if __name__=='__main__':main()
