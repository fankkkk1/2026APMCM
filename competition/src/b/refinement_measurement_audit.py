"""Reproducible raw saturation locations and a synthetic interpolation check.

Descriptive measurement audit only: no anomaly masks or models are selected.
"""
import json
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from refinement_common import load_heats,digest,save

ROOT=Path(__file__).resolve().parents[3]
R=ROOT/'competition/logs/repro/b_refinement_20261126_1011'


def main():
    records=[]
    for h in load_heats():
        raw=h['intensity'];w=h['wavelength_nm'];sat=raw==65535;n=int(sat.sum())
        if not n:continue
        per_wave=sat.sum(axis=0);per_time=sat.sum(axis=1);rank=np.argsort(per_wave)[::-1][:10]
        broad=per_time>=.1*raw.shape[1]
        active=np.flatnonzero(per_wave>0);parts=np.split(active,np.flatnonzero(np.diff(active)>1)+1)
        bands={name:int(sat[:,(w>=lo)&(w<=hi)].sum()) for name,lo,hi in [('K_candidate',764,772),('Na_candidate',586,592),('short_continuum',450,550),('long_continuum',800,900)]}
        records.append(dict(heat=h['heat'],total=n,fixed_bands=bands,
            broad_frame_definition='At least 10 percent of the 2047 channels are capped; descriptive only',
            broad_frames=int(broad.sum()),capped_points_in_broad_frames=int(per_time[broad].sum()),
            capped_point_share_in_broad_frames=float(per_time[broad].sum()/n),maximum_capped_channels_in_frame=int(per_time.max()),
            maximum_frame_time_s=float(h['time_s'][np.argmax(per_time)]),
            top_channels=[dict(wavelength_nm=float(w[j]),count=int(per_wave[j])) for j in rank if per_wave[j]>0],
            contiguous_active_intervals=[dict(lo_nm=float(w[g[0]]),hi_nm=float(w[g[-1]]),channels=len(g),counts=int(per_wave[g].sum())) for g in parts]))
    save(R/'saturation_locations.json',dict(code_sha256=digest(__file__),scope='Raw descriptive cap locations, not a physical calibration',records=records))
    t=np.array([0.,1.,2.]);w=np.array([-1.,0.,1.]);data=np.array([[10.,10.,10.],[9.,10.,11.],[10.,11.,12.]])
    def f(x):return float(PchipInterpolator(t,PchipInterpolator(w,data,axis=1)(x),axis=0)(1.5))
    slopes=[]
    for e in [1e-3,1e-4,1e-5,1e-6,1e-7]:
        slopes.append(dict(epsilon=e,left_derivative=(f(0)-f(-e))/e,right_derivative=(f(e)-f(0))/e))
    assert abs(slopes[-1]['left_derivative']-1.0625)<1e-5 and abs(slopes[-1]['right_derivative']-1.3125)<1e-5
    save(R/'qa/sequential_pchip_counterexample.json',dict(status='PASS',scope='Synthetic structural counterexample, not real-data performance',
        code_sha256=digest(__file__),time=t.tolist(),wavelength=w.tolist(),intensities=data.tolist(),query_time=1.5,derivatives=slopes))
    print(json.dumps([dict(heat=x['heat'],total=x['total'],broad_frames=x['broad_frames'],share=x['capped_point_share_in_broad_frames'],max_channels=x['maximum_capped_channels_in_frame']) for x in records],indent=2))


if __name__=='__main__':main()
