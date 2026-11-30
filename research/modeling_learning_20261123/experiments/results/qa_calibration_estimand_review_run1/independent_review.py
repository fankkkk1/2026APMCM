"""Independent local-only QA. No installations, research, figures or large reruns."""
from pathlib import Path
import csv
from fractions import Fraction as F
import hashlib
import json
import math
import pstats
import statistics
from types import SimpleNamespace

import numpy as np
from scipy.integrate import quad
from scipy.special import stdtrit

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[2]
PROJECT=BASE.parents[1]
RESULTS=BASE/'experiments/results'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def close(a,b,rtol=1e-10,atol=1e-12):
    assert np.allclose(a,b,rtol=rtol,atol=atol),(a,b)
def response(p,t):return p[0]*np.exp(-p[1]*t)+p[2]
def complex_jac(p,t):
    out=[]
    for j in range(3):
        pc=np.asarray(p,dtype=complex).copy();pc[j]+=1e-30j
        out.append(np.imag(response(pc,t))/1e-30)
    return np.column_stack(out)

# Execute source definitions without import bytecode writes or its main entry.
ns={'__name__':'independent_calibration_module','__file__':str(BASE/'experiments/calibration_window_study.py')}
exec(compile((BASE/'experiments/calibration_window_study.py').read_text(encoding='utf-8'),ns['__file__'],'exec'),ns)
original=read(RESULTS/'calibration_window_run1/results.json')
replica=read(RESULTS/'qa_calibration_window_run1/results.json')
orig_design=original['design'].copy();rep_design=replica['design'].copy()
orig_design.pop('saved_before_computation_at_utc');rep_design.pop('saved_before_computation_at_utc')
assert orig_design==rep_design and original['windows']==replica['windows']
assert original['status']=='completed'
plan=original['design'];sigma=plan['noise_sd_m'];truth=np.array(plan['data_generator_only_parameters'])
assert plan['script_sha256']==digest(BASE/'experiments/calibration_window_study.py')
assert ns['analyze_window'].__code__.co_varnames[:5]==('t','y','sigma','starts','profile_k')
assert 'true' not in ns['analyze_window'].__code__.co_names

def bounded_ac(k,t,y):
    e=np.exp(-k*t);ec=e-e.mean();yc=y-y.mean()
    a=float(ec@yc/(ec@ec));c=float(y.mean()-a*e.mean())
    choices=[]
    if 0<=a<=10 and 0<=c<=10:choices.append((a,c))
    for c in [0.,10.]:choices.append((float(np.clip(e@(y-c)/(e@e),0,10)),c))
    for a in [0.,10.]:choices.append((a,float(np.clip(np.mean(y-a*e),0,10))))
    return min(((float(np.sum((a*e+c-y)**2)),a,c) for a,c in choices),key=lambda v:v[0])

