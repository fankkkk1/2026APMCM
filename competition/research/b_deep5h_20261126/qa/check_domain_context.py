"""Read-only independent domain/context and conditional-derivation component."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, time
import numpy as np
import pandas as pd

QA=Path(__file__).resolve().parent; STAGE=QA.parent; ROOT=STAGE.parents[2]
R=STAGE/'results'; OUT=QA/'domain_context_numeric_v2'; OUT.mkdir(exist_ok=False)
start=time.perf_counter(); inputs={}


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bind(p):
    p=Path(p); inputs[str(p.relative_to(ROOT))]=sha(p); return p
def js(p): return json.loads(bind(p).read_text(encoding='utf8'))
def read(p): return pd.read_csv(bind(p),float_precision='round_trip')
def compare(a,b,keys,name):
    assert set(a.columns)==set(b.columns), name
    aa=a.sort_values(keys).reset_index(drop=True);bb=b.sort_values(keys).reset_index(drop=True)[aa.columns]
    pd.testing.assert_frame_equal(aa,bb,check_dtype=False,check_exact=False,rtol=1e-10,atol=1e-9)
    bb.to_csv(OUT/name,index=False)


for study,script in [('measurement_domain_v1','audit_measurement_domain.py'),('inherited_context_v1','inherit_context.py')]:
    run=js(R/study/'run.json'); assert run['status']=='complete'
    assert sha(bind(STAGE/'src'/script))==run['source_sha256']
    assert sha(bind(R/study/'executed_sources'/script))==run['source_sha256']
    for record in run['inputs']: assert sha(bind(ROOT/record['path']))==record['sha256']

index=js(ROOT/'competition/data/derived/B_2026_updated_20261126/index.json')
heats=[]
for row in index:
    path=ROOT/row['path'];bind(path)
    with np.load(path) as z:
        h={k:z[k].copy() for k in ['time_s','wavelength_nm','intensity','oxygen_m3','co2_m3_s','co_m3_s']}
    h.update(heat=row['heat'],attachment=row['attachment']);heats.append(h)
assert len(heats)==10

axes=[];rows=[];spectral=[]
for h in heats:
    w=h['wavelength_nm']; x=h['intensity']; n=len(w)
    assert x.shape==(len(h['time_s']),2047) and n==2047
    assert np.isfinite(x).all() and np.isfinite(w).all() and np.all(np.diff(w)>0)
    for j,a in enumerate(axes):
        if np.array_equal(a,w): axis=j+1; break
    else: axes.append(w.copy());axis=len(axes)
    d=w[1:]-w[:-1]; cap=x==65535; frame=cap.sum(1); broad=frame>=205
    total=int(np.count_nonzero(cap)); broadtotal=int(np.count_nonzero(cap[broad]))
    r=dict(attachment=h['attachment'],heat=h['heat'],axis_group=axis,frames=x.shape[0],channels=n,
        first_nm=w[0],last_nm=w[-1],step_min_nm=d.min(),step_median_nm=np.median(d),step_max_nm=d.max(),
        mean_step_nm=(w[-1]-w[0])/(n-1),nonuniform_step_range_nm=d.max()-d.min(),
        cap_nodes=total,cap_frames=int(np.count_nonzero(frame)),broad_cap_frames=int(np.count_nonzero(broad)),
        capped_nodes_in_broad_frames=broadtotal,broad_share_of_cap_nodes=broadtotal/total if total else np.nan,
        max_capped_channels_in_frame=int(frame.max()),fully_capped_columns=int(np.count_nonzero(cap.all(0))),
        first_three_columns_equal=bool(np.all(x[:,0]==x[:,1]) and np.all(x[:,0]==x[:,2])))
    for label,lo,hi in [('K_candidate',763,772),('Na_candidate',586,592),('visible_continuum',450,550),('long_continuum',800,1000)]:
        r[label+'_cap_nodes']=int(np.count_nonzero(cap[:,(w>=lo)&(w<=hi)]))
    rows.append(r)
    spectral.extend(dict(heat=h['heat'],wavelength_nm=wv,cap_count=int(count)) for wv,count in zip(w,cap.sum(0)))
audit=pd.DataFrame(rows)
compare(read(R/'measurement_domain_v1/wavelength_and_cap_audit.csv'),audit,['attachment'],'wavelength_and_cap_audit_recomputed.csv')
compare(read(R/'measurement_domain_v1/cap_counts_by_wavelength.csv'),pd.DataFrame(spectral),['heat','wavelength_nm'],'cap_counts_by_wavelength_recomputed.csv')
assert len(axes)==2 and np.all(audit.nonuniform_step_range_nm>.08)

# Independently solve the two-variable nonnegative event regression by candidates.
def fit_nonnegative(x,y,model):
    if model=='constant': return np.array([float(y.mean()),0.])
    k=max(float(x@y/(x@x)),0)
    if model=='progress': return np.array([0.,k])
    xc=x-x.mean();yc=y-y.mean()
    slope=float(xc@yc/(xc@xc));offset=float(y.mean()-slope*x.mean())
    candidates=[np.array([0.,k]),np.array([max(float(y.mean()),0),0.]),np.array([0.,0.])]
    if offset>=0 and slope>=0:candidates.append(np.array([offset,slope]))
    return min(candidates,key=lambda v:float(np.sum((v[0]+v[1]*x-y)**2)))


events=[];pred=[]
for origin in [5.,10.,15.]:
    qs=[]
    for h in heats:
        mask=h['time_s']<=origin;t=h['time_s'][mask];c=h['oxygen_m3'][mask]
        assert t[-1]==origin
        qs.append(float((t-t.mean())@(c-c.mean())/((t-t.mean())@(t-t.mean()))))
    qs=np.array(qs);assert (qs>0).all()
    for threshold in [.5,1.,2.,3.,5.]:
        indices=[np.flatnonzero(h['co2_m3_s']>=threshold)[0] for h in heats]
        onset=np.array([h['time_s'][i] for h,i in zip(heats,indices)])
        assert np.all(onset>origin)
        for j,h in enumerate(heats):
            progress=float(h['oxygen_m3'][indices[j]]-h['oxygen_m3'][0])
            events.append(dict(heat=h['heat'],origin_s=origin,threshold_m3_s=threshold,onset_s=onset[j],
                early_q_m3_s=qs[j],onset_progress_m3=progress,forbidden_event_derived_q=progress/onset[j]))
            train=np.arange(10)!=j
            for model in ['constant','progress','offset_progress']:
                tau,k=fit_nonnegative(1/qs[train],onset[train],model);estimate=tau+k/qs[j]
                pred.append(dict(heat=h['heat'],origin_s=origin,threshold_m3_s=threshold,model=model,
                    tau_on_s=tau,k_on_m3=k,prediction_s=estimate,truth_s=onset[j],error_s=estimate-onset[j],
                    early_q_m3_s=qs[j],extrapolation=bool(qs[j]<qs[train].min() or qs[j]>qs[train].max()),
                    prediction_before_origin=bool(estimate<origin),training_heats=';'.join(v['heat'] for i,v in enumerate(heats) if i!=j)))
events=pd.DataFrame(events);pred=pd.DataFrame(pred)
assert len(events)==150 and len(pred)==450
compare(read(R/'inherited_context_v1/replayed_onset_events.csv'),events,['heat','origin_s','threshold_m3_s'],'onset_events_recomputed.csv')
keys=['heat','origin_s','threshold_m3_s','model']
compare(read(R/'inherited_context_v1/replayed_onset_predictions.csv'),pred,keys,'onset_predictions_recomputed.csv')
compare(read(ROOT/'competition/logs/repro/b_full10_20261126/onset_local_v1/onset_predictions.csv'),pred,keys,'onset_frozen_predictions_recomputed.csv')
macro=[]
for (origin,threshold,model),g in pred.groupby(['origin_s','threshold_m3_s','model']):
    assert len(g)==10
    macro.append(dict(origin_s=origin,threshold_m3_s=threshold,model=model,mae_s=float(np.abs(g.error_s).mean()),
        max_abs_error_s=float(np.abs(g.error_s).max()),extrapolated_heats=int(g.extrapolation.sum()),
        before_origin_predictions=int(g.prediction_before_origin.sum())))
macro=pd.DataFrame(macro)
compare(read(R/'inherited_context_v1/replayed_onset_macro.csv'),macro,['origin_s','threshold_m3_s','model'],'onset_macro_recomputed.csv')
compare(read(R/'inherited_context_v1/early_flow_origin_sensitivity.csv'),macro[macro.threshold_m3_s==1],['origin_s','model'],'early_flow_origin_sensitivity_recomputed.csv')
desc=[]
for threshold,g in events[events.origin_s==10].groupby('threshold_m3_s'):
    x=1/g.early_q_m3_s.to_numpy();y=g.onset_s.to_numpy()
    desc.append(dict(threshold_m3_s=threshold,k_on_m3=float(x@y/(x@x)),mean_onset_progress_m3=float(g.onset_progress_m3.mean()),
        early_flow_min=float(g.early_q_m3_s.min()),early_flow_max=float(g.early_q_m3_s.max()),
        note='Descriptive all-ten fit, not another held-out score or physical transport estimate'))
compare(read(R/'inherited_context_v1/onset_descriptive_progress_scale.csv'),pd.DataFrame(desc),['threshold_m3_s'],'onset_descriptive_progress_scale_recomputed.csv')

oldbase=ROOT/'competition/logs/repro/b_full10_20261126/onset_local_v1'
copies={'onset_macro.csv':oldbase/'onset_macro.csv','local_profile_summary.csv':oldbase/'local_profile_summary.csv',
    'saturation_iteration_budget_inherited.csv':ROOT/'competition/logs/repro/b_refinement_20261126_1011/saturation_budget_v1/budget_metrics.csv',
    'prelabel_all_scores_inherited.csv':ROOT/'competition/results/b_full10_20261126/prelabel_frozen_prediction_validation.csv'}
for dest,source in copies.items(): assert sha(bind(R/'inherited_context_v1'/dest))==sha(bind(source))
local=read(R/'inherited_context_v1/local_profile_summary.csv');lookup={(r['heat'],r['gas'],r['trend_degree']):r for r in local.to_dict('records')};pairs=[]
for heat,gas in sorted({(r['heat'],r['gas']) for r in local.to_dict('records')}):
    a,b=lookup[heat,gas,1],lookup[heat,gas,2];row=dict(heat=heat,gas=gas)
    for key in ['best_tau_s','best_T_s','best_condition','K','gain_vs_trend']:
        row[key+'_linear_trend']=a[key];row[key+'_quadratic_trend']=b[key]
    row.update(absolute_tau_change_s=abs(a['best_tau_s']-b['best_tau_s']),gain_sign_changed=bool(np.sign(a['K'])!=np.sign(b['K'])));pairs.append(row)
pairs=pd.DataFrame(pairs)
compare(read(R/'inherited_context_v1/inherited_local_trend_choice_changes.csv'),pairs,['heat','gas'],'local_trend_changes_recomputed.csv')
budget=read(R/'inherited_context_v1/saturation_iteration_budget_inherited.csv')
assert len(budget)==18 and budget.groupby(['heat','case']).size().eq(3).all()
assert set(budget.budget)=={20,100,300} and not budget.converged.any() and budget.final_bound_violations.eq(0).all()
assert budget.loc[budget['case']=='natural','clipped_only_relative_l2'].isna().all()
assert budget.loc[budget['case']!='natural','clipped_only_relative_l2'].notna().all()
sat_source=bind(ROOT/'competition/src/b/refinement_saturation_budget.py');sattext=sat_source.read_text(encoding='utf8')
assert "error=pred[sat]-raw[sat]" in sattext and "clipped_only_relative_l2=float(np.linalg.norm(error)/den)" in sattext
nat=budget[budget['case']=='natural'];growth=[]
for heat,g in nat.groupby('heat'):
    a=g.set_index('budget');growth.append(dict(heat=heat,peak20=float(a.loc[20,'maximum_prediction']),
        peak100=float(a.loc[100,'maximum_prediction']),peak300=float(a.loc[300,'maximum_prediction']),
        converged300=bool(a.loc[300,'converged']),quantity='Inherited model maximum, not observed/verified latent true peak'))

# Conditional math checks are analytic/constructed, explicitly not new observations.
clarification=bind(STAGE/'机理与评价口径澄清.md')
proofs=[
    dict(section=1,status='PASS_CONDITIONAL',basis='min(M+A,M)=M for all A>=0; finite isolated samples allow continuous nonnegative local tents of arbitrary height. Node lower bound does not imply interpolation-surface lower bound.'),
    dict(section=2,status='PASS_CONDITIONAL',basis='Missing factor rows are unconstrained by observed rows; if observed rank>r exact preservation is infeasible. Linear W distributes across the retained-row SVD factor product; clipping/observed-node restoration can raise complete rank.'),
    dict(section=3,status='PASS_CONDITIONAL',basis='Nonnegative B-spline basis and coefficients imply q>=0. A triangular pulse of area dC and peakA has width2*dC/A; asA grows its support fits inside an observation interval without changing cumulative endpoints.'),
    dict(section=4,status='PASS_CONDITIONAL',basis='Inverse progress identity integrates q=dCa/dt; constant positive q gives delay=tau0+k/q. Requires the same cumulative curve/derivative, available history and stated generalized inverse; raw-counter clock is not automatically identical to a smoothed-q clock.'),
    dict(section=5,status='PASS_CONDITIONAL',basis='For kprime=k+delta and Fprime(z)=F(z+delta), substitution yields identical output on common feasible support. Translation-closed free response assumption and optical-model non-extension are explicit.'),
    dict(section=6,status='PASS_CONDITIONAL',basis='Transfer ratio phase is -w*tau-atan(w*Tg)+atan(w*Tf). Advancing target byH adds+w*H, yielding low-frequencyH=tau+Tg-Tf; no nonlinear-regression optimum theorem is claimed.'),
    dict(section=7,status='PASS_CONDITIONAL',basis='Chain rule gives dG/dC=g/q whereq>0 and inverse is meaningful. Uniform[0,1] moment calculation yieldscorr(t,t²)=sqrt(15)/4. Full-period sine has zero integral but RMS|A|/sqrt2.'),
    dict(section=8,status='PASS_SCOPE',basis='Recorded changes, independent units, nested selection, historical one-heat frozen scores and new-method developmental status remain distinct.'),
    dict(section=9,status='PASS_SCOPE',basis='Uses problem-definedm³/s gas andm³ oxygen units; missing physical balance/calibration variables and lack of validated control performance are explicit.')]
# Direct matrix identity check; constructed validation only.
rng=np.random.default_rng(39);Z=rng.normal(size=(11,7));_,_,vt=np.linalg.svd(Z,full_matrices=False);V=vt[:3].T
W=rng.normal(size=(4,11));projection_error=float(np.max(np.abs(W@(Z@V)@V.T-(W@Z)@(V@V.T))))
assert projection_error<1e-12
corr=(1/4-1/2*1/3)/np.sqrt((1/3-1/4)*(1/5-1/9))
assert abs(corr-np.sqrt(15)/4)<1e-14
for rel,expected in inputs.items():assert sha(ROOT/rel)==expected,('input drift',rel)
(OUT/'input_hashes.json').write_text(json.dumps(inputs,ensure_ascii=False,indent=2),encoding='utf8')
result=dict(status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
    seconds=time.perf_counter()-start,measurement=dict(heats=10,wavelength_rows=20470,unique_axes=2,
        axis_ranges=[dict(first=float(w[0]),last=float(w[-1]),step_min=float(np.diff(w).min()),step_max=float(np.diff(w).max())) for w in axes],
        cap_nodes=int(audit.cap_nodes.sum()),broad_frame_threshold_channels=205,broad_frames=int(audit.broad_cap_frames.sum()),
        capped_nodes_in_broad_frames=int(audit.capped_nodes_in_broad_frames.sum()),
        broad_share_of_all_cap_nodes=float(audit.capped_nodes_in_broad_frames.sum()/audit.cap_nodes.sum()),
        scope='Exact supplied nonuniform axes and recorded cap values; no calibration/hardware/censoring-cause proof'),
    onset=dict(actual_independent_event_rows=150,actual_independent_prediction_rows=450,macro_rows=45,
        early_flow_origins=[5,10,15],thresholds=[.5,1,2,3,5],models=['constant','progress','offset_progress'],
        independent_fit_method='Closed-form1D and enumerated2D nonnegative least-squares candidates; centered-covariance early slopes. Raw target onset is firstCO2threshold crossing.',
        source_fits='Each prediction trained on the other nine heats only',scope='Fixed-origin developmental onset prediction, not physical transport identification'),
    inherited=dict(byte_identical_copies=4,local_trend_pairs=len(pairs),maximum_tau_change_s=float(pairs.absolute_tau_change_s.max()),
        gain_sign_changed_pairs=int(pairs.gain_sign_changed.sum()),saturation_budget_rows=18,saturation_cases=6,
        saturation_budgets=[20,100,300],saturation_actual_reruns_in_this_QA=0,all300_not_converged=True,
        natural_model_peak_growth=growth,misnamed_field='clipped_only_relative_l2 is reconstruction error on artificially censored target nodes, not a clipped-only baseline. Natural truth is unknown/NA.',
        scope='Copied frozen FOPDT, saturation budget and prelabel tables; no new FOPDT/saturation replication claimed'),
    conditional_derivations=proofs,constructed_checks=dict(projection_identity_max_error=projection_error,uniform_t_t2_correlation=float(corr)),
    boundaries=['Useq=dCa/dt from the same clock cumulative curve for the integral identity; do not substitute a separately smoothedq without declaring a model change.',
        'Inherited fields/iterations are not new empirical runs; observed bounds and numerical convergence are not latent-truth validation.',
        'No new independent test set; all new ten-heat methods are developmental.'],
    scope='Measurement-domain/context and clarification component only; no new figures, final report, fullD or overallP2 accepted.')
(OUT/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
