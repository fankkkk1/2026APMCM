"""Matched raw-grid gas gaps and exact integration of a nonnegative GCV spline.

This is an offline reconstruction baseline; it is never a Q3 feature source.
"""
import argparse
import time
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import make_smoothing_spline,make_interp_spline,PchipInterpolator,PPoly
from scipy.stats import spearmanr
from threadpoolctl import threadpool_limits
from refinement_common import OLD,DT,load_heats,output_dir,save,digest,quality_mask
from refinement_counter import gap
from gas_quality import clean_gas


def positive_primitive(spline,t):
    """Integrate max(0,spline) by roots and the exact polynomial primitive."""
    pp=PPoly.from_spline(spline);lo=float(t[0]);hi=float(t[-1])
    roots=pp.roots(extrapolate=False);roots=roots[np.isfinite(roots)]
    breaks=np.unique(np.r_[lo,hi,roots[(roots>lo)&(roots<hi)],
                           pp.x[(pp.x>lo)&(pp.x<hi)]])
    active=spline((breaks[:-1]+breaks[1:])/2)>0;primitive=spline.antiderivative()
    areas=np.maximum(0,np.diff(primitive(breaks))*active);sums=np.r_[0,np.cumsum(areas)]
    index=np.clip(np.searchsorted(breaks,t,side='right')-1,0,len(active)-1)
    value=sums[index]+active[index]*(primitive(t)-primitive(breaks[index]))
    if value[0]!=0 or np.min(np.diff(value))<-1e-8:raise AssertionError('Nonmonotone gas integral')
    return value,breaks,active


def smoke():
    t=np.linspace(0,10,41);y=(t-5)**3
    # An exact cubic fixture must use a polynomial-reproducing boundary rule;
    # a natural smoothing spline would impose different endpoint derivatives.
    s=make_interp_spline(t,y,k=3);G,b,a=positive_primitive(s,t)
    expected=np.maximum(t-5,0)**4/4
    e=float(np.max(abs(G-expected)))
    assert e<1e-7
    h=next(h for h in load_heats() if h['heat']=='6C02059');t=h['time_s'];y=h['gas'][:,0]
    hidden=gap(len(t),.4);keep=~hidden
    s=make_smoothing_spline(t[keep],y[keep]);z=y.copy();z[hidden]+=10000
    s2=make_smoothing_spline(t[keep],z[keep]);err=float(np.max(abs(s(t)-s2(t))))
    assert err==0
    print(dict(status='PASS',positive_cubic_integral_max_error=e,hidden_gas_mutation_error=err,
               code_sha256=digest(__file__)),flush=True)