window_checks={};noises=[];starts_by_window=[]
for name in ['short','long']:
    root=RESULTS/'calibration_window_run1'
    xy=np.loadtxt(root/f'{name}_observations.csv',delimiter=',',skiprows=1)
    ts,y=xy.T;r=original['windows'][name]
    assert digest(root/f'{name}_observations.csv')==r['source_csv_sha256']
    assert digest(root/f'{name}_conditional_profile.csv')==r['profile_csv_sha256']
    noises.append(y-response(truth,ts));starts_by_window.append([v['start'] for v in r['runs']])
    assert len(r['runs'])==24 and all(v['success'] and v['status']>0 for v in r['runs'])
    for v in r['runs']:
        p=np.array(v['parameters']);assert np.all(p>=ns['LOWER']-1e-8) and np.all(p<=ns['UPPER']+1e-8)
        close(float(np.sum((response(p,ts)-y)**2)),v['rss_m2'])
        close(max(float(np.max(ns['LOWER']-p)),float(np.max(p-ns['UPPER'])),0),v['maximum_bound_violation'])
    best_run=min(r['runs'],key=lambda v:v['rss_m2']);best=np.array(best_run['parameters'])
    close(best,[r['best_converged_parameters'][k] for k in ['A_m','k_per_s','C_m']])
    close(best_run['rss_m2'],r['best_converged_rss_m2'])
    close(math.sqrt(best_run['rss_m2']/30),r['rmse_on_calibration_m'])
    close(response(best,np.array([10.]))[0],r['prediction_at_10s_m'])
    jac_errors=[];unit_errors=[]
    for p in [truth,best,np.array([0.,1.,2.])]:
        j=complex_jac(p,ts);a=ns['jacobian'](p,ts)
        close(j,a,rtol=1e-12,atol=1e-13);jac_errors.append(float(np.max(np.abs(j-a))))
        pm=p.copy();pm[1]*=60;sm=ns['SCALES'].copy();sm[1]*=60
        unit_errors.append(float(np.max(np.abs(j*ns['SCALES']/sigma-complex_jac(pm,ts/60)*sm/sigma))))
    assert max(unit_errors)<1e-12
    j=complex_jac(best,ts)*ns['SCALES']/sigma
    s=np.linalg.svd(j,compute_uv=False)
    close(s,r['dimensionless_jacobian_singular_values_at_best'])
    close(s[0]/s[-1],r['dimensionless_jacobian_condition_at_best'])
    tol=max(j.shape)*np.finfo(float).eps*s[0]
    close(tol,r['rank_threshold']);assert np.count_nonzero(s>tol)==r['numerical_jacobian_rank_at_best']==3
    rows=list(csv.DictReader((root/f'{name}_conditional_profile.csv').open()))
    assert len(rows)==121
    prof=[];rss_errors=[]
    for row,k in zip(rows,plan['fixed_profile_k_grid']):
        row={key:float(v) for key,v in row.items()};close(row['k_per_s'],k)
        p=np.array([row['A_m'],k,row['C_m']])
        assert np.all(p>=ns['LOWER']-1e-8) and np.all(p<=ns['UPPER']+1e-8)
        rss=float(np.sum((response(p,ts)-y)**2));close(rss,row['rss_m2'])
        close(float(response(p,np.array([10.]))[0]),row['prediction_at_10s_m'])
        independently_best=bounded_ac(k,ts,y)[0]
        rss_errors.append(abs(rss-independently_best));assert abs(rss-independently_best)<1e-9
        prof.append(row)
    best_observed=min(r['best_converged_rss_m2'],min(p['rss_m2'] for p in prof))
    slack=30*sigma*sigma;close(slack,r['near_fit_rss_slack_m2'])
    assert r['best_converged_rss_m2']<=best_observed+slack
    near=[p for p in prof if p['rss_m2']<=best_observed+slack]
    assert len(near)==r['near_fit_profile_count']
    preds=[p['prediction_at_10s_m'] for p in near]+[r['prediction_at_10s_m']]
    close([min(preds),max(preds)],r['sampled_near_fit_prediction_at_10s_m_range'])
    at_best=bounded_ac(best[1],ts,y)
    assert abs(at_best[0]-r['best_converged_rss_m2'])<1e-9
    gradient=2*complex_jac(best,ts).T@(response(best,ts)-y)
    window_checks[name]={'all_24_candidates_and_121_profiles_checked':True,'maximum_complex_step_jacobian_error':max(jac_errors),
       'maximum_unit_conversion_jacobian_error':max(unit_errors),'maximum_profile_RSS_difference_from_edge_enumeration':max(rss_errors),
       'best_RSS':r['best_converged_rss_m2'],'RSS_gradient_at_best':gradient.tolist(),
       'near_fit_range':r['sampled_near_fit_prediction_at_10s_m_range'],'near_fit_profiles':len(near)}
close(noises[0],noises[1],rtol=0,atol=5e-16);assert starts_by_window[0]==starts_by_window[1]
assert not any(np.array_equal(np.array(v),truth) for v in starts_by_window[0])
# Failed solver objects must not have their unavailable x inspected.
class Failed:
    success=False;status=0;message='independent guard check';nfev=0
    @property
    def x(self):raise AssertionError('x inspected before unsuccessful status')
