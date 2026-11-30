"""Independent first-batch numerical component audit; no total P2 signature."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,sys,time
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2]
RESULTS=STAGE/'results';OUT=QA/'phase1_numeric_v4';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(STAGE/'src'))
import common
from q1_stress import rule
from feasibility import oxygen_spline
from refinement_common import HGB
START=time.perf_counter()
STUDIES=['structural_v1','events_v1','oxygen_sensitivity_v1','injection_v1','spectral_blocks_v1','residual_v1','gating_v1','ablation_v1','feature_selection_v1','domains_v1']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name,value):common.save(OUT/name,value)
def progress(stage,**kw):print(dict(stage=stage,seconds=round(time.perf_counter()-START,2),**kw),flush=True)
def close(a,b,label,rtol=1e-9,atol=1e-9):
    if not np.allclose(a,b,rtol=rtol,atol=atol,equal_nan=True):
        aa,bb=np.asarray(a),np.asarray(b)
        raise AssertionError((label,aa.shape,bb.shape,float(np.nanmax(abs(aa-bb)))))

files=[]
for name in STUDIES+['phase1_summary_v1']:
    files += sorted(p for p in (RESULTS/name).iterdir() if p.is_file())
files += [STAGE/'logs/batch_signals.json',STAGE/'logs/batch_predictions.json',STAGE/'src/summarize_phase1.py']
BEFORE={str(p.relative_to(ROOT)):sha(p) for p in files}
heats=common.load_heats();heatmap={h['heat']:h for h in heats};allheats=set(heatmap)
checks={'scope':'First-batch numerical component only; total P2 is NOT signed.'}

# Actual execution/provenance, distinct from author self-reported PASS.
batch=[]
for name in ['batch_signals.json','batch_predictions.json']:
    batch+=json.loads((STAGE/'logs'/name).read_text(encoding='utf8'))
assert len(batch)==10
for entry in batch:
    assert entry['returncode']==0
    source=Path(entry['command'][4]);assert sha(source)==entry['source_sha256']
    assert sha(ROOT/entry['log'])==entry['log_sha256']
    study=entry['command'][entry['command'].index('--output')+1]
    assert study in STUDIES
    run=json.loads((RESULTS/study/'run.json').read_text(encoding='utf8'))
    assert run['status']=='complete' and run['source_sha256']==sha(source)
    design=json.loads((RESULTS/study/'design.json').read_text(encoding='utf8'))
    for s in design['sources']:
        assert sha(RESULTS/study/'executed_sources'/Path(s['path']).name)==s['sha256']
checks['execution_records']={'studies':10,'actual_exit_codes':[r['returncode'] for r in batch],'source_and_log_bindings':True}

frozen_path=ROOT/'competition/results/b_full10_20261126/prediction_curves_all10_primary.csv'
frozen=pd.read_csv(frozen_path,float_precision='round_trip')
frozen_map={}
for (setting,heat),dd in frozen.groupby(['input_setting','heat']):
    model='fusion95' if setting=='fusion93_process2' else setting
    dd=dd.sort_values('target_time_s')
    for short,gas in [('co2','CO2'),('co','CO')]:
        frozen_map[(model,heat,gas)]=dd[short+'_pred_raw'].to_numpy()

anchors={};probe_curves={};computed_macro=[];pred_stats=[]
select_choices=json.loads((RESULTS/'feature_selection_v1/choices.json').read_text(encoding='utf8'))
selected={(r['horizon_s'],r['held'],r['budget'],gas):r['selected_CO2_CO'][j] for r in select_choices for j,gas in enumerate(['CO2','CO'])}
res_choices=json.loads((RESULTS/'residual_v1/choices.json').read_text(encoding='utf8'))
gate_choices=json.loads((RESULTS/'gating_v1/choices.json').read_text(encoding='utf8'))
probe_res=next((r for r in res_choices if np.any(np.array(r['alpha'])>0)),res_choices[0])
probe_gate=next((r for r in gate_choices if any(0<s['beta']<1 for s in r['selected'])),gate_choices[0])

def update(acc,t,y,p):
    if not len(t):return
    if acc.get('n',0):
        assert t[0]>acc['last_t']
        if t[0]-acc['last_t']<=.50000001:
            acc['obs']+=(t[0]-acc['last_t'])*(y[0]+acc['last_y'])/2
            acc['est']+=(t[0]-acc['last_t'])*(p[0]+acc['last_p'])/2
    else:
        acc.update(n=0,sy=0.,sy2=0.,sse=0.,sae=0.,obs=0.,est=0.,first_t=float(t[0]))
    dt=np.diff(t);assert np.all(dt>0)
    take=dt<=.50000001
    acc['obs']+=float(np.sum(dt[take]*(y[:-1][take]+y[1:][take])/2))
    acc['est']+=float(np.sum(dt[take]*(p[:-1][take]+p[1:][take])/2))
    e=p-y;acc['n']+=len(t);acc['sy']+=float(y.sum());acc['sy2']+=float(y@y)
    acc['sse']+=float(e@e);acc['sae']+=float(abs(e).sum())
    acc.update(last_t=float(t[-1]),last_y=float(y[-1]),last_p=float(p[-1]))

for study in ['ablation_v1','residual_v1','gating_v1','feature_selection_v1','domains_v1']:
    path=RESULTS/study/'predictions.csv';header=pd.read_csv(path,nrows=0).columns.tolist()
    excluded=['heat','gas','target_time_s','origin_time_s','origin_C_m3','truth','prediction_raw','prediction','quality_keep']
    ids=[k for k in header if k not in excluded];keys=ids+['heat','gas']
    totals={};count=0;exact_anchor_rows=0
    for chunk in pd.read_csv(path,chunksize=75000,float_precision='round_trip'):
        assert np.isfinite(chunk[['target_time_s','origin_time_s','truth','prediction_raw','prediction','origin_C_m3']].to_numpy()).all()
        assert np.array_equal(chunk.prediction.to_numpy(),np.maximum(chunk.prediction_raw.to_numpy(),0))
        for identity,dd in chunk.groupby(keys,sort=False,dropna=False):
            info=dict(zip(keys,identity));heat=info['heat'];gas=info['gas'];h=heatmap[heat]
            t=dd.target_time_s.to_numpy();ii=np.rint(t/.5).astype(int)
            assert np.array_equal(t,h['time_s'][ii])
            y=h['gas'][ii,0 if gas=='CO2' else 1]
            assert np.array_equal(y,dd.truth.to_numpy())
            H=float(info['horizon_s']);origin=ii-int(H/.5)
            assert np.array_equal(h['time_s'][origin],dd.origin_time_s.to_numpy())
            assert np.array_equal(h['oxygen_m3'][origin],dd.origin_C_m3.to_numpy())
            keep=common.quality_mask(heat,t);assert np.array_equal(keep,dd.quality_keep.to_numpy())
            p=dd.prediction.to_numpy();raw=dd.prediction_raw.to_numpy()
            if study=='ablation_v1':
                key=(info['protocol'],info['model'],heat,gas)
                if key not in anchors:anchors[key]=np.full(len(h['time_s']),np.nan)
                assert np.isnan(anchors[key][ii]).all();anchors[key][ii]=raw
                if info['protocol']=='full_H0' and info['model'] in ['oxygen','optical93','fusion95']:
                    close(raw,frozen_map[(info['model'],heat,gas)][ii],'frozen_full_H0',rtol=0,atol=1e-12);exact_anchor_rows+=len(ii)
            elif study in ['residual_v1','gating_v1'] and info['model'].endswith('_matched_base'):
                model='oxygen' if study=='residual_v1' else 'fusion95'
                close(raw,anchors[(f'common_H{H:g}',model,heat,gas)][ii],(study,'matched'),rtol=0,atol=1e-12)
                exact_anchor_rows+=len(ii)
            elif study=='feature_selection_v1':
                model=selected[(H,heat,info['model'],gas)]
                close(raw,anchors[(f'common_H{H:g}',model,heat,gas)][ii],(study,'selected'),rtol=0,atol=1e-12)
                exact_anchor_rows+=len(ii)
            for label,choice in [('residual',probe_res),('gating',probe_gate)]:
                if study==label+'_v1' and heat==choice['held'] and H==choice.get('horizon_s',0) and info['model']==choice['bank']+'_nested':
                    pk=(label,gas)
                    if pk not in probe_curves:probe_curves[pk]=np.full(len(h['time_s']),np.nan)
                    probe_curves[pk][ii]=raw
            for evaluation,take in [('full',np.ones(len(t),bool)),('quality_masked',keep)]:
                key=identity+(evaluation,)
                if key not in totals:totals[key]={}
                update(totals[key],t[take],y[take],p[take])
            count+=len(dd)
    rows=[]
    for key,v in totals.items():
        info=dict(zip(keys+['evaluation'],key));h=heatmap[info['heat']]
        common_support=not (study=='ablation_v1' and info['protocol']=='full_H0')
        wanted=(h['time_s']>=60) if common_support else np.ones(len(h['time_s']),bool)
        if info['evaluation']=='quality_masked':wanted &= common.quality_mask(h['heat'],h['time_s'])
        assert v['n']==int(wanted.sum()) and v['first_t']==h['time_s'][wanted][0] and v['last_t']==h['time_s'][wanted][-1]
        variance=v['sy2']-v['sy']**2/v['n']
        rows.append(dict(**info,n=v['n'],rmse=np.sqrt(v['sse']/v['n']),mae=v['sae']/v['n'],
            r2=1-v['sse']/variance if variance>0 else np.nan,observed_volume_m3=v['obs'],predicted_volume_m3=v['est'],
            absolute_relative_volume_error=abs(v['est']-v['obs'])/v['obs'] if v['obs'] else np.nan,sse=v['sse']))
    independent=pd.DataFrame(rows);saved=pd.read_csv(RESULTS/study/'per_heat_metrics.csv',float_precision='round_trip')
    columns=keys+['evaluation'];merged=saved.merge(independent,on=columns,validate='one_to_one',suffixes=('_saved','_qa'))
    assert len(merged)==len(saved)==len(independent)
    for metric in ['n','rmse','mae','r2','observed_volume_m3','predicted_volume_m3','absolute_relative_volume_error']:
        close(merged[metric+'_saved'],merged[metric+'_qa'],(study,metric),rtol=1e-8,atol=1e-9)
    macrokeys=ids+['evaluation','gas'];macrorows=[]
    for key,dd in independent.groupby(macrokeys,dropna=False):
        info=dict(zip(macrokeys,key));macrorows.append(dict(**info,rmse=dd.rmse.mean(),mae=dd.mae.mean(),r2=dd.r2.mean(),
            worst_rmse=dd.rmse.max(),volume_error=dd.absolute_relative_volume_error.mean(),heats=dd.heat.nunique(),n=dd.n.sum(),
            pooled_rmse=np.sqrt(dd.sse.sum()/dd.n.sum())))
    macro=pd.DataFrame(macrorows);savedmacro=pd.read_csv(RESULTS/study/'macro_metrics.csv',float_precision='round_trip')
    mm=savedmacro.merge(macro,on=macrokeys,validate='one_to_one',suffixes=('_saved','_qa'))
    assert len(mm)==len(macro)==len(savedmacro)
    for metric in ['rmse','mae','r2','worst_rmse','volume_error','heats','n']:
        close(mm[metric+'_saved'],mm[metric+'_qa'],(study,'macro',metric),rtol=1e-8,atol=1e-9)
    macro.insert(0,'result_directory',study);computed_macro.append(macro)
    independent.to_csv(OUT/(study+'_per_heat_recomputed.csv'),index=False)
    pred_stats.append(dict(study=study,prediction_rows=count,per_heat_rows=len(saved),macro_rows=len(macro),anchor_comparison_rows=exact_anchor_rows))
    progress('prediction_metrics',**pred_stats[-1])
pd.concat(computed_macro,ignore_index=True).to_csv(OUT/'macro_and_pooled_recomputed.csv',index=False)
checks['prediction_studies']=pred_stats

# All saved selector choices and the exact set ledger, not a replay of every inner fit.
for r in res_choices:
    S=set(r['sources']);assert S==allheats-{r['held']}
    for j in range(2):
        best=min(x['loss'][j] for x in r['trials']);near=[x for x in r['trials'] if x['loss'][j]<=best+1e-12]
        assert r['alpha'][j]==min(x['alpha'] for x in near)
for r in gate_choices:
    assert set(r['sources'])==allheats-{r['held']}
    for j,choice in enumerate(r['selected']):
        best=min(x['loss'][j] for x in r['trials']);near=[x for x in r['trials'] if x['loss'][j]<=best+1e-12]
        chosen=min(near,key=lambda x:(x['beta'],-float('inf') if x['bandwidth']=='uniform' else -x['bandwidth']))
        assert choice['beta']==chosen['beta'] and choice['bandwidth']==chosen['bandwidth']
        assert choice['weight_sum_error']<1e-12
for r in select_choices:
    S=set(r['sources']);assert S==allheats-{r['held']};seen=[]
    for fold in r['inner_folds']:
        A,V=set(fold['training_heats']),set(fold['validation_heats']);assert A|V==S and not A&V
        seen+=list(V)
    assert sorted(seen)==sorted(S)
    for j in range(2):
        best=min(x['loss'][j] for x in r['trials']);near=[x for x in r['trials'] if x['loss'][j]<=best+1e-12]
        assert r['selected_CO2_CO'][j]==min(near,key=lambda x:(x['dimension'],x['bank']))['bank']
ledger_count=0
for study in ['residual_v1','gating_v1','feature_selection_v1']:
    for path in sorted((RESULTS/study).glob('fit_ledger_H*.json')):
        ledger=json.loads(path.read_text(encoding='utf8'));ledger_count+=len(ledger)
        for row in ledger:
            S=set(row['sources']);assert S and S<=allheats and len(S)<10
            for cf in row.get('crossfits',[]):assert set(cf['baseline_sources'])==S-{cf['residual_group']}
domains=json.loads((RESULTS/'domains_v1/fit_ledger.json').read_text(encoding='utf8'))
for row in domains:
    S,V=set(row['source_heats']),set(row['target_heats']);assert S|V==allheats and not S&V
    assert (len(S),len(V))==((4,6) if row['source_domain']=='6B' else (6,4))
    assert all(h.startswith(row['source_domain']) for h in S) and all(h.startswith(row['target_domain']) for h in V)
    assert row['training_rows']==sum(len(heatmap[h]['time_s'])-120 for h in S)
    assert row['test_rows']==sum(len(heatmap[h]['time_s'])-120 for h in V)
checks['selector_and_domain_records']={'residual_choices':len(res_choices),'gating_choices':len(gate_choices),'feature_choices':len(select_choices),'fit_ledger_entries':ledger_count,'domain_fits':len(domains),'source_target_heat_counts':[[4,6],[6,4]],'inner_losses_regenerated':False}

# Independent final-model probes using sklearn directly rather than author orchestration.
full=common.cache_data();features=common.feature_sets(full)
def fit(x,y,xt):
    result=[]
    for j in range(2):
        model=HistGradientBoostingRegressor(**HGB).fit(x,y[:,j]);result.append(model.predict(xt))
    return np.column_stack(result)
with threadpool_limits(limits=2):
    r=probe_res;H=r['horizon_s'];origin,target=common.paired(full,H,True);groups=full['g'][target];S=set(r['sources'])
    train=np.isin(groups,list(S));test=groups==r['held'];y=full['y'][target];xC=features['oxygen'][origin]
    residual=np.full_like(y,np.nan)
    for held in sorted(S):
        inside=groups==held;trained=train&~inside
        residual[inside]=y[inside]-fit(xC[trained],y[trained],xC[inside])
    bank=features[r['bank']][origin]
    base=fit(xC[train],y[train],xC[test]);correction=fit(bank[train],residual[train],bank[test])
    prediction=base+np.asarray(r['alpha'])*correction
    local=np.rint(full['t'][target[test]]/.5).astype(int)
    for j,gas in enumerate(['CO2','CO']):close(prediction[:,j],probe_curves[('residual',gas)][local],'residual_final_probe',rtol=0,atol=1e-10)
    res_probe={'held':r['held'],'H':H,'bank':r['bank'],'alpha':r['alpha'],'actual_refit':True}

    r=probe_gate;H=r['horizon_s'];origin,target=common.paired(full,H,True);groups=full['g'][target];S=sorted(r['sources'])
    train=np.isin(groups,S);test=groups==r['held'];y=full['y'][target];x=features[r['bank']][origin]
    C=full['C'][origin];z=np.column_stack([full['proc16'][:,3],full['x93'][:,89],full['x93'][:,85],full['x93'][:,86]])[origin]
    scale=np.maximum(np.subtract(*np.percentile(z[train],[75,25],axis=0)),.05)
    pooled=fit(x[train],y[train],x[test]);expert=[];dist=[];supported=[]
    for h in S:
        mask=groups==h;expert.append(fit(x[mask],y[mask],x[test]));count=[];medians=[]
        for value in C[test]:
            use=mask&(abs(C-value)<=100);count.append(use.sum());medians.append(np.median(z[use],axis=0) if use.sum()>=10 else np.zeros(4))
        supported.append(np.array(count)>=10);dist.append(np.mean(((z[test]-np.asarray(medians,dtype=np.float64))/scale)**2,axis=1))
    support=np.column_stack(supported);distance=np.column_stack(dist);anysupport=support.any(axis=1)
    final=pooled.copy()
    for j,ch in enumerate(r['selected']):
        close(scale,ch['scale'],'gate_scale',rtol=0,atol=1e-12)
        assert ch['unsupported_test_rows']==int((~anysupport).sum())
        logs=np.where(support,0. if ch['bandwidth']=='uniform' else -distance/(2*ch['bandwidth']**2),-np.inf)
        weights=np.zeros_like(logs);a=logs[anysupport];a=np.exp(a-a.max(axis=1,keepdims=True));weights[anysupport]=a/a.sum(axis=1,keepdims=True)
        ep=np.sum(weights*np.column_stack([p[:,j] for p in expert]),axis=1);ep[~anysupport]=pooled[~anysupport,j]
        final[:,j]=(1-ch['beta'])*pooled[:,j]+ch['beta']*ep
        local=np.rint(full['t'][target[test]]/.5).astype(int)
        close(final[:,j],probe_curves[('gating',['CO2','CO'][j])][local],'gating_final_probe',rtol=0,atol=1e-9)
    gate_probe={'held':r['held'],'H':H,'selected':r['selected'],'actual_refit':True}
checks['independent_final_model_probes']={'residual':res_probe,'gating':gate_probe}
progress('final_model_probes')

# Every Q1 saved case: independent reconstruction/count/metric denominators.
inj=pd.read_csv(RESULTS/'injection_v1/case_metrics.csv',float_precision='round_trip');case_rows=[];raw_windows={};rule_replays=0
for file in sorted((RESULTS/'injection_v1').glob('cases_*.npz')):
    heat=file.stem.split('_')[1];iw=int(file.stem.rsplit('w',1)[1]);h=heatmap[heat]
    with np.load(file) as z:
        raw=z['reference'];raw_windows[(heat,iw)]=(raw.copy(),z['time_s'].copy(),z['wavelength_nm'].copy())
        start=np.flatnonzero(h['time_s']==z['time_s'][0])[0]
        assert np.array_equal(raw,h['intensity'][start:start+137])
        baseline,D,T=rule(raw)
        keys=sorted(k[:-len('_injection_rc')] for k in z.files if k.endswith('_injection_rc'))
        for key in keys:
            def mask(name):return np.unpackbits(z[key+'_'+name],count=raw.size).reshape(raw.shape).astype(bool)
            A,D0,Dp,T0,Tp=[mask(name) for name in ['A','D','Dp','T','Tp']]
            assert np.array_equal(D,D0) and np.array_equal(T,T0)
            injx=raw.copy();ij=z[key+'_injection_rc'];injx[tuple(ij.T)]=z[key+'_injection_values']
            clean=injx.copy();rr=z[key+'_repair_rc'];clean[tuple(rr.T)]=z[key+'_repair_values']
            assert np.array_equal(clean[~Dp],injx[~Dp])
            if key in ['L1_M4p0','L5_M4p0','coherent_W2047']:
                expected,D2,T2=rule(injx);assert np.array_equal(expected,clean) and np.array_equal(D2,Dp) and np.array_equal(T2,Tp);rule_replays+=1
            if key.startswith('L'):
                parts=key.split('_');length=int(parts[0][1:]);mult=float(parts[1][1:].replace('p','.'))
                row=inj.loc[(inj.heat==heat)&(inj.window==iw)&(inj.kind=='narrow_channel')&(inj.length_frames==length)&(inj.multiplier==mult)].iloc[0]
                assert np.all((raw[A]>=100)&(raw[A]<=16000)) and np.max(injx[A])<=64000
            else:
                width=int(key.split('W')[1]);row=inj.loc[(inj.heat==heat)&(inj.window==iw)&(inj.kind=='coherent_band_or_frame')&(inj.width==width)].iloc[0]
            novel=A&~D;denom=np.sum(raw[A]**2);e=clean[A]-raw[A];before=injx[A]-raw[A]
            values={'n_injected':int(A.sum()),'original_repairs':int(D.sum()),'raw_threshold_recall':float(Tp[A].mean()),'repair_recall':float(Dp[A].mean()),'incremental_recall':float(Dp[novel].mean()) if novel.any() else np.nan,'off_injection_new_repairs':int((Dp&~D&~A).sum()),'off_injection_new_fraction':float((Dp&~D&~A).sum()/(raw.size-A.sum())),'rmse_recovery':float(np.sqrt(np.mean(e*e))),'rmse_unprocessed':float(np.sqrt(np.mean(before*before))),'relative_l2':float(np.sqrt(np.sum(e*e)/denom)) if denom else np.nan,'new_capped_points':int(((injx==65535)&(raw!=65535)).sum())}
            for k,v in values.items():close(row[k],v,('injection',file.name,key,k),rtol=1e-11,atol=1e-9)
            case_rows.append(dict(heat=heat,window=iw,case=key,**values))
    if iw==3:progress('injection',heats_completed=sum(1 for key in raw_windows if key[1]==3))
assert len(case_rows)==len(inj)==680
cols=['raw_threshold_recall','repair_recall','incremental_recall','off_injection_new_fraction','rmse_recovery','rmse_unprocessed','relative_l2']
by=inj.loc[inj.kind=='narrow_channel'].groupby(['heat','length_frames','multiplier'],as_index=False)[cols].mean()
macro=by.groupby(['length_frames','multiplier'],as_index=False)[cols].mean()
saved=pd.read_csv(RESULTS/'phase1_summary_v1/injection_macro.csv',float_precision='round_trip')
merged=saved.merge(macro,on=['length_frames','multiplier'],validate='one_to_one',suffixes=('_saved','_qa'))
for col in cols:close(merged[col+'_saved'],merged[col+'_qa'],('injection_macro',col),rtol=1e-11,atol=1e-9)
checks['injection']={'cases_reconstructed':680,'reference_windows':40,'saved_rule_output_replays':rule_replays,'single_point_macro_repair_recall_x4':float(macro.loc[(macro.length_frames==1)&(macro.multiplier==4),'repair_recall'].iloc[0]),'single_point_macro_repair_recall_x025':float(macro.loc[(macro.length_frames==1)&(macro.multiplier==.25),'repair_recall'].iloc[0]),'five_frame_macro_repair_recall_range':[float(macro.loc[macro.length_frames==5,'repair_recall'].min()),float(macro.loc[macro.length_frames==5,'repair_recall'].max())],'meaning':'Artificial perturbation reference only; not real-noise detection/false-positive/clean-truth rates.'}

# Rebuild all interpolation targets using only observed coordinates.
block=pd.read_csv(RESULTS/'spectral_blocks_v1/block_metrics.csv',float_precision='round_trip');nblock=0
for identity,dd in block.groupby(['heat','window','axis','size','location','method']):
    heat,iw,axis,size,location,method=identity;raw,t,w=raw_windows[(heat,iw)];size=int(size)
    if axis=='time':coord=t;dim=0;center=68
    else:coord=w;dim=1;center=int(np.argmin(abs(w-location)))
    hidden=np.zeros(len(coord),bool);hidden[center-size//2:center+size//2+1]=True;known=~hidden
    if method=='linear':
        if dim==0:pred=np.column_stack([np.interp(coord[hidden],coord[known],raw[known,j]) for j in range(raw.shape[1])])
        else:pred=np.vstack([np.interp(coord[hidden],coord[known],row[known]) for row in raw])
    else:pred=PchipInterpolator(coord[known],np.take(raw,np.flatnonzero(known),axis=dim),axis=dim,extrapolate=False)(coord[hidden])
    target=np.take(raw,np.flatnonzero(hidden),axis=dim)
    for row in dd.itertuples():
        keep=np.ones(target.shape,bool) if row.scoring=='all' else target!=65535
        e=pred[keep]-target[keep];close(row.rmse,np.sqrt(np.mean(e*e)),'blocks_rmse',rtol=1e-11,atol=1e-8)
        close(row.relative_l2,np.linalg.norm(e)/np.linalg.norm(target[keep]),'blocks_rel',rtol=1e-11,atol=1e-11)
        assert row.n==keep.sum();nblock+=1
checks['spectral_block_rows_recomputed']=nblock
progress('spectral_blocks',rows=nblock)

# Raw event windows and SSE decomposition, with separate brightness directions.
events=pd.read_csv(RESULTS/'events_v1/tail_events.csv',float_precision='round_trip');event_rows=[]
for row in events.itertuples():
    h=heatmap[row.heat];t=h['time_s'];cut=row.time_s;i=np.flatnonzero(t==cut)[0]
    before=(t>=cut-10)&(t<cut);after=(t>=cut)&(t<cut+10)
    bright=h['intensity'].mean(axis=1);ratio=np.median(bright[after])/np.median(bright[before]);close(ratio,row.brightness_ratio_after_before,'tail_brightness')
    close(h['oxygen_m3'][i]-h['oxygen_m3'][i-1],row.counter_jump_m3,'tail_jump')
    assert int((t>=cut).sum())==row.post_rows
    for j,gas in enumerate(['co2','co']):
        close(np.median(h['gas'][before,j]),getattr(row,gas+'_before_median'),'tail_gas_before')
        close(np.median(h['gas'][after,j]),getattr(row,gas+'_after_median'),'tail_gas_after')
    event_rows.append({'heat':row.heat,'cut_s':cut,'rows':row.post_rows,'brightness_ratio':float(ratio)})
tail_rows=[]
for (model,heat),dd in frozen.groupby(['input_setting','heat']):
    h=heatmap[heat];ii=np.rint(dd.target_time_s.to_numpy()/.5).astype(int);tail=~common.quality_mask(heat,dd.target_time_s.to_numpy())
    for short,gas,j in [('co2','CO2',0),('co','CO',1)]:
        assert np.array_equal(dd[short+'_true'].to_numpy(),h['gas'][ii,j]);e=dd[short+'_pred'].to_numpy()-dd[short+'_true'].to_numpy();total=e@e
        for phase,mask in [('full',np.ones(len(dd),bool)),('retained',~tail),('declared_tail',tail)]:
            if mask.any():tail_rows.append(dict(model=model,heat=heat,gas=gas,phase=phase,n=int(mask.sum()),sse=float(e[mask]@e[mask]),within_heat_sse_fraction=float(e[mask]@e[mask]/total),rmse=float(np.sqrt(np.mean(e[mask]**2)))))
tail=pd.DataFrame(tail_rows);saved=pd.read_csv(RESULTS/'phase1_summary_v1/tail_error_decomposition_by_heat.csv',float_precision='round_trip')
merged=saved.merge(tail,on=['model','heat','gas','phase'],validate='one_to_one',suffixes=('_saved','_qa'))
assert len(merged)==len(saved)==len(tail)
for col in ['n','sse','within_heat_sse_fraction','rmse']:close(merged[col+'_saved'],merged[col+'_qa'],('tail',col))
pooled=tail.groupby(['model','gas','phase'],as_index=False)[['n','sse']].sum();fulls=pooled.loc[pooled.phase=='full',['model','gas','sse']].rename(columns={'sse':'full_sse'})
pooled=pooled.merge(fulls,on=['model','gas'],validate='many_to_one');pooled['pooled_sse_fraction']=pooled.sse/pooled.full_sse
saved=pd.read_csv(RESULTS/'phase1_summary_v1/tail_error_decomposition_pooled.csv',float_precision='round_trip')
merged=saved.merge(pooled,on=['model','gas','phase'],validate='one_to_one',suffixes=('_saved','_qa'))
for col in ['n','sse','full_sse','pooled_sse_fraction']:close(merged[col+'_saved'],merged[col+'_qa'],('tail_pooled',col))
checks['tail_events']=event_rows;checks['tail_pooled_sse']=pooled.loc[pooled.phase=='declared_tail'].to_dict('records')
assert np.all(pooled.loc[pooled.phase=='declared_tail','n']==143)
progress('tails')

# Oxygen parameter metrics/solver states; selected original-fit curve replays.
oxy=pd.read_csv(RESULTS/'oxygen_sensitivity_v1/sensitivity_metrics.csv',float_precision='round_trip')
curves=pd.read_csv(RESULTS/'oxygen_sensitivity_v1/sensitivity_curves.csv',float_precision='round_trip')
details=json.loads((RESULTS/'oxygen_sensitivity_v1/solver_details.json').read_text(encoding='utf8'))
assert len(oxy)==90 and len(details)==92
for row in oxy.itertuples():
    dd=curves.loc[(curves.heat==row.heat)&(curves.variant=='raw')&(curves.spacing_factor==row.spacing_factor)&(curves.penalty_factor==row.penalty_factor)].sort_values('time_s')
    h=heatmap[row.heat];assert np.array_equal(dd.time_s.to_numpy(),h['time_s']) and np.array_equal(dd.C_raw.to_numpy(),h['oxygen_m3'])
    assert row.solver_status>0 and row.irls_iterations<30 and dd.q_fit.min()>=-1e-10
    close(row.cumulative_rmse_m3,np.sqrt(np.mean((dd.C_fit-dd.C_raw)**2)),'oxygen_RMSE')
    for col,value in [('flow_min',dd.q_fit.min()),('flow_max',dd.q_fit.max()),('flow_p99',np.percentile(dd.q_fit,99)),('flow_total_variation',np.sum(abs(np.diff(dd.q_fit))))]:close(getattr(row,col),value,('oxygen',col))
for row in details:assert row['solver_status']>0 and row.get('irls_iterations',row.get('iterations'))<30 and np.isfinite(row['objective']).all()
with threadpool_limits(limits=2):
    for heat in [heats[0]['heat'],heats[4]['heat'],heats[6]['heat']]:
        row=oxy.loc[(oxy.heat==heat)&(oxy.spacing_factor==1)&(oxy.penalty_factor==1)].iloc[0];h=heatmap[heat]
        f=oxygen_spline(h['time_s'],h['oxygen_m3'],row.spacing_s,row.penalty)
        dd=curves.loc[(curves.heat==heat)&(curves.variant=='raw')&(curves.spacing_factor==1)&(curves.penalty_factor==1)].sort_values('time_s')
        close(f['q'],dd.q_fit,'oxygen_actual_curve',rtol=0,atol=1e-9);close(f['c'],dd.C_fit,'oxygen_actual_integral',rtol=0,atol=1e-9)
checks['oxygen_sensitivity']={'raw_fits':90,'alternative_fits':2,'raw_curves_replayed':3,'solver_and_metric_rows_checked':92,'no_instantaneous_flow_truth':True}

struct=pd.read_csv(RESULTS/'structural_v1/equivalence_checks.csv');assert len(struct)==50 and struct.maximum_output_difference.max()<1e-12
caps=pd.read_csv(RESULTS/'structural_v1/cap_nonidentification_examples.csv');assert np.all(caps.recorded==65535) and np.all(caps.latent>=caps.recorded)
pulses=pd.read_csv(RESULTS/'structural_v1/flow_nonidentification_examples.csv');close(.5*pulses.height_m3_s*pulses.support_width_s,pulses.increment_m3,'pulses');assert np.all(pulses.support_width_s<=.5)
checks['structural']={'equivalence_rows':50,'cap_constructed_examples':len(caps),'flow_constructed_examples':len(pulses),'scope':'Algebra/constructed demonstrations, not empirical physical identification.'}

# Remaining pure-aggregation summary tables.
summary=RESULTS/'phase1_summary_v1'
blockby=block.groupby(['heat','axis','size','method','scoring'],as_index=False)[['rmse','relative_l2']].mean()
for name,computed,keys in [('injection_by_heat.csv',by,['heat','length_frames','multiplier']),('block_by_heat.csv',blockby,['heat','axis','size','method','scoring']),('block_macro.csv',blockby.groupby(['axis','size','method','scoring'],as_index=False)[['rmse','relative_l2']].mean(),['axis','size','method','scoring'])]:
    saved=pd.read_csv(summary/name,float_precision='round_trip');m=saved.merge(computed,on=keys,validate='one_to_one',suffixes=('_saved','_qa'));assert len(m)==len(saved)==len(computed)
    for col in computed.columns:
        if col not in keys:close(m[col+'_saved'],m[col+'_qa'],('summary',name,col),rtol=1e-10,atol=1e-8)
envelope=oxy.groupby('heat',as_index=False).agg(C_rmse_min=('cumulative_rmse_m3','min'),C_rmse_max=('cumulative_rmse_m3','max'),qmax_min=('flow_max','min'),qmax_max=('flow_max','max'),q_p99_min=('flow_p99','min'),q_p99_max=('flow_p99','max'))
saved=pd.read_csv(summary/'oxygen_parameter_envelope.csv',float_precision='round_trip');m=saved.merge(envelope,on='heat',validate='one_to_one',suffixes=('_saved','_qa'))
for col in envelope.columns[1:]:close(m[col+'_saved'],m[col+'_qa'],('envelope',col))

assert BEFORE=={str(p.relative_to(ROOT)):sha(p) for p in files},'A reviewed first-batch input changed during QA'
checks.update(status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',seconds=time.perf_counter()-START,timestamp_utc=datetime.now(timezone.utc).isoformat(),
    prediction_rows=sum(r['prediction_rows'] for r in pred_stats),per_heat_metric_rows=sum(r['per_heat_rows'] for r in pred_stats),macro_metric_rows=sum(r['macro_rows'] for r in pred_stats),
    limitations=['All first-batch numerical outputs checked as stated; no new all-study inner-fit replay. Saved trial selection arithmetic and source-set ledgers checked; one residual and one gating final prediction independently refit.','No first/second-batch scientific figure visual acceptance or final report acceptance.','No independent untouched-test status, clean-spectrum truth, physical flow/delay truth, or causal hardware-domain attribution.'])
save('independent_checks.json',checks);save('input_hashes.json',BEFORE)
progress('complete',prediction_rows=checks['prediction_rows'],per_heat_rows=checks['per_heat_metric_rows'],macro_rows=checks['macro_metric_rows'])
print(json.dumps({k:checks[k] for k in ['status','overall_P2_status','seconds','prediction_rows','per_heat_metric_rows','macro_metric_rows','injection','tail_events','oxygen_sensitivity']},ensure_ascii=False,indent=2))
