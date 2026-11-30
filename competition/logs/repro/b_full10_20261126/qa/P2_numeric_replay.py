"""Independent saved-output QA. Writes only the QA receipt, never model outputs."""
from pathlib import Path
import json, hashlib, datetime, sys
import numpy as np
import pandas as pd
from scipy.interpolate import BSpline, PPoly

ROOT=Path(__file__).resolve().parents[5]
R=ROOT/'competition/logs/repro/b_full10_20261126'
Q=R/'qa'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def close(a,b,atol=1e-9):
    assert np.shape(a)==np.shape(b), (np.shape(a),np.shape(b))
    assert np.allclose(a,b,rtol=1e-12,atol=atol), np.max(np.abs(np.asarray(a)-np.asarray(b)))
index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
heats={}
for h in index:
    p=ROOT/h['path']; assert sha(p)==h['sha256']
    heats[h['heat']]={k:v.copy() for k,v in np.load(p).items()}
IDS=set(heats)
STUDIES={'causal_coarse_v1':['study','family','budget','horizon_s','training_policy'],
 'featurebank93_v1':['study','family','budget','horizon_s','training_policy'],
 'fusion_fixed_v1':['budget','strategy'],'clock_expanded_v2':['model'],
 'common_horizon_v1':['study','family','budget','horizon_s','training_policy'],
 'common_horizon_v2':['study','family','budget','horizon_s','training_policy']}

def volume(t,y):
    keep=np.diff(t)<=.500000001
    return float(np.sum((y[1:]+y[:-1])[keep]*np.diff(t)[keep]/2))