real_nonlin=ns['least_squares'];real_lin=ns['lsq_linear']
try:
    ns['least_squares']=lambda *a,**k:Failed()
    try:ns['analyze_window'](ts,y,sigma,np.array([[1.,1.,1.]]),np.array([1.]))
    except RuntimeError as e:assert str(e)=='No converged candidate; no fabricated fit'
    else:raise AssertionError('Expected nonconverged-candidate rejection')
    p=np.array([1.,1.,1.]);cost=float(np.sum((response(p,ts)-y)**2)/(2*sigma*sigma))
    ns['least_squares']=lambda *a,**k:SimpleNamespace(success=True,status=1,message='guard setup',nfev=1,x=p,cost=cost)
    ns['lsq_linear']=lambda *a,**k:Failed()
    try:ns['analyze_window'](ts,y,sigma,np.array([[1.,1.,1.]]),np.array([1.]))
    except RuntimeError as e:assert str(e)=='Conditional linear fit did not converge'
    else:raise AssertionError('Expected conditional failure rejection')
finally:ns['least_squares']=real_nonlin;ns['lsq_linear']=real_lin

e=read(RESULTS/'estimand_language_run1/results.json')
assert e==read(RESULTS/'qa_estimand_language_run1/results.json')
assert (F(0)+F(10))/2==5 and (F(0)+9*F(10))/10==9
p0=[F(1,10),F(4,5)];p1=[F(2,11),F(8,9)]
odds=lambda p:p/(1-p)
assert [odds(b)/odds(a) for a,b in zip(p0,p1)]==[F(2),F(2)]
marginal=odds(sum(p1)/2)/odds(sum(p0)/2)
assert marginal==F(583,414);close(float(marginal),e['conditional_marginal_odds']['marginal_or'])
normal_integral=quad(lambda w:math.exp(w-w*w/2)/math.sqrt(2*math.pi),-12,12,epsabs=1e-12,epsrel=1e-12)[0]
close(normal_integral,math.exp(.5));assert 1.5!=e['lognormal_targets']['mean']
archive=(BASE/'extracted/M23.txt').read_text(encoding='utf-8')
assert 'given (approximately)' in archive and '\\exp(\\hat{w}_{T+h|T})\\left[1 + \\frac{\\sigma_h^2}{2}\\right]' in archive
rng=np.random.default_rng(np.random.SeedSequence([20261123,8101]))
x=np.linspace(0,1,30);yy=1+2*x+rng.normal(0,.5,len(x));xc=x-x.mean()
b1=float(xc@(yy-yy.mean())/(xc@xc));b0=float(yy.mean()-b1*x.mean())
res=yy-(b0+b1*x);variance=float(res@res/28);h=1/30+(.5-x.mean())**2/(xc@xc)
mean=b0+.5*b1;critical=stdtrit(28,.975)
ci=mean+np.array([-1,1])*critical*math.sqrt(variance*h)
pi=mean+np.array([-1,1])*critical*math.sqrt(variance*(1+h))
ee=e['linear_gaussian_intervals'];close(mean,ee['estimated_mean']);close(variance,ee['estimated_noise_variance'])
close(h,ee['leverage']);close(ci,ee['mean_confidence_interval_95']);close(pi,ee['new_independent_observation_prediction_interval_95'])

first=read(RESULTS/'cluster_main_run1/results.json');confirm=read(RESULTS/'cluster_confirm_run1/results.json')
lookup=lambda result:{(c['groups'],c['rho'],m):(c['completed_repetitions'],v['empirical_coverage'],v['coverage_mcse']) for c in result['cases'] for m,v in c['methods'].items()}
aa,bb=lookup(first),lookup(confirm);rows=list(csv.DictReader((RESULTS/'cluster_confirmation_comparison.csv').open()))
assert len(rows)==36;seen=set()
for row in rows:
    key=(int(row['groups']),float(row['rho']),row['method']);assert key not in seen;seen.add(key)
    a,b=aa[key],bb[key];assert int(row['first_R'])==a[0] and int(row['confirm_R'])==b[0]
    close([float(row[k]) for k in ['first_coverage','first_MCSE','confirm_coverage','confirm_MCSE']],[a[1],a[2],b[1],b[2]])
    close(float(row['confirm_minus_first']),b[1]-a[1]);close(float(row['difference_MCSE_independent_runs']),math.hypot(a[2],b[2]))
