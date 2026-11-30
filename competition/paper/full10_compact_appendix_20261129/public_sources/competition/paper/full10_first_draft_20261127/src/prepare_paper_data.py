"""Prepare immutable-result inputs for the current ten-heat paper figures.

No model selection or new performance experiment is performed here. MATLAB is
the only drawing/export backend. Native repaired arrays are retained in MAT.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.io import savemat

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
DEEP=ROOT/'competition/research/b_deep5h_20261126'
INTEGRATED=ROOT/'competition/research/b_integrated_20261126'
OLD=ROOT/'competition/results/b_full10_20261126'
sys.path.insert(0,str(ROOT/'competition/src/b/full10'))
from refinement_common import load_heats


def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')


def main(minimal=False):
    dest=HERE/('figure_inputs_minimal' if minimal else 'figure_inputs')
    dest.mkdir(exist_ok=True);heats=load_heats()
    if minimal:heats=heats[:1]
    sources=[];rows=[];audit=[];surfaces={};total=0;process=[]
    for k,h in enumerate(heats,1):
        key=h['heat'];p=DEEP/f'results/gain_natural_v1/natural_{key}.npz'
        with np.load(p) as z:
            assert np.array_equal(z['time_s'],h['time_s']) and np.array_equal(z['wavelength_nm'],h['wavelength_nm'])
            rc=z['M3_gain_T31_W7_repair_rc'];v=z['M3_gain_T31_W7_repair_values']
        raw=h['intensity'];clean=raw.copy();clean[rc[:,0],rc[:,1]]=v
        process.append(pd.DataFrame(dict(heat=key,time_s=h['time_s'],C_raw_m3=h['oxygen_m3'],co2_raw=h['gas'][:,0],co_raw=h['gas'][:,1])))
        assert np.isfinite(clean).all() and clean.min()>=0 and clean.max()<=65535
        assert np.array_equal(clean[raw==65535],raw[raw==65535])
        assert np.count_nonzero(clean!=raw)==len(rc)
        for (r,c),val in zip(rc,v):
            audit.append(dict(heat=key,time_s=float(h['time_s'][r]),wavelength_nm=float(h['wavelength_nm'][c]),
                              row_index0=int(r),channel_index0=int(c),original=float(raw[r,c]),replacement=float(val)))
        t,w=h['time_s'],h['wavelength_nm'];caps=raw==65535;cap_frames=np.flatnonzero(caps.any(axis=1))
        # Display is decimated; cap frames, repaired nodes and Na/K windows survive.
        it=np.unique(np.r_[np.arange(0,len(t),5),len(t)-1,cap_frames,rc[:,0]]).astype(int)
        iw=np.unique(np.r_[np.arange(0,len(w),8),len(w)-1,np.flatnonzero(((w>=586)&(w<=592))|((w>=763)&(w<=772))),rc[:,1]]).astype(int)
        cr,cc=np.where(caps)
        surfaces.update({f'heat{k}':key,f't{k}':t[it],f'w{k}':w[iw],f'z{k}':np.log10(clean[np.ix_(it,iw)]+1),
                         f'cap_t{k}':t[cr],f'cap_w{k}':w[cc]})
        savemat(dest/f'continuous_spectrum_{key}.mat',dict(time_s=t,wavelength_nm=w,repaired_intensity=clean,
            capped_mask=caps,repair_rc_index0=rc,repair_values=v,recorded_intensity_units='Problem-labeled W/cm2; uncalibrated recorded scale'),do_compression=True)
        rows.append(dict(attachment=h['attachment'],heat=key,rows=len(t),end_s=t[-1],start_nm=w[0],end_nm=w[-1],
            repaired=len(rc),capped=int(caps.sum()),broad_cap_frames=int((caps.mean(axis=1)>=.1).sum()),
            min_step_nm=np.diff(w).min(),max_step_nm=np.diff(w).max()))
        sources.extend([dict(path=h['path'],sha256=h['sha256']),dict(path=str(p.relative_to(ROOT)),sha256=sha(p))]);total+=len(rc)
    savemat(dest/'surfaces.mat',surfaces,do_compression=True)
    pd.DataFrame(rows).to_csv(dest/'heat_summary.csv',index=False)
    pd.DataFrame(audit).to_csv(dest/'spectral_repair_audit.csv',index=False)
    pd.concat(process,ignore_index=True).to_csv(dest/'raw_process.csv',index=False)
    copies={
        'continuous_signals.csv':OLD/'continuous_signals_10heats.csv',
        'onset_predictions.csv':DEEP/'results/inherited_context_v1/replayed_onset_predictions.csv',
        'onset_events.csv':DEEP/'results/inherited_context_v1/replayed_onset_events.csv',
        'prediction_per_heat.csv':INTEGRATED/'results/full_v1/per_heat_metrics.csv',
        'prediction_macro.csv':INTEGRATED/'results/summary_v1/all_macro_metrics.csv',
        'prediction_curves.csv':INTEGRATED/'results/full_v1/predictions.csv',
        'horizon_metrics.csv':DEEP/'results/ablation_v1/macro_metrics.csv',
        'clock_profiles.csv':DEEP/'figure_inputs/phase2_clock_profiles.csv',
        'clock_choices.csv':DEEP/'figure_inputs/phase2_clock_choices.csv',
        'clock_paired.csv':DEEP/'figure_inputs/phase2_clock_paired.csv',
        'lowrank.csv':DEEP/'figure_inputs/phase2_lowrank.csv',
        'gain_stress.csv':DEEP/'figure_inputs/phase2_gain.csv'}
    if not minimal:
        assert len(heats)==10 and total==53
        for name,p in copies.items():
            if not p.is_file():raise FileNotFoundError(p)
            (dest/name).write_bytes(p.read_bytes());sources.append(dict(path=str(p.relative_to(ROOT)),sha256=sha(p)))
    save(dest/'preparation.json',dict(status='PASS_AUTHOR',heats=len(heats),native_repairs=total,
        sources=sources,source_sha256=sha(__file__),display_time_stride=5,display_wavelength_stride=8,
        display_extras='All cap frames, all repair rows/columns, full nominal Na/K feature windows and endpoints',
        surface_definition='Bilinear on native time/wavelength coordinates in recorded intensity; display uses log10(I+1)',
        bounds='No extrapolation; capped observations remain at65535 and marked',
        scientific_figures_drawn_by_this_script=False))
    print(json.dumps(dict(status='PASS_AUTHOR',heats=len(heats),repairs=total)),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--minimal',action='store_true');a=p.parse_args();main(a.minimal)
