"""Read-only model replay from actual ten-heat inputs into a new audit folder.

This entry never invokes historical fixed-output main functions. It recomputes
Q1 proposed/adopted nodes and Q2 fitted signals using the original definitions.
The audit is a reproduction check, not independent field validation.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import make_smoothing_spline,PPoly
from scipy.io import loadmat
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'competition/src/b/full10'))
from refinement_common import load_heats
from feasibility import oxygen_spline
from refinement_gas import positive_primitive
from gas_quality import clean_gas

BOUNDARY=ROOT/'competition/paper/full10_second_draft_20261127_q1_resolved/src/q1_boundary_resolution.py'
spec=importlib.util.spec_from_file_location('frozen_boundary_audit',BOUNDARY)
boundary=importlib.util.module_from_spec(spec);spec.loader.exec_module(boundary)

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,r):Path(p).write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf8')

def independent_positive_integral(spline,t):
    """Integrate each positive local polynomial analytically, using PPoly roots."""
    pp=PPoly.from_spline(spline)
    roots=pp.roots(extrapolate=False);roots=roots[np.isfinite(roots)]
    breaks=np.unique(np.r_[t[0],t[-1],pp.x[(pp.x>t[0])&(pp.x<t[-1])],roots[(roots>t[0])&(roots<t[-1])]])
    total=0.
    for lo,hi in zip(breaks[:-1],breaks[1:]):
        mid=(lo+hi)/2
        if spline(mid)<=0:continue
        index=np.clip(np.searchsorted(pp.x,mid,side='right')-1,0,len(pp.x)-2)
        polynomial=np.polyint(pp.c[:,index]);base=pp.x[index]
        total+=np.polyval(polynomial,hi-base)-np.polyval(polynomial,lo-base)
    return float(total)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['minimal','full'],required=True)
    parser.add_argument('--part',choices=['q1','q2','all'],default='all');parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(HERE.resolve());out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();heats=load_heats();tests=heats[:1] if args.mode=='minimal' else heats
    context=boundary.ContextCheck(heats);records=[];notes=[]
    chosen=pd.read_csv(ROOT/'competition/logs/repro/b_full10_20261126/oxygen_replay_v1/diagnostics.csv')
    frozen=pd.read_csv(ROOT/'competition/logs/repro/b_full10_20261126/gas_offline_v1/offline_signals.csv')
    decisions=pd.read_csv(HERE/'results/q1_final_node_decisions.csv')
    with threadpool_limits(limits=2):
        for h in tests:
            row=dict(heat=h['heat'],input_path=h['path'],input_sha256=h['sha256'])
            t=h['time_s'];raw=h['intensity'];wave=h['wavelength_nm']
            if args.part in ['q1','all']:
                mask,replacement=boundary.propose(raw)
                at_boundary=np.minimum(np.arange(len(t)),len(t)-1-np.arange(len(t)))<15
                adopted,ledger=context.apply(h['heat'],raw,wave,mask,replacement,at_boundary)
                clean=np.where(adopted,replacement,raw)
                saved=loadmat(ROOT/'competition/paper/full10_fourth_draft_20261128/figure_inputs'/f"continuous_spectrum_{h['heat']}.mat")['repaired_intensity']
                difference=float(np.max(abs(clean-saved)));assert difference<1e-9,(h['heat'],difference)
                assert np.array_equal(clean[~adopted],raw[~adopted]) and np.array_equal(clean[raw==65535],raw[raw==65535])
                old=decisions[decisions.heat==h['heat']]
                assert len(old)==int(mask.sum()) and int(old.adopted.sum())==int(adopted.sum())
                np.savez_compressed(out/f"q1_nodes_{h['heat']}.npz",proposed_rc=np.column_stack(np.where(mask)),
                    adopted_rc=np.column_stack(np.where(adopted)),adopted_values=clean[adopted])
                row.update(q1_proposed=int(mask.sum()),q1_adopted=int(adopted.sum()),q1_capped=int((raw==65535).sum()),
                    q1_repaired_matrix_max_difference=difference)
                print('Q1 replay',h['heat'],'proposed',mask.sum(),'adopted',adopted.sum(),'elapsed',round(time.perf_counter()-started,2),flush=True)
            if args.part in ['q2','all']:
                params=chosen[chosen.heat==h['heat']].iloc[0];saved=frozen[frozen.heat==h['heat']]
                np.testing.assert_array_equal(saved.time_s,t)
                fit=oxygen_spline(t,h['oxygen_m3'],params.spacing_s,params.penalty)
                assert fit['iterations']<30 and fit['status']>0
                dense=np.linspace(t[0],t[-1],2*len(t)-1)
                assert np.min(fit['function'](dense))>=-1e-10 and np.min(np.diff(fit['c']))>=-1e-8
                cerror=float(np.max(abs(fit['c']-saved.C_m3.to_numpy())))
                qerror=float(np.max(abs(fit['q']-saved.q_m3_s.to_numpy())))
                assert cerror<1e-8 and qerror<1e-8
                gasrows=[]
                for j,gas in enumerate(['CO2','CO']):
                    y,_,repairs=clean_gas(t,h['gas'][:,j])
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter('always');s=make_smoothing_spline(t,y)
                    notes.extend(str(w.message) for w in caught)
                    G,_,_=positive_primitive(s,t);g=np.maximum(s(t),0)
                    gcolumn='co2_fit' if gas=='CO2' else 'co_fit';vcolumn='G_co2_m3' if gas=='CO2' else 'G_co_m3'
                    gerror=float(np.max(abs(g-saved[gcolumn].to_numpy())))
                    verror=float(np.max(abs(G-saved[vcolumn].to_numpy())))
                    independent=independent_positive_integral(s,t)
                    areaerror=abs(independent-G[-1])
                    assert gerror<1e-8 and verror<1e-7 and areaerror<1e-7,(h['heat'],gas,gerror,verror,areaerror)
                    gasrows.append(dict(gas=gas,flow_max_difference=gerror,integral_max_difference=verror,
                        independent_piecewise_polynomial_area_difference=areaerror))
                row.update(q2_counter_max_difference=cerror,q2_flow_max_difference=qerror,
                    q2_solver_status=fit['status'],q2_irls_iterations=fit['iterations'],q2_gases=gasrows)
                print('Q2 replay',h['heat'],'elapsed',round(time.perf_counter()-started,2),flush=True)
            records.append(row);save(out/'progress.json',dict(scope='Reproduction audit, not independent field validation',records=records,warnings=notes))
    if args.mode=='full' and args.part in ['q1','all']:
        assert sum(r['q1_proposed'] for r in records)==53 and sum(r['q1_adopted'] for r in records)==46
    report=dict(status='PASS' if not notes else 'REVIEW_WARNINGS',mode=args.mode,part=args.part,elapsed_s=time.perf_counter()-started,
        records=records,warnings=notes,script_sha256=sha(__file__),boundary_source_sha256=sha(BOUNDARY),
        scope='Actual input refit/reconstruction reproduction and mathematical integration checks; no new field observations.')
    save(out/'run.json',report);print('Completed reconstruction audit',args.mode,args.part,report['status'],flush=True)

if __name__=='__main__':main()