report=(BASE/'覆盖率独立确认结果.md').read_text(encoding='utf-8')
for c in confirm['cases']:
    parts=[str(c['groups']),f"{c['rho']:g}"]+[f"{c['methods'][m]['empirical_coverage']:.4f}" for m in confirm['methods']]
    assert '| '+' | '.join(parts)+' |' in report
assert '0.9355/0.9375' in report and '0.9500/0.9517' in report

benchmarks=[read(RESULTS/f'{d}/results.json') for d in ['distance_benchmark_run1','qa_distance_benchmark_run1']]
performance=(BASE/'性能分析学习.md').read_text(encoding='utf-8')
names=['逐行','整块广播','分块 256','分块 1024','分块 8192']
for label,a,b in zip(names,benchmarks[0]['methods'],benchmarks[1]['methods']):
    assert a['method']==b['method']
    for v in [a,b]:
        assert len(v['seconds_all'])==7 and v['indices_equal'] and v['max_abs_distance_difference']==0
        close(statistics.median(v['seconds_all']),v['seconds_median']);close(min(v['seconds_all']),v['seconds_min'])
        assert v['input_sha256']==a['input_sha256']
    expected=f"| {label} | {a['seconds_median']:.5f} | {b['seconds_median']:.5f} | {a['traced_peak_increment_bytes']/1024**2:.3f} |"
    assert expected in performance,expected
stats=pstats.Stats(str(RESULTS/'distance_profile_run1/baseline.prof'))
assert stats.total_calls==220013 and round(stats.total_tt,3)==.139
assert benchmarks[0]['methods'][1]['largest_delta_array_bytes']==57_600_000

record=read(BASE/'figures/coverage_v2/L001.figure_record.json')
assert len(record['exports'])==4
for item in record['exports']:assert digest(PROJECT/item['path'])==item['sha256']
assert record['plotting']['matlab_version']=='26.2.0.3386108 (R2026b)'
assert 'Arial' in record['plotting']['font_names']
assert all(not str(v).startswith('not_checked') for k,v in record['reviews'].items() if k!='records')
assert record['reviews']['manuscript_embedding']=='not_applicable_learning_report_no_formal_manuscript'
for item in record['reviews']['records']:
    evidence=PROJECT/item['evidence'];assert evidence.exists()
    if 'evidence_sha256' in item:assert digest(evidence)==item['evidence_sha256']
ahp=(BASE/'评价与降维方法学习.md').read_text(encoding='utf-8')
assert '一般正互反矩阵' in ahp and '198' in ahp and '1–9' in ahp

files=['校准窗口与外推学习.md','统计目标与论文用语.md','覆盖率独立确认结果.md','性能分析学习.md','评价与降维方法学习.md',
       'experiments/calibration_window_study.py','experiments/estimand_language_checks.py','experiments/results/calibration_window_run1/results.json',
       'experiments/results/estimand_language_run1/results.json','experiments/results/cluster_confirmation_comparison.csv','figures/coverage_v2/L001.figure_record.json']
out={'status':'PASS','not_competition_evidence':True,'calibration':window_checks,
 'paired_noise_and_initial_values':True,'failed_status_guards_before_x':True,
 'estimand':{'exact_marginal_OR':str(marginal),'lognormal_mean_quadrature':normal_integral,'FPP3_second_order_example':1.5,
             'independent_simple_regression_CI':ci.tolist(),'independent_simple_regression_PI':pi.tolist()},
 'confirmation_comparison_rows':36,'performance_table_rows':5,'profile_total_calls':stats.total_calls,'profile_total_time':stats.total_tt,
 'previous_P2_fixes':{'AHP_scope':'confirmed','figure_record_metadata_and_evidence':'confirmed'},
 'P0':[],'P1':[],'P2':[],'duration_certification':False,
 'sha256':{p:digest(BASE/p) for p in files}}
p=HERE/'audit.json';assert not p.exists()
p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