def evaluate(out):
    start=time.perf_counter();rows=[];signals=[];numerics=[];relations=[];slopes=[];notes=[]
    oxygen=pd.read_csv(OLD/'oxygen_smoothing_cv_v1/selected_oxygen_signals.csv')
    for h in load_heats():
        t=h['time_s'];n=len(t);values={};qm=quality_mask(h['heat'],t)
        for j,gas in enumerate(['CO2','CO']):
            y=h['gas'][:,j]
            for fraction in [.2,.4,.6,.8]:
                hidden=gap(n,fraction);keep=~hidden
                y_kept,_,_=clean_gas(t[keep],y[keep])
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter('always');s=make_smoothing_spline(t[keep],y_kept)
                notes.extend(str(w.message) for w in caught)
                predictions={'linear':np.interp(t[hidden],t[keep],y_kept),
                    'PCHIP':PchipInterpolator(t[keep],y_kept,extrapolate=False)(t[hidden]),
                    'GCV_nonnegative':s(t[hidden])}
                for model,raw in predictions.items():
                    p=np.maximum(raw,0);e=p-y[hidden]
                    rows.append(dict(heat=h['heat'],gas=gas,model=model,fraction=fraction,
                        n_hidden=int(hidden.sum()),rmse=float(np.sqrt(np.mean(e*e))),
                        mae=float(np.abs(e).mean()),negative_raw_fraction=float(np.mean(raw<0))))
            y_clean,_,_=clean_gas(t,y)
            s=make_smoothing_spline(t,y_clean);g=np.maximum(s(t),0);G,breaks,active=positive_primitive(s,t)
            fine=np.linspace(t[0],t[-1],round((t[-1]-t[0])/.05)+1)
            numerical=float(np.trapezoid(np.maximum(s(fine),0),fine))
            numerics.append(dict(heat=h['heat'],gas=gas,exact_volume_m3=float(G[-1]),
                grid_005_volume_m3=numerical,integration_discrepancy_m3=abs(numerical-G[-1]),
                min_flow=float(g.min()),positive_segments=int(active.sum())))
            np.savez_compressed(out/f"gas_spline_{h['heat']}_{gas}.npz",knots=s.t,coefficients=s.c,
                degree=s.k,positive_breaks=breaks,positive_active=active)
            values[gas]=g;values['G_'+gas]=G
        cdata=oxygen[oxygen.heat==h['heat']]
        assert np.array_equal(cdata.time_s.to_numpy(),t)
        C=cdata.oxygen_fitted_m3.to_numpy();q=cdata.flow_m3_s.to_numpy()
        signals.append(pd.DataFrame(dict(heat=h['heat'],time_s=t,C_m3=C,q_m3_s=q,
            co2_raw=h['gas'][:,0],co_raw=h['gas'][:,1],co2_fit=values['CO2'],co_fit=values['CO'],
            G_co2_m3=values['G_CO2'],G_co_m3=values['G_CO'],quality_keep=qm)))
        for evaluation,mask in [('full',np.ones(n,dtype=bool)),('quality_masked',qm)]:
            for variable in ['CO2','CO','G_CO2','G_CO']:
                yy=values[variable][mask];cc=C[mask]
                relations.append(dict(heat=h['heat'],evaluation=evaluation,variable=variable,
                    pearson=float(np.corrcoef(cc,yy)[0,1]),spearman=float(spearmanr(cc,yy).statistic)))
            for lo,hi in [(600,2800),(800,2400),(1000,2200)]:
                selected=mask&(C>=lo)&(C<=hi)
                for gas in ['CO2','CO']:
                    M=np.column_stack([np.ones(selected.sum()),C[selected]]);yy=values['G_'+gas][selected]
                    coeff=np.linalg.lstsq(M,yy,rcond=None)[0];res=M@coeff-yy
                    slopes.append(dict(heat=h['heat'],evaluation=evaluation,gas=gas,C_lo=lo,C_hi=hi,
                        slope=float(coeff[1]),r2=float(1-np.sum(res*res)/np.sum((yy-yy.mean())**2))))
        print('gas reconstruction complete',h['heat'],flush=True)
    table=pd.DataFrame(rows);table.to_csv(out/'block_metrics.csv',index=False)
    perheat=table.groupby(['heat','gas','model'],as_index=False)[['rmse','mae']].mean()
    perheat.to_csv(out/'per_heat_metrics.csv',index=False)
    perheat.groupby(['gas','model'],as_index=False)[['rmse','mae']].mean().to_csv(out/'macro_metrics.csv',index=False)
    pd.concat(signals,ignore_index=True).to_csv(out/'offline_signals.csv',index=False)
    pd.DataFrame(numerics).to_csv(out/'integration_checks.csv',index=False)
    pd.DataFrame(relations).to_csv(out/'oxygen_relations.csv',index=False)
    pd.DataFrame(slopes).to_csv(out/'stage_slopes.csv',index=False)
    save(out/'run.json',dict(status='complete' if not notes else 'warnings_need_review',
        seconds=time.perf_counter()-start,warnings=sorted(set(notes)),code_sha256=digest(__file__),
        scope='Offline nonnegative GCV baseline and matched observed-grid gaps, not physical clean-gas truth'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['smoke','evaluate']);p.add_argument('--output');a=p.parse_args()
    with threadpool_limits(limits=4):
        if a.mode=='smoke':smoke()
        else:evaluate(output_dir(a.output))