records=[];total_score_rows=0;total_pred_rows=0;max_numeric=0.
for folder,keys in STUDIES.items():
    run=json.loads((R/folder/'run.json').read_text(encoding='utf8'))
    assert run['status']=='complete' and not run.get('warnings',[])
    d=pd.read_csv(R/folder/'oof_predictions.csv'); tc='target_time_s' if 'target_time_s' in d else 'receipt_time_s'
    assert d.quality_keep.dtype==bool
    for heat,a in d.groupby('heat'):
        t=a[tc].to_numpy(); ii=np.rint(t/.5).astype(int)
        close(t,heats[heat]['time_s'][ii],atol=0)
        close(a.co2_true.to_numpy(),heats[heat]['co2_m3_s'][ii],atol=1e-12)
        close(a.co_true.to_numpy(),heats[heat]['co_m3_s'][ii],atol=1e-12)
        cut={'6C02057':376.,'6C02059':717.5}.get(heat,np.inf)
        assert np.array_equal(a.quality_keep.to_numpy(),t<cut)
        if 'origin_time_s' in a:
            close(a[tc].to_numpy()-a.origin_time_s.to_numpy(),a.horizon_s.to_numpy(),atol=0)
            assert np.all(a.origin_time_s>=0)
    ph=[];pool=[]
    for policy,a in d.groupby(keys,dropna=False):
        policy=policy if isinstance(policy,tuple) else (policy,)
        info=dict(zip(keys,policy)); assert set(a.heat)==IDS
        assert not a.duplicated(['heat',tc]).any()
        for ev in ['full','quality_masked']:
            b=a if ev=='full' else a[a.quality_keep]
            for gas,col in [('CO2','co2'),('CO','co')]:
                yy=b[col+'_true'].to_numpy(); pp=np.maximum(b[col+'_pred_raw'].to_numpy(),0); e=pp-yy
                pool.append(dict(**info,evaluation=ev,gas=gas,n=len(b),heats=10,
                    mae=np.sum(np.abs(e))/len(e),rmse=np.sqrt(np.sum(e*e)/len(e)),r2=1-np.sum(e*e)/np.sum((yy-yy.mean())**2)))
                for heat,c in b.groupby('heat'):
                    c=c.sort_values(tc); y=c[col+'_true'].to_numpy(); p=np.maximum(c[col+'_pred_raw'].to_numpy(),0); t=c[tc].to_numpy(); e=p-y
                    v=volume(t,y); pv=volume(t,p)
                    ph.append(dict(**info,evaluation=ev,gas=gas,heat=heat,n=len(c),mae=np.sum(abs(e))/len(e),
                        rmse=np.sqrt(np.sum(e*e)/len(e)),r2=1-np.sum(e*e)/np.sum((y-y.mean())**2),
                        absolute_relative_volume_error=abs(pv-v)/v,observed_volume_m3=v,predicted_volume_m3=pv))
    ph=pd.DataFrame(ph);pool=pd.DataFrame(pool)
    saved=pd.read_csv(R/folder/'per_heat_metrics.csv')
    jk=[k for k in keys if k in saved]+['evaluation','gas','heat']
    merged=ph.merge(saved,on=jk,validate='one_to_one',suffixes=('_qa','_saved'))
    assert len(merged)==len(saved)==len(ph)
    fields=['rmse','mae','r2','absolute_relative_volume_error']
    for field in fields:
        close(merged[field+'_qa'].to_numpy(),merged[field+'_saved'].to_numpy())
        max_numeric=max(max_numeric,float(np.max(abs(merged[field+'_qa']-merged[field+'_saved']))))
    macro=ph.groupby(keys+['evaluation','gas'],dropna=False,as_index=False).agg(mae=('mae','mean'),rmse=('rmse','mean'),r2=('r2','mean'),absolute_relative_volume_error=('absolute_relative_volume_error','mean'))
    savedmacro=pd.read_csv(R/folder/'macro_metrics.csv'); mk=[k for k in keys if k in savedmacro]+['evaluation','gas']
    mm=macro.merge(savedmacro,on=mk,validate='one_to_one',suffixes=('_qa','_saved')); assert len(mm)==len(macro)==len(savedmacro)
    for field in fields:close(mm[field+'_qa'].to_numpy(),mm[field+'_saved'].to_numpy())
    savedpool=pd.read_csv(R/folder/'pooled_point_metrics.csv'); pm=pool.merge(savedpool,on=keys+['evaluation','gas'],validate='one_to_one',suffixes=('_qa','_saved'));assert len(pm)==len(pool)==len(savedpool)
    for field in ['n','rmse','mae','r2']:close(pm[field+'_qa'].to_numpy(),pm[field+'_saved'].to_numpy())
    records.append(dict(study=folder,prediction_rows=len(d),per_heat_scores=len(ph),policies=len(pool)//4,truth_and_masks_match_raw=True,all_saved_macro_pooled_and_perheat_agree=True))
    total_score_rows+=len(ph);total_pred_rows+=len(d)
    if folder=='common_horizon_v1':old=d.copy()
    if folder=='common_horizon_v2':
        assert len(d)==371670
        inherited=d[d.budget!='oxygen'].reset_index(drop=True)
        assert list(old.columns)==list(inherited.columns) and len(old)==len(inherited)
        inherited_max=0.
        for col in old:
            if pd.api.types.is_numeric_dtype(old[col]) and old[col].dtype!=bool:
                same=old[col].isna() & inherited[col].isna(); a=old.loc[~same,col].to_numpy();b=inherited.loc[~same,col].to_numpy();close(a,b,atol=1e-12)
                if len(a):inherited_max=max(inherited_max,float(np.max(abs(a-b))))
            else:assert old[col].fillna('NA').equals(inherited[col].fillna('NA')),col
        for H,a in d.groupby('horizon_s'):
            assert set(a.budget)=={'oxygen','process','optical','fusion','training_mean'}
            reference=None
            for budget,b in a.groupby('budget'):
                support=b[['heat','target_time_s']].sort_values(['heat','target_time_s']).reset_index(drop=True)
                assert len(support)==12389
                if reference is None:reference=support
                else:pd.testing.assert_frame_equal(reference,support)
        mean=d[d.budget=='training_mean']
        for (H,held),b in mean.groupby(['horizon_s','heat']):
            train=d[(d.horizon_s==H)&(d.budget=='oxygen')&(d.heat!=held)]
            for col in ['co2','co']:close(b[col+'_pred_raw'].to_numpy(),np.full(len(b),train[col+'_true'].mean()),atol=1e-12)

# Ten-heat oxygen replay and the exact objective normalization are checked from saved coefficients.
diag=json.loads((R/'oxygen_replay_v1/solver_diagnostics.json').read_text(encoding='utf8'));oxygen=[]
for rec in diag:
    h=rec['heat'];v=heats[h];t=v['time_s'];c=v['oxygen_m3'];z=np.load(R/'oxygen_replay_v1'/f'oxygen_spline_{h}.npz')
    s=BSpline(z['knots'],z['coefficients'],int(z['degree']),extrapolate=False);p=s.antiderivative();cf=c[0]+p(t)-p(t[0]);q=s(t)
    scale=max(np.median(np.diff(c)[np.diff(c)>0]),.01);close(np.array([scale,scale/.5]),np.array([rec['scale_c'],rec['scale_q']]))
    e=(cf-c)/scale;delta=1.345;rho=np.where(abs(e)<=delta,e*e/2,delta*(abs(e)-delta/2));xi=z['coefficients']/(scale/.5);d2=np.diff(xi,n=2)
    objective=np.mean(rho)+rec['penalty']/(2*len(d2))*np.sum(d2*d2)
    close(np.array([objective]),np.array([rec['objective_history'][-1]]),atol=1e-10)
    assert rec['solver_status']>0 and rec['irls_iterations']<30 and np.min(s(np.linspace(t[0],t[-1],2*len(t)-1)))>=-1e-10
    signals=pd.read_csv(R/'oxygen_replay_v1/selected_oxygen_signals.csv');a=signals[signals.heat==h]
    close(cf,a.oxygen_fitted_m3.to_numpy());close(q,a.flow_m3_s.to_numpy())
    oxygen.append(dict(heat=h,objective=objective,objective_saved=rec['objective_history'][-1],coefficient_count=len(z['coefficients'])))

# Gas reconstruction and positive integrals are verified by independent positive-piece quadrature.
from scipy.integrate import quad
gassignals=pd.read_csv(R/'gas_offline_v1/offline_signals.csv');assert len(gassignals)==13589
gas_integrals=[]
for heat,v in heats.items():
    a=gassignals[gassignals.heat==heat];t=v['time_s'];close(a.time_s.to_numpy(),t,atol=0)
    for gas,col in [('CO2','co2'),('CO','co')]:
        close(a[col+'_raw'].to_numpy(),v[col+'_m3_s'],atol=1e-12)
        z=np.load(R/'gas_offline_v1'/f'gas_spline_{heat}_{gas}.npz');s=BSpline(z['knots'],z['coefficients'],int(z['degree']),extrapolate=False)
        close(np.maximum(s(t),0),a[col+'_fit'].to_numpy())
        pp=PPoly.from_spline(s);roots=pp.roots(extrapolate=False);roots=roots[np.isfinite(roots)];knots=np.unique(np.r_[t[0],t[-1],pp.x[(pp.x>t[0])&(pp.x<t[-1])],roots[(roots>t[0])&(roots<t[-1])]])
        # Four-point Gauss-Legendre is exact for each cubic positive piece.
        nodes,weights=np.polynomial.legendre.leggauss(4);left=knots[:-1];right=knots[1:];mid=(left+right)/2;rad=(right-left)/2
        val=np.sum(rad*np.sum(weights[None,:]*np.maximum(s(mid[:,None]+rad[:,None]*nodes[None,:]),0),axis=1))
        close(np.array([val]),np.array([a['G_'+col+'_m3'].iloc[-1]]),atol=1e-7)
        gas_integrals.append(dict(heat=heat,gas=gas,independent_volume_m3=float(val)))

# Every onset forecast is reconstructed without calling the author's fitting helper.
onset=pd.read_csv(R/'onset_local_v1/onset_predictions.csv');assert len(onset)==450;onset_diff=0.
for (origin,th),a in onset.groupby(['origin_s','threshold_m3_s']):
    qs={};ts={}
    for heat,v in heats.items():
        take=v['time_s']<=origin;t=v['time_s'][take];c=v['oxygen_m3'][take];qs[heat]=float(np.sum((t-t.mean())*(c-c.mean()))/np.sum((t-t.mean())**2));ts[heat]=float(v['time_s'][np.flatnonzero(v['co2_m3_s']>=th)[0]])
    for _,row in a.iterrows():
        train=sorted(IDS-{row.heat});x=1/np.array([qs[h] for h in train]);y=np.array([ts[h] for h in train])
        if row.model=='constant':coef=np.array([y.mean(),0.])
        elif row.model=='progress':coef=np.array([0.,max(0,float(x@y/(x@x)))])
        else:
            M=np.column_stack([np.ones(len(x)),x]);cand=[np.array([y.mean(),0.]),np.array([0.,max(0,float(x@y/(x@x)))]),np.array([0.,0.])];un=np.linalg.lstsq(M,y,rcond=None)[0]
            if (un>=0).all():cand.append(un)
            coef=min(cand,key=lambda b:np.sum((M@b-y)**2))
        prediction=coef[0]+coef[1]/qs[row.heat];onset_diff=max(onset_diff,abs(prediction-row.prediction_s));close(np.array([prediction,ts[row.heat],qs[row.heat]]),np.array([row.prediction_s,row.truth_s,row.early_q_m3_s]))
        assert set(row.training_heats.split(';'))==IDS-{row.heat}

# Training provenance and expert budgets.
choices=json.loads((R/'causal_coarse_v1/choices.json').read_text(encoding='utf8'))
for c in choices:assert set(c['training_heats'])==IDS-{c['heat']}
clock=json.loads((R/'clock_expanded_v2/choices.json').read_text(encoding='utf8'));assert len(clock)==10
for c in clock:assert set(c['training_heats'])==IDS-{c['heat']} and len(c['all_candidates'])==24
costs=json.loads((R/'fusion_fixed_v1/costs.json').read_text(encoding='utf8'));assert len(costs)==160
for c in costs:
    assert set(c['training_heats'])==IDS-{c['heat']}
    assert c['models_per_gas']==(9 if c['strategy'].startswith('experts') else 1)
    assert c['total_rounds_per_gas']==c['models_per_gas']*c['rounds_per_model']

# Frozen prelabel scores remain the exact already audited predictions/truth pair.
frozen=json.loads((R/'frozen_prelabel_check.json').read_text(encoding='utf8'))
assert sha(ROOT/frozen['prediction_source'])==frozen['prediction_sha256']=='e56a2c344442f3f3c401c0a8773849f28a2597f81d9cbe186dd25a0ebd153000'
assert sha(ROOT/frozen['truth_source'])==frozen['truth_sha256']
out=dict(status='PASS',checked_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),script_sha256=sha(__file__),studies=records,total_prediction_rows=total_pred_rows,total_perheat_metric_rows=total_score_rows,maximum_perheat_metric_difference=max_numeric,common_v1_inherited_max_difference=inherited_max,oxygen_objectives=oxygen,gas_positive_piece_quadrature=gas_integrals,onset_predictions_reestimated=450,onset_max_prediction_difference=onset_diff,outer_choices_verified=len(choices),clock_choices_verified=10,fusion_budget_rows_verified=160,prelabel_hashes_unchanged=True,not_checked='Does not independently refit every learned model; saved prediction/metric, model-contract and output-integrity replay only. Report tables/formula prose and final visual acceptance are separate.')
(Q/'P2_numeric_replay.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in out.items() if k not in ['oxygen_objectives','gas_positive_piece_quadrature']},ensure_ascii=False,indent=2))
