"""Independent gain/natural/low-rank/recorded-change numerical audit."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,hashlib,time
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2];R=STAGE/'results';OUT=QA/'second_signal_numeric_v1';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(STAGE/'src'))
import common
import q1_gain as gain
import q1_lowrank as low
start=time.perf_counter()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(n,v):common.save(OUT/n,v)
def close(a,b,label,atol=1e-8):
 if not np.allclose(a,b,rtol=1e-10,atol=atol,equal_nan=True):raise AssertionError(label)
names=['gain_compare_v1','gain_natural_v1','lowrank_blocks_v1','sample_clock_v1']
files=[p for n in names for p in (R/n).rglob('*') if p.is_file()];before={str(p.relative_to(ROOT)):sha(p) for p in files}
heats={h['heat']:h for h in common.load_heats()};raws={};gainrows=[]
table=pd.read_csv(R/'gain_compare_v1/matched_cases.csv',float_precision='round_trip');assert len(table)==2720
catalog=table.set_index(['window_file','case','method'],verify_integrity=True)
for path in sorted((R/'gain_compare_v1').glob('cases_*.npz')):
 heat=path.stem.split('_')[1];window=int(path.stem.rsplit('w',1)[1]);original=R/'injection_v1'/path.name
 with np.load(path) as z,np.load(original) as prior:
  raw=z['reference'];assert np.array_equal(raw,prior['reference']) and np.array_equal(z['time_s'],prior['time_s']) and np.array_equal(z['wavelength_nm'],prior['wavelength_nm'])
  raws[heat,window]=(raw.copy(),z['time_s'].copy(),z['wavelength_nm'].copy());shape=raw.shape;interior=np.zeros(shape,bool);interior[30:-30]=True
  def mask(archive,key,count=raw.size):return np.unpackbits(archive[key],count=count).reshape(shape if count==raw.size else (count,)).astype(bool)
  cases=sorted(k[:-len('_injection_rc')] for k in prior.files if k.endswith('_injection_rc'))
  baseline={}
  for case in cases:
   A0=mask(prior,case+'_A');inj=raw.copy();rc=prior[case+'_injection_rc'];inj[tuple(rc.T)]=prior[case+'_injection_values'];Aeval=A0&interior
   cap=inj==65535;oldclean=inj.copy();rc=prior[case+'_repair_rc'];oldclean[tuple(rc.T)]=prior[case+'_repair_values']
   for method in gain.METHODS:
    key=case+'_'+method;r=catalog.loc[path.stem,case,method]
    A,D,Dp,T,Tp=[mask(z,key+'_'+s) for s in ['A','D','Dp','T','Tp']]
    assert np.array_equal(A,A0) and np.array_equal(mask(z,key+'_Aeval'),Aeval) and Aeval.any()
    if method not in baseline:baseline[method]=(D,T)
    else:assert np.array_equal(D,baseline[method][0]) and np.array_equal(T,baseline[method][1])
    assert not np.any(Dp&~Tp) and not np.any(Dp&cap)
    rebuilt=raw.copy();rc=z[key+'_injection_rc'];rebuilt[tuple(rc.T)]=z[key+'_injection_values'];assert np.array_equal(rebuilt,inj)
    rc=z[key+'_repair_rc'];rebuilt[tuple(rc.T)]=z[key+'_repair_values'];assert np.isfinite(rebuilt).all() and rebuilt.min()>=0 and rebuilt.max()<=65535
    assert np.array_equal(rebuilt[~Dp],inj[~Dp]) and np.array_equal(rebuilt[cap],inj[cap])
    if method==gain.METHODS[0]:assert np.array_equal(rebuilt,oldclean) and np.array_equal(Dp,mask(prior,case+'_Dp'))
    novel=Aeval&~D;e=rebuilt[Aeval]-raw[Aeval];b=inj[Aeval]-raw[Aeval];denom=np.sum(raw[Aeval]**2)
    vals={'total_injected':int(A0.sum()),'scored_injected':int(Aeval.sum()),'repair_recall':float(Dp[Aeval].mean()),'incremental_recall':float(Dp[novel].mean()) if novel.any() else np.nan,'raw_threshold_recall':float(Tp[Aeval].mean()),'off_injection_new_repairs':int((Dp&~D&~A0&interior).sum()),'off_injection_new_repairs_all_rows':int((Dp&~D&~A0).sum()),'rmse_recovery':float(np.sqrt(np.mean(e*e))),'rmse_unprocessed':float(np.sqrt(np.mean(b*b))),'relative_l2':float(np.sqrt(np.sum(e*e)/denom)) if denom else np.nan}
    for k,v in vals.items():close(r[k],v,('gain',path.name,case,method,k))
    if method!=gain.METHODS[0]:
     for k,s,count in [('gain_fallback_rows','gain_invalid',len(raw)),('invalid_statistics','invalid_time',raw.size),('invalid_wave_statistics','invalid_wave',raw.size)]:assert r[k]==mask(z,key+'_'+s,count).sum()
    ratio=vals['rmse_recovery']/vals['rmse_unprocessed'] if vals['rmse_unprocessed']>0 else np.nan
    gainrows.append(dict(heat=heat,window=window,case=case,method=method,rmse_recovery_ratio=ratio,**vals))
 print({'stage':'gain_masks','window':path.stem,'rows':len(gainrows)},flush=True)
pd.DataFrame(gainrows).to_csv(OUT/'gain_recomputed.csv',index=False)
# Representative actual rule reruns, not all2720expensive detections.
rule_replays=0
with threadpool_limits(limits=2):
 for heat in ['6B03205','6C02057']:
  path=R/'gain_compare_v1'/f'cases_{heat}_w0.npz'
  with np.load(path) as z:
   raw=z['reference']
   for case in ['L1_M4p0','L5_M4p0','coherent_W2047']:
    key=case+'_'+gain.METHODS[0];inj=raw.copy();rc=z[key+'_injection_rc'];inj[tuple(rc.T)]=z[key+'_injection_values']
    methods=gain.gain_methods(inj)
    for method,(clean,Dp,Tp,meta) in methods.items():
     key=case+'_'+method;expected=inj.copy();rc=z[key+'_repair_rc'];expected[tuple(rc.T)]=z[key+'_repair_values']
     assert np.array_equal(clean,expected) and np.array_equal(Dp,np.unpackbits(z[key+'_Dp'],count=raw.size).reshape(raw.shape).astype(bool));rule_replays+=1
natural=pd.read_csv(R/'gain_natural_v1/natural_repair_audit.csv',float_precision='round_trip');assert len(natural)==40
for heat,h in heats.items():
 raw=h['intensity'];w=h['wavelength_nm'];band=((w>=586)&(w<=592))|((w>=763)&(w<=772))
 with np.load(R/'gain_natural_v1'/f'natural_{heat}.npz') as z:
  assert np.array_equal(z['time_s'],h['time_s']) and np.array_equal(z['wavelength_nm'],w)
  for method in gain.METHODS:
   rc=z[method+'_repair_rc'];values=z[method+'_repair_values'];r=natural.loc[(natural.heat==heat)&(natural.method==method)].iloc[0]
   assert len(np.unique(rc,axis=0))==len(rc)==r.repairs and len(values)==len(rc)
   assert not np.any(raw[tuple(rc.T)]==65535) and np.isfinite(values).all() and np.all((values>=0)&(values<=65535))
   assert r.nodes==raw.size and r.repairs_in_candidate_NaK_bands==int(band[rc[:,1]].sum()) and r.candidate_NaK_nodes==len(raw)*band.sum() and r.cap_changed==0
   close(r.fraction,len(rc)/raw.size,'natural_fraction');close(r.alteration_l2_fraction,np.linalg.norm(values-raw[tuple(rc.T)])/np.linalg.norm(raw),'natural_change_norm')
print({'stage':'natural','rows':len(natural)},flush=True)
# All lowrank predictions and scores, rank choices and predeclared inner masks.
block=pd.read_csv(R/'lowrank_blocks_v1/block_metrics.csv',float_precision='round_trip');assert len(block)==10080
lookup=block.set_index(['heat','window','axis','size','location','method','scoring'],verify_integrity=True)
old=pd.read_csv(R/'spectral_blocks_v1/block_metrics.csv',float_precision='round_trip')
baseline=block.loc[block.method.isin(['linear','PCHIP'])];joined=baseline.merge(old,on=['heat','window','axis','size','location','method','scoring'],validate='one_to_one',suffixes=('_new','_old'));assert len(joined)==len(old)==2880
for col in ['n','rmse','relative_l2']:close(joined[col+'_new'],joined[col+'_old'],'same_support_baseline')
choices=json.loads((R/'lowrank_blocks_v1/choices.json').read_text(encoding='utf8'));assert len(choices)==720
choice={(c['heat'],c['window'],c['axis'],c['size'],c['location']):c for c in choices}
projection_max=0.;nscore=0
for (heat,window),(raw,t,w) in raws.items():
 with np.load(R/'lowrank_blocks_v1'/f'cases_{heat}_w{window}_predictions.npz') as z:
  for case_no,(axis,size,location,coord,outer,data,dim) in enumerate(low.cases(raw,t,w)):
   c=choice[heat,window,axis,size,location];indices=np.flatnonzero(outer);assert np.array_equal(indices,z[f'case{case_no}_hidden_indices'])
   blocks=low.inner_blocks(outer,size)
   for j,b in enumerate(blocks):assert np.array_equal(np.flatnonzero(b),c['inner_indices'][j]) and np.array_equal(np.flatnonzero(b),z[f'case{case_no}_inner{j}_indices']) and not (b&outer).any()
   losses={int(r):float(np.mean(v)) for r,v in c['inner_losses_by_rank'].items()};assert set(losses)==set(low.RANKS)
   for r,v in losses.items():close(v,c['loss_by_rank'][str(r)],'lowrank_profile',1e-12)
   minimum=min(losses.values());selected=min(r for r,v in losses.items() if v<=minimum+1e-12);assert c['selected_rank']==selected
   target=data[outer]
   for method,rank in [(f'SVD{r}_linear',r) for r in low.RANKS]+[('SVD_nested_linear',selected)]:
    pred=z[f'case{case_no}_rank{rank}_prediction'];assert pred.shape==target.shape and np.isfinite(pred).all() and pred.min()>=0 and pred.max()<=65535
    for scoring,take in [('all',np.ones(target.shape,bool)),('uncapped',target!=65535)]:
     r=lookup.loc[heat,window,axis,size,location,method,scoring];e=pred[take]-target[take];denom=np.linalg.norm(target[take])
     assert r.n==take.sum() and r.selected_rank==rank
     close(r.rmse,np.sqrt(np.mean(e*e)) if take.any() else np.nan,'lowrank_rmse');close(r.relative_l2,np.linalg.norm(e)/denom if denom else np.nan,'lowrank_L2');nscore+=1
   for r,d in c['projection_checks'].items():assert d['max_projection_identity_error']<1e-7;projection_max=max(projection_max,d['max_projection_identity_error'])
by=block.groupby(['heat','axis','size','method','scoring'],as_index=False)[['rmse','relative_l2']].mean();saved=pd.read_csv(R/'lowrank_blocks_v1/by_heat.csv',float_precision='round_trip');m=saved.merge(by,on=['heat','axis','size','method','scoring'],validate='one_to_one',suffixes=('_saved','_qa'));assert len(m)==len(saved)==len(by)
for col in ['rmse','relative_l2']:close(m[col+'_saved'],m[col+'_qa'],'lowrank_by_heat')
macro=by.groupby(['axis','size','method','scoring'],as_index=False).agg(rmse=('rmse','mean'),relative_l2=('relative_l2','mean'),heats=('heat','nunique'));saved=pd.read_csv(R/'lowrank_blocks_v1/macro_metrics.csv',float_precision='round_trip');m=saved.merge(macro,on=['axis','size','method','scoring'],validate='one_to_one',suffixes=('_saved','_qa'));assert len(m)==len(saved)==len(macro)
for col in ['rmse','relative_l2','heats']:close(m[col+'_saved'],m[col+'_qa'],'lowrank_macro')
print({'stage':'lowrank_scores','rows':nscore},flush=True)
# A representative outer-hidden mutation/refit from each grid domain.
with threadpool_limits(limits=2):
 for heat in ['6B03205','6C02057']:
  raw,t,w=raws[heat,0];case=list(low.cases(raw,t,w))[10];axis,size,location,coord,outer,data,dim=case
  rank,ch=low.choose_rank(coord,data,outer,size);pred,_=low.svd_predictions(coord,data,outer);altered=data.copy();altered[outer]=np.nan
  rank2,ch2=low.choose_rank(coord,altered,outer,size);p2,_=low.svd_predictions(coord,altered,outer)
  assert rank==rank2 and ch['loss_by_rank']==ch2['loss_by_rank'] and all(np.array_equal(pred[r],p2[r]) for r in low.RANKS)
  with np.load(R/'lowrank_blocks_v1'/f'cases_{heat}_w0_predictions.npz') as z:
   for r in low.RANKS:close(pred[r],z[f'case10_rank{r}_prediction'],'lowrank_actual_replay')
# Pure recorded-change audit: raw runs/counts and coincidence, not firmware claims.
audit=pd.read_csv(R/'sample_clock_v1/recorded_change_audit.csv',float_precision='round_trip');runs=pd.read_csv(R/'sample_clock_v1/hold_runs.csv');hist=pd.read_csv(R/'sample_clock_v1/hold_histogram.csv');assert len(audit)==70
coincidence=[];runcount=0
for heat,h in heats.items():
 events={}
 for channel,x in [('oxygen',h['oxygen_m3']),('CO2',h['gas'][:,0]),('CO',h['gas'][:,1]),('gas_pair',h['gas'])]:
  delta=np.any(x[1:]!=x[:-1],axis=1) if x.ndim==2 else x[1:]!=x[:-1];starts=np.r_[0,np.flatnonzero(delta)+1];ends=np.r_[starts[1:],len(x)];length=ends-starts
  rr=runs.loc[(runs.heat==heat)&(runs.channel==channel)];assert np.array_equal(rr.start_index,starts) and np.array_equal(rr.end_index_exclusive,ends) and np.array_equal(rr.frames,length) and np.array_equal(rr.start_time_s,h['time_s'][starts]);runcount+=len(rr)
  hh=hist.loc[(hist.heat==heat)&(hist.channel==channel)];values,counts=np.unique(length,return_counts=True);assert np.array_equal(hh.hold_frames,values) and np.array_equal(hh.runs,counts)
  r=audit.loc[(audit.heat==heat)&(audit.channel==channel)].iloc[0];assert r.rows==len(x) and r.recorded_changes==len(starts)-1 and r.max_hold_frames==length.max()
  close(r.equal_adjacent_fraction,1-delta.mean(),'recorded_equal');close(r.median_hold_frames,np.median(length),'recorded_median');close(r.hold2_fraction_among_runs,np.mean(length==2),'recorded_hold2')
  events[channel]=np.r_[False,delta]
 for channel in ['CO2','CO','gas_pair']:
  a,b=events['oxygen'],events[channel];near=a|np.r_[False,a[:-1]]|np.r_[a[1:],False];r=audit.loc[(audit.heat==heat)&(audit.channel=='coincidence_'+channel)].iloc[0]
  same=(a&b).sum()/b.sum() if b.any() else np.nan;within=(near&b).sum()/b.sum() if b.any() else np.nan;union=a|b
  close(r.same_frame_fraction,same,'coincidence');close(r.within_half_second_fraction,within,'near_coincidence');close(r.change_indicator_jaccard,(a&b).sum()/union.sum() if union.any() else np.nan,'jaccard')
  if channel=='gas_pair':coincidence.append({'heat':heat,'same_frame':float(same),'within_half_second':float(within)})
assert runcount==len(runs)
assert before=={str(p.relative_to(ROOT)):sha(p) for p in files}
result={'status':'PASS_COMPONENT','overall_P2_status':'NOT_SIGNED','seconds':time.perf_counter()-start,'gain_rows_recomputed':len(gainrows),'gain_reference_windows':40,'actual_gain_method_case_replays':rule_replays,'natural_sparse_audit_rows':40,'lowrank_metric_rows':len(block),'lowrank_prediction_score_rows':nscore,'lowrank_choices':720,'lowrank_windows':40,'lowrank_macro_rows':len(macro),'lowrank_actual_refit_cases':2,'max_recorded_projection_identity_error':projection_max,'sample_clock_rows':70,'sample_hold_runs':runcount,'gas_pair_recorded_coincidence':coincidence,'scope':'Recorded-reference/natural-alteration and change-time numerical component. No clean-truth noise rates,sensor refresh-rate/hardware synchronization,latent-peak recovery or overallP2 accepted.'}
save('checks.json',result);save('input_hashes.json',before);print(json.dumps(result,indent=2))
