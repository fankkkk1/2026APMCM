"""Prepare saved scientific figure inputs; Python draws no competition figure."""
import time
import numpy as np
import pandas as pd
from scipy.io import savemat
from scipy.ndimage import median_filter
from common import ROOT,STAGE,load_heats,save,digest


def main():
    start=time.perf_counter();dest=STAGE/"figure_inputs";heats=load_heats();arrays={};sources=[]
    h=heats[2];x=h["intensity"];bright=x.mean(axis=1)
    ratio=bright/np.maximum(median_filter(bright,size=9,mode="nearest"),1)
    ratio[:20]=0;ratio[-20:]=0;i=int(np.argmax(ratio))
    reference=np.median(x[i-4:i+5],axis=0);w=h["wavelength_nm"]
    select=(h["time_s"]>=h["time_s"][i]-10)&(h["time_s"]<=h["time_s"][i]+10)
    uv=x[:,(w>=350)&(w<=400)].mean(axis=1);nir=x[:,(w>=850)&(w<=1000)].mean(axis=1)
    arrays.update(flare_heat=h["heat"],flare_w=w,flare_event=x[i],flare_reference=reference,
        flare_relative_t=h["time_s"][select]-h["time_s"][i],flare_uv=uv[select]/np.median(uv[select]),
        flare_nir=nir[select]/np.median(nir[select]),flare_absolute_time_s=h["time_s"][i])
    peak_counts=[]
    for band,(lo,hi) in {"na":(570.,610.),"k":(750.,785.)}.items():
        grid=np.linspace(lo,hi,701);profiles=[]
        for hh in heats:
            use=(hh["wavelength_nm"]>=lo)&(hh["wavelength_nm"]<=hi)
            good=~np.any(hh["intensity"][:,use]==65535,axis=1)
            profile=np.median(hh["intensity"][good][:,use],axis=0)
            profile=profile/max(profile.max(),1)
            profiles.append(np.interp(grid,hh["wavelength_nm"][use],profile))
            peak_counts.append(dict(heat=hh["heat"],band=band,kept_frames=int(good.sum()),
                                   excluded_capped_frames=int((~good).sum()),normalization="each heat's within-window median-spectrum maximum"))
        profiles=np.column_stack(profiles)
        arrays[band+"_w"]=grid;arrays[band+"_B"]=np.median(profiles[:,:4],axis=1)
        arrays[band+"_C"]=np.median(profiles[:,4:],axis=1)
        arrays[band+"_profiles"]=profiles
    for hh in heats:sources.append(dict(path=hh["path"],sha256=hh["sha256"]))
    savemat(dest/"phase1_raw_spectra.mat",arrays,do_compression=True)
    pd.DataFrame(peak_counts).to_csv(dest/"peak_profile_counts.csv",index=False)
    # All remaining plot inputs are copies/subsets of saved numerical outputs.
    copies={
       "gap_errors.csv":"results/phase1_summary_v1/block_by_heat.csv",
       "tail_windows.csv":"results/events_v1/tail_windows.csv",
       "oxygen_parameter_curves.csv":"results/oxygen_sensitivity_v1/sensitivity_curves.csv",
       "ablation_macro.csv":"results/ablation_v1/macro_metrics.csv",
       "domain_macro.csv":"results/domains_v1/macro_metrics.csv",
    }
    for name,rel in copies.items():
        src=STAGE/rel;(dest/name).write_bytes(src.read_bytes())
        sources.append(dict(path=str(src.relative_to(ROOT)),sha256=digest(src)))
    old=ROOT/"competition/results/b_full10_20261126/continuous_signals_10heats.csv"
    pd.read_csv(old).to_csv(dest/"frozen_continuous_signals.csv",index=False)
    sources.append(dict(path=str(old.relative_to(ROOT)),sha256=digest(old)))
    scorepath=STAGE/"results/residual_v1/per_heat_metrics.csv";d=pd.read_csv(scorepath)
    d=d[(d.horizon_s==0)&(d.evaluation=="full")]
    a=d[d.model=="optical93_matched_base"][["heat","gas","rmse"]].rename(columns={"rmse":"baseline_rmse"})
    b=d[d.model=="optical93_nested"][["heat","gas","rmse"]].rename(columns={"rmse":"residual_rmse"})
    a=a.merge(b,on=["heat","gas"],validate="one_to_one")
    a["delta_rmse"]=a.residual_rmse-a.baseline_rmse;a.to_csv(dest/"residual_pairwise.csv",index=False)
    sources.append(dict(path=str(scorepath.relative_to(ROOT)),sha256=digest(scorepath)))
    contracts=[
     dict(id="raw_q1_coherent_change",q="Q1",question="Does a large coherent change scale all recorded wavelengths equally?",panels=["event versus local median spectrum","UV/NIR observed time context"],claim="Observed coherence; physical versus instrument origin remains unknown",height_mm=90),
     dict(id="raw_q3_band_boundaries",q="Q3",question="Where do candidate lines fall relative to numerical bin boundaries?",panels=["Na candidate region","K candidate region"],claim="Nominal peak/edge geometry, not proof of actual calibration error",height_mm=90),
     dict(id="result_q1_gap_scale",q="Q1",question="Does interpolation performance depend on missing-block scale?",panels=["time gaps","wavelength gaps"],claim="Ten-heat held-raw block comparisons; no clean-signal truth",height_mm=95),
     dict(id="raw_q2_tail_events",q="Q2",question="What changes accompany each of the two undeclared tail transitions?",panels=["A5 gas","A7 gas","A5 counter increment","A7 counter increment","A5 brightness","A7 brightness"],claim="Different spectral responses; common failure cause unestablished",height_mm=145),
     dict(id="process_q2_regularization",q="Q2",question="How much can estimated flow change over the declared parameter grid?",panels=["high-flow heat","ordinary heat"],claim="Parameter envelope is sensitivity, not a confidence interval or true flow range",height_mm=90),
     dict(id="process_q3_residual_change",q="Q3",question="Does nested spectral residual shrinkage improve each heat and gas?",panels=["CO2 paired error change","CO paired error change"],claim="Small CO2 improvement and mixed CO effects on identical targets",height_mm=110),
     dict(id="result_q3_information_blocks",q="Q3",question="Which fixed information blocks transfer best within the available ten heats?",panels=["two gases normalized to their own oxygen baselines"],claim="High dimensionality does not guarantee additional predictive information",height_mm=105),
     dict(id="result_q3_cross_domain",q="Q3",question="Does within-domain LOHO imply transfer to the other prefix/grid domain?",panels=["CO2 domain ratios","CO domain ratios"],claim="Transfer is asymmetric and optical-only unstable; no hardware-cause inference",height_mm=80),
    ]
    save(STAGE/"logs/figure_contracts_phase1.json",dict(status="PREPARED_NOT_VISUALLY_ACCEPTED",figures=contracts,
         sources=sources,backend="MATLAB",target_width_mm=160,planned_font_pt=8,
         source_sha256=digest(__file__),seconds=time.perf_counter()-start))
    print(dict(status="prepared",figures=len(contracts),raw_flare_heat=h["heat"],time_s=h["time_s"][i]),flush=True)


if __name__=="__main__":main()
