"""Independent coefficient/integral/objective/KKT and gap-result component."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib,time
import numpy as np
import pandas as pd
from scipy.interpolate import BSpline,PPoly
from numpy.polynomial.legendre import leggauss
from threadpoolctl import threadpool_limits
QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2];R=STAGE/'results';OUT=QA/'second_physics_numeric_v1';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(STAGE/'src'))
import common
import q2_curvature as model
from refinement_counter import gap
start=time.perf_counter()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(n,v):common.save(OUT/n,v)
def close(a,b,label,atol=1e-8,rtol=1e-8):
 if not np.allclose(a,b,atol=atol,rtol=rtol,equal_nan=True):raise AssertionError((label,float(np.nanmax(abs(np.asarray(a)-np.asarray(b))))))
files=[p for name in ['physical_curvature_v1','physical_gaps_v1'] for p in (R/name).rglob('*') if p.is_file()]
before={str(p.relative_to(ROOT)):sha(p) for p in files}
for name in ['physical_curvature_v1','physical_gaps_v1']:
 run=json.loads((R/name/'run.json').read_text(encoding='utf8'));assert run['status']=='complete' and run['source_sha256']==sha(STAGE/'src/q2_curvature.py')
heats={h['heat']:h for h in common.load_heats()}
metrics=pd.read_csv(R/'physical_curvature_v1/metrics.csv',float_precision='round_trip')
curves=pd.read_csv(R/'physical_curvature_v1/curves.csv',float_precision='round_trip')
details=json.loads((R/'physical_curvature_v1/solver_details.json').read_text(encoding='utf8'))
detail={(r['heat'],r['spacing_s'],r['eta']):r for r in details}
assert len(metrics)==len(detail)==240 and len(list((R/'physical_curvature_v1').glob('coeff_*.npz')))==240
assert not metrics.duplicated(['heat','spacing_s','eta']).any()
rows=[];xg,wg=leggauss(6)
with threadpool_limits(limits=2):
 for (heat,spacing),group in metrics.groupby(['heat','spacing_s']):
  assert set(group.eta)==set(model.ETAS)
  h=heats[heat];t=h['time_s'];C=h['oxygen_m3'];positive=np.diff(C);positive=positive[positive>0];scale=max(float(np.median(positive)),.01)
  for row in group.itertuples():
   p=R/'physical_curvature_v1'/f'coeff_{heat}_{spacing:g}_{row.eta:g}.npz'
   with np.load(p) as z:knots=z['knots'];coef=z['coefficients']
   f=BSpline(knots,coef,3,extrapolate=False);primitive=f.antiderivative();q=f(t);cc=C[0]+primitive(t)-primitive(t[0])
   assert np.isfinite(coef).all() and coef.min()>=-1e-10 and q.min()>=-1e-10 and np.diff(cc).min()>=-1e-8
   dd=curves.loc[(curves.heat==heat)&(curves.spacing_s==spacing)&(curves.eta==row.eta)].sort_values('time_s')
   assert len(dd)==len(t) and np.array_equal(dd.time_s,t) and np.array_equal(dd.C_raw,C)
   close(dd.q_fit,q,'saved_q',1e-9);close(dd.C_fit,cc,'saved_C',1e-9)
   for col,val in [('C_rmse_m3',np.sqrt(np.mean((cc-C)**2))),('q_min',q.min()),('q_max',q.max()),('q_p99',np.percentile(q,99)),('q_total_variation',abs(np.diff(q)).sum())]:close(getattr(row,col),val,col)
   basis=BSpline(knots,np.eye(len(coef)),3,axis=0,extrapolate=False)
   primitive_basis=basis.antiderivative();A=5./scale*(primitive_basis(t)-primitive_basis(t[0]))
   breaks=np.unique(knots);mid=(breaks[:-1]+breaks[1:])/2;half=np.diff(breaks)/2
   nodes=(mid[:,None]+half[:,None]*xg).ravel();weights=(half[:,None]*wg).ravel()
   derivative=f(nodes,nu=2);rough=10.**3/5.**2*float(np.dot(weights,derivative*derivative))
   close(row.roughness_dimensionless,rough,'GL6_roughness',1e-7,1e-9)
   residual=(cc-C)/scale;ab=abs(residual);rho=np.where(ab<=1.345,.5*residual**2,1.345*(ab-.5*1.345));objective=float(rho.mean()+row.eta/2*rough)
   d=detail[heat,spacing,row.eta];close(d['objective_history'][-1],objective,'original_objective',1e-8,1e-8)
   history=np.asarray(d['objective_history']);assert np.isfinite(history).all() and len(history)==row.iterations and row.iterations<30 and row.status>0
   assert np.max(np.diff(history))<=1e-8*max(1.,abs(history).max())
   gradient=A.T@np.clip(residual,-1.345,1.345)/len(t)+row.eta*10.**3/5.*(basis(nodes,nu=2).T@(weights*derivative))
   beta=coef/5.;projected=np.where(beta>1e-8,gradient,np.minimum(gradient,0));pg=float(abs(projected).max())
   close(row.projected_gradient_max,pg,'projected_gradient',1e-7,1e-6)
   critical=PPoly.from_spline(f.derivative()).roots(extrapolate=False);critical=critical[np.isfinite(critical)&(critical>=t[0])&(critical<=t[-1])]
   continuous_max=float(np.max(f(np.r_[t[0],critical,t[-1]])))
   assert continuous_max>=q.max()-1e-9
   rows.append(dict(heat=heat,spacing_s=spacing,eta=row.eta,objective=objective,roughness=rough,projected_gradient_max=pg,native_grid_q_max=float(q.max()),continuous_model_q_max=continuous_max,continuous_minus_native_peak=continuous_max-q.max()))
  print({'stage':'coefficients','heat':heat,'spacing':spacing,'rows_checked':len(rows)},flush=True)
 pd.DataFrame(rows).to_csv(OUT/'independent_coefficient_checks.csv',index=False)
 # All selected outer fits, without repeating the1920fit inner search.
 table=pd.read_csv(R/'physical_gaps_v1/gap_metrics.csv',float_precision='round_trip');choices=json.loads((R/'physical_gaps_v1/choices.json').read_text(encoding='utf8'))
 assert len(table)==240 and len(choices)==160
 actual={(r.heat,r.outer_fraction,r.spacing_s):r for r in table.loc[table.model=='physical_curvature'].itertuples()}
 old=pd.read_csv(ROOT/'competition/logs/repro/b_refinement_20261126_1011/counter_nested_v1/outer_block_metrics.csv',float_precision='round_trip')
 gaprows=[]
 for k,ch in enumerate(choices):
  h=heats[ch['heat']];t,C=h['time_s'],h['oxygen_m3'];hidden=gap(len(t),ch['outer_fraction']);expected=np.flatnonzero(hidden)
  assert np.array_equal(expected,ch['hidden_rows']) and len(expected)==20 and set(r['eta'] for r in ch['trials'])==set(model.ETAS)
  minimum=min(r['inner_rmse_m3'] for r in ch['trials']);chosen=max(r['eta'] for r in ch['trials'] if r['inner_rmse_m3']<=minimum+1e-12);assert chosen==ch['selected_eta']
  f=model.physical_flow(t,C,ch['spacing_s'],chosen,~hidden);r=actual[ch['heat'],ch['outer_fraction'],ch['spacing_s']]
  error=float(np.sqrt(np.mean((f['c'][hidden]-C[hidden])**2)))
  close(r.rmse_m3,error,'gap_outer_refit',1e-9);close(r.q_max,f['q'].max(),'gap_peak',1e-9);close(r.projected_gradient_max,f['projected_gradient_max'],'gap_KKT',1e-8)
  assert r.iterations==f['iterations']<30
  gaprows.append(dict(heat=ch['heat'],outer_fraction=ch['outer_fraction'],spacing_s=ch['spacing_s'],eta=chosen,rmse_m3=error))
  if k%40==39:print({'stage':'outer_gaps','fit_count':k+1},flush=True)
 # Two representative inner searches are independently regenerated with outer NaNs.
 for ch in [choices[0],next(c for c in choices if c['heat']=='6C02057' and c['outer_fraction']==.6 and c['spacing_s']==10.)]:
  h=heats[ch['heat']];t,C=h['time_s'],h['oxygen_m3'];outer=gap(len(t),ch['outer_fraction']);changed=C.copy();changed[outer]=np.nan
  for trial in ch['trials']:
   errs=[]
   for frac in [.32,.68]:
    inner=gap(len(t),frac)&~outer;keep=~(outer|inner)
    f=model.physical_flow(t,changed,ch['spacing_s'],trial['eta'],keep)
    errs.append(float(np.sqrt(np.mean((f['c'][inner]-C[inner])**2))))
   close(np.mean(errs),trial['inner_rmse_m3'],'inner_gap_replay',1e-8)
 for (heat,fraction),g in table.groupby(['heat','outer_fraction']):
  assert set(g.model)=={'physical_curvature','old_integrated_prior_nested_choice','linear'} and len(g)==6
  h=heats[heat];hidden=gap(len(h['time_s']),fraction);linear=np.interp(h['time_s'],h['time_s'][~hidden],h['oxygen_m3'][~hidden])
  value=float(np.sqrt(np.mean((linear[hidden]-h['oxygen_m3'][hidden])**2)))
  close(g.loc[g.model=='linear','rmse_m3'].iloc[0],value,'linear_samegap',1e-9)
  prior=old.loc[(old.heat==heat)&(old.model=='positive_integrated')&(old.outer_fraction==fraction)].iloc[0]
  close(g.loc[g.model=='old_integrated_prior_nested_choice','rmse_m3'].iloc[0],prior.rmse_m3,'old_samegap',1e-8)
 pd.DataFrame(gaprows).to_csv(OUT/'outer_fit_replays.csv',index=False)
assert before=={str(p.relative_to(ROOT)):sha(p) for p in files}
grad=np.array([r['projected_gradient_max'] for r in rows]);peaks=np.array([r['continuous_minus_native_peak'] for r in rows])
result={'status':'PASS_COMPONENT','overall_P2_status':'NOT_SIGNED','seconds':time.perf_counter()-start,'raw_coefficient_fits':240,'independent_GL6_objective_KKT_rows':240,'selected_outer_gap_fits_refitted':160,'gap_metric_rows':240,'inner_searches_replayed':2,'inner_candidate_fits_replayed':24,'KKT_max':float(grad.max()),'KKT_median':float(np.median(grad)),'continuous_minus_native_peak_max':float(peaks.max()),'scope':'Raw physics numerical component; objective-change convergence and diagnostic agreement are not exact KKT/global optimality or instantaneous flow truth. Native-grid q_max is not automatically the continuous supremum. Old/new grids and tie protocols differ.'}
save('checks.json',result);save('input_hashes.json',before);print(json.dumps(result,indent=2))
