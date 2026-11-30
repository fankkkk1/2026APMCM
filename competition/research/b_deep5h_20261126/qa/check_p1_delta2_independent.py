"""Independent minimal ABC implementation checks; outputs restricted to QA."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,subprocess,sys,time
import numpy as np
import pandas as pd
from scipy.interpolate import BSpline
from numpy.polynomial.legendre import leggauss
from threadpoolctl import threadpool_limits

QA=Path(__file__).resolve().parent
STAGE=QA.parent
ROOT=STAGE.parents[2]
SRC=STAGE/'src'
OUT=QA/'independent_p1_delta2_v1'
OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(SRC))
import common
import q1_gain as a
import q1_stress
import q2_curvature as b
import q3_representation as c
from refinement_counter import safe_fit,gap
from refinement_featurebank import external93

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):common.save(p,v)
def serial(v):return json.loads(json.dumps(v,default=lambda x:x.tolist() if isinstance(x,np.ndarray) else x.item()))
SOURCES=[SRC/n for n in ['q1_gain.py','q2_curvature.py','q3_representation.py','minimal_delta2.py']]
before={p.name:sha(p) for p in SOURCES}
start=time.perf_counter()
checks={}

def med(v,axis=0):
    ok=np.isfinite(v).any(axis=axis)
    safe=np.where(np.expand_dims(ok,axis),v,0.)
    return np.nanmedian(safe,axis=axis),ok

def stats(x,width,axis):
    pad=[(0,0),(0,0)];pad[axis]=(width//2,width//2)
    p=np.pad(x,pad,mode='edge')
    m=np.empty_like(x);d=np.empty_like(x);valid=np.empty(x.shape,bool)
    for i in range(x.shape[axis]):
        v=p[i:i+width,:] if axis==0 else p[:,i:i+width]
        center,ok=med(v,axis)
        mad,_=med(abs(v-np.expand_dims(center,axis)),axis)
        if axis==0:m[i,:]=center;d[i,:]=mad;valid[i,:]=ok
        else:m[:,i]=center;d[:,i]=mad;valid[:,i]=ok
    return m,d,valid

def gain_oracle(raw):
    cap=raw==65535
    L=np.log1p(raw);masked=np.where(cap,np.nan,L)
    reference,_,rv=stats(masked,31,0)
    gain,gv=med(np.where(~cap&rv,L-reference,np.nan),1)
    gain=np.where(gv,gain,0.)
    R=np.where(cap,np.nan,L-gain[:,None])
    wm,wd,wv=stats(R,7,1)
    wz=np.where(wv&~cap,(R-wm)/np.maximum(1.4826*wd,.005),0.)
    result={}
    for name,width,dual in [('M1_gain_T9',9,False),('M2_gain_T5_W7',5,True),('M3_gain_T31_W7',31,True)]:
        tm,td,tv=stats(R,width,0)
        z=np.where(tv&~cap,(R-tm)/np.maximum(1.4826*td,.005),0.)
        temporal=abs(z)>6;threshold=temporal&(abs(wz)>6) if dual else temporal
        support=np.zeros(raw.shape,int)
        for channel in range(raw.shape[1]):
            for other in range(max(0,channel-2),min(raw.shape[1],channel+3)):
                if other!=channel:support[:,channel]+=(z[:,channel]*z[:,other]>0)&(abs(z[:,other])>=3)
        repair=threshold&~cap&tv&(support<2)&~(temporal.mean(axis=1)>=.25)[:,None]
        if dual:repair&=wv
        out=raw.copy();pred=np.expm1(gain[:,None]+tm)
        out[repair]=np.clip(pred[repair],0,65535)
        result[name]=(out,repair,threshold,gain)
    return result

def physical_audit(t,observed,keep,fit,eta):
    f=BSpline(fit['knots'],fit['coefficients'],3,extrapolate=False)
    primitive=f.antiderivative()
    assert np.max(abs(fit['c']-(observed[0]+primitive(t)-primitive(t[0]))))<1e-9
    x,w=leggauss(6);breaks=np.unique(fit['knots']);integral=0.
    for left,right in zip(breaks[:-1],breaks[1:]):
        xx=(left+right)/2+(right-left)/2*x
        integral+=float(np.dot(w,f(xx,nu=2)**2)*(right-left)/2)
    rough=b.T_SCALE**3/b.Q_SCALE**2*integral
    assert np.isclose(rough,fit['roughness_dimensionless'],rtol=1e-9,atol=1e-10)
    residual=(fit['c'][keep]-observed[keep])/fit['scale_c']
    ab=abs(residual)
    rho=np.where(ab<=1.345,.5*residual**2,1.345*(ab-.5*1.345))
    objective=float(rho.mean()+eta/2*rough)
    assert np.isclose(objective,fit['objective_history'][-1],rtol=1e-9,atol=1e-10)
    assert fit['status']>0 and fit['iterations']<30
    assert fit['coefficients'].min()>=-1e-10 and fit['q'].min()>=-1e-10
    return {'objective_recomputed':objective,'roughness_recomputed':rough,'projected_gradient_max':fit['projected_gradient_max'],'iterations':fit['iterations']}

with threadpool_limits(limits=2):
    # Actual public entry point, unchanged, with an exclusive QA destination.
    cmd=[sys.executable,'-B','-X','utf8',str(SRC/'minimal_delta2.py'),'--output',str(OUT/'author_entry_replay')]
    run=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf8',timeout=120)
    (OUT/'author_entry_replay.log').write_text(run.stdout+run.stderr,encoding='utf8')
    assert run.returncode==0,run.stdout+run.stderr
    checks['actual_entry_exit_code']=run.returncode
    heats=common.load_heats()

    # Independent scalar-window gain/repair oracle on two genuine grid domains.
    gain_rows=[]
    for h in [heats[0],heats[4]]:
        raw=h['intensity'][20:157,300:427].copy()
        raw[68,63]=65535
        raw[69,80:85]*=.25
        expected=gain_oracle(raw);actual=a.gain_methods(raw)
        for name,(clean,D,T,gain) in expected.items():
            out,Dp,Tp,meta=actual[name]
            assert np.array_equal(D,Dp) and np.array_equal(T,Tp)
            assert np.array_equal(clean,out) and np.array_equal(gain,meta['gain'])
            gain_rows.append({'heat':h['heat'],'method':name,'repairs':int(D.sum()),'oracle_exact':True})
        for name,(clean,D,T,meta) in actual.items():
            assert np.array_equal(clean[~D],raw[~D])
            assert np.array_equal(clean[raw==65535],raw[raw==65535])
    checks['gain_independent_window_oracle']=gain_rows

    # Replay actual first-batch sparse cases from both domains, with all four methods.
    replay_rows=[]
    for h in [heats[0],heats[4]]:
        path=sorted((STAGE/'results/injection_v1').glob(f"cases_{h['heat']}_*.npz"))[0]
        with np.load(path) as z:
            raw=z['reference'];baseline=a.gain_methods(raw)
            keys=sorted(k[:-len('_injection_rc')] for k in z.files if k.endswith('_injection_rc'))
            for key in [keys[0],keys[-1]]:
                ij=z[key+'_injection_rc'];inj=raw.copy();inj[ij[:,0],ij[:,1]]=z[key+'_injection_values']
                old=inj.copy();rr=z[key+'_repair_rc'];old[rr[:,0],rr[:,1]]=z[key+'_repair_values']
                methods=a.gain_methods(inj)
                assert np.array_equal(methods[a.METHODS[0]][0],old)
                A=a.unpack(z,key+'_A',raw.shape)
                evaluate=A.copy();evaluate[:30]=False;evaluate[-30:]=False
                assert evaluate.any() and not evaluate[:30].any() and not evaluate[-30:].any()
                encoded={'reference':raw}
                for name,(clean,Dp,Tp,meta) in methods.items():
                    _,D,T,_=baseline[name]
                    q1_stress.save_case(encoded,name,raw,inj,clean,A,D,Dp,T,Tp)
                    rc=encoded[name+'_injection_rc'];reconstructed=raw.copy();reconstructed[tuple(rc.T)]=encoded[name+'_injection_values']
                    rc=encoded[name+'_repair_rc'];reconstructed[tuple(rc.T)]=encoded[name+'_repair_values']
                    assert np.array_equal(reconstructed,clean)
                    assert np.array_equal(clean[~Dp],inj[~Dp])
                np.savez_compressed(OUT/f"gain_replay_{h['heat']}_{key}.npz",**encoded)
                replay_rows.append({'heat':h['heat'],'case':key,'A':int(A.sum()),'Aeval':int(evaluate.sum()),'methods':4})
    checks['actual_sparse_gain_replays']=replay_rows

    # All-invalid statistics and cap/negative-coherence controls beyond author status.
    allcap=np.full((75,31),65535.)
    for name,(x,D,T,meta) in a.gain_methods(allcap).items():
        assert np.array_equal(x,allcap) and not D.any()
        if name!=a.METHODS[0]:assert meta['gain_fallback_rows']==75 and meta['gain_invalid'].all()
    base=np.full((137,51),1000.)
    negative=base.copy();negative[68,23:28]=250
    for x,D,T,meta in a.gain_methods(negative).values():assert not D[68,23:28].any()
    outside=base.copy();outside[:38]=2000;outside[99:]=500
    one,two=a.gain_methods(base),a.gain_methods(outside)
    for name in a.METHODS:
        assert np.array_equal(one[name][0][68],two[name][0][68])
        assert np.array_equal(one[name][1][68],two[name][1][68])
    checks['gain_cap_context_controls']=True

    # Original-model objective/penalty checks, real hidden-value mutation and old baseline.
    physical_rows=[]
    for h in [heats[0],heats[4]]:
        t=h['time_s'][:300];observed=h['oxygen_m3'][:300]
        keep=~gap(300,.4)
        for spacing,eta in [(2.5,1e-5),(5.,1e-4),(20.,1e-2)]:
            f=b.physical_flow(t,observed,spacing,eta,keep)
            row=physical_audit(t,observed,keep,f,eta)
            for value in [np.nan,1e9]:
                changed=observed.copy();changed[~keep]=value
                altered=b.physical_flow(t,changed,spacing,eta,keep)
                assert np.array_equal(f['q'],altered['q']) and np.array_equal(f['c'],altered['c'])
                assert f['scale_c']==altered['scale_c'] and f['objective_history']==altered['objective_history']
            physical_rows.append({'heat':h['heat'],'spacing':spacing,'eta':eta,**row})
        # Reconstruct two small inner selection ledgers with outer-hidden NaNs.
        def choose(values):
            rows=[]
            outer=gap(300,.4)
            for eta in [1e-5,1e-3]:
                errors=[]
                for fraction in [.32,.68]:
                    inner=gap(300,fraction)&~outer
                    f=b.physical_flow(t,values,10.,eta,~(outer|inner))
                    errors.append(float(np.sqrt(np.mean((f['c'][inner]-values[inner])**2))))
                rows.append({'eta':eta,'loss':float(np.mean(errors))})
            best=min(r['loss'] for r in rows)
            return max((r for r in rows if r['loss']<=best+1e-12),key=lambda r:r['eta']),rows
        selected,trials=choose(observed)
        altered=observed.copy();altered[~keep]=np.nan
        selected2,trials2=choose(altered)
        assert selected==selected2 and trials==trials2
    checks['physical_original_objective_audits']=physical_rows
    checks['physical_nested_outer_hidden_invariance']=True

    old_dir=ROOT/'competition/logs/repro/b_refinement_20261126_1011/counter_nested_v1'
    old=pd.read_csv(old_dir/'outer_block_metrics.csv');inner=pd.read_csv(old_dir/'inner_selection.csv')
    checked=0
    for (heat,fraction),dd in inner.groupby(['heat','outer_fraction']):
        best=dd.inner_rmse_m3.min();near=dd.loc[dd.inner_rmse_m3<=1.02*best]
        chosen=near.sort_values(['spacing_s','penalty'],ascending=False).iloc[0]
        row=old.loc[(old.heat==heat)&(old.model=='positive_integrated')&np.isclose(old.outer_fraction,fraction)].iloc[0]
        assert row.chosen_spacing_s==chosen.spacing_s and row.chosen_penalty==chosen.penalty
        checked+=1
    old_rows=[]
    for h in [heats[0],heats[4]]:
        fraction=.4;hidden=gap(len(h['time_s']),fraction)
        p=old.loc[(old.heat==h['heat'])&(old.model=='positive_integrated')&np.isclose(old.outer_fraction,fraction)].iloc[0]
        f=safe_fit(h,~hidden,p.chosen_spacing_s,p.chosen_penalty)
        value=float(np.sqrt(np.mean((f['c'][hidden]-h['oxygen_m3'][hidden])**2)))
        assert abs(value-p.rmse_m3)<1e-8
        changed={**h,'oxygen_m3':h['oxygen_m3'].copy()};changed['oxygen_m3'][hidden]=np.nan
        altered=safe_fit(changed,~hidden,p.chosen_spacing_s,p.chosen_penalty)
        assert np.array_equal(f['c'],altered['c'])
        old_rows.append({'heat':h['heat'],'fraction':fraction,'rmse_recomputed':value,'saved_rmse':float(p.rmse_m3)})
    checks['old_nested_parameter_choices_reaggregated']=checked
    checks['old_baseline_actual_replays']=old_rows

    # Feature mechanics on both native grids, all coordinate perturbations.
    repr_rows=[]
    for h in [heats[0],heats[4]]:
        small={k:v[:180].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==len(h['time_s']) else v for k,v in h.items()}
        prefix={k:v[:74].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==180 else v for k,v in small.items()}
        changed={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in small.items()};changed['intensity'][74:]+=1e5
        for delta in c.DELTAS:
            base=c.make93(small,'base93',delta)
            assert np.array_equal(base,external93({**small,'wavelength_nm':small['wavelength_nm']+delta}))
            for variant in ['base93','edge93','quad93','uv93']:
                out=c.make93(small,variant,delta)
                assert out.shape==(180,93) and np.isfinite(out).all()
                assert np.array_equal(out[:74],c.make93(prefix,variant,delta))
                assert np.array_equal(out[:74],c.make93(changed,variant,delta)[:74])
                if variant in ['edge93','quad93']:assert np.array_equal(out[:,82:],base[:,82:])
                if variant=='uv93':assert np.array_equal(out[:,92],base[:,92])
                repr_rows.append({'heat':h['heat'],'variant':variant,'delta':delta,'prefix_exact':True})
            # Independent native PWL quadrature oracle for three boxes/frames.
            w=small['wavelength_nm']+delta;edges=np.arange(350.,1007.,16.)
            for box in [0,25,40]:
                left,right=edges[box:box+2]
                nodes=np.r_[left,w[(w>left)&(w<right)],right]
                weights=c.band_weights(w,left,right)
                assert abs(weights.sum()-1)<1e-12
                for frame in [0,20,100]:
                    values=np.interp(nodes,w,small['intensity'][frame])
                    expected=np.trapezoid(values,nodes)/(right-left)
                    assert np.isclose(small['intensity'][frame]@weights,expected,rtol=1e-12,atol=1e-8)
    checks['representation_prefix_and_invariant_cases']=repr_rows
    assert c.ORDER['base93']<c.ORDER['quad93']<c.ORDER['edge93']<c.ORDER['uv93']
    assert c.ORDER['base95']<c.ORDER['quad95']<c.ORDER['edge95']<c.ORDER['uv95']
    full,banks,jitter=c.cache_representations()
    expected_dims={'base93':93,'edge93':93,'quad93':93,'uv93':93,'contrast6':6,'contrast_brightness_quality11':11,'oxygen':1,'base95':95,'edge95':95,'quad95':95,'uv95':95,'C_contrast7':7,'C_brightness5':5,'C_contrast_brightness_quality12':12}
    assert {k:v.shape[1] for k,v in banks.items()}==expected_dims
    assert np.array_equal(banks['base93'],full['x93'])
    for name in ['base93','edge93']:assert np.array_equal(jitter[0.][name],banks[name])
    checks['representation_dimensions']=expected_dims

    use=np.isin(full['attachment'],[1,2,5,7])&(full['t']<150)
    d={k:v[use].copy() for k,v in full.items()};bb={k:v[use].copy() for k,v in banks.items()}
    config={'max_iter':20,'max_leaf_nodes':3,'min_samples_leaf':20}
    choices=[]
    for H in [0,60]:
        data=c.representation_data(d,bb,H,config)
        for held in data.groups:
            pred,ch=c.select_outer(data,held)
            for row in ch:
                S=set(row['sources']);seen=[]
                assert held not in S and len(S)==3
                for fold in row['inner_folds']:
                    A,V=set(fold['training']),set(fold['validation'])
                    assert A|V==S and not A&V and held not in A|V
                    seen+=list(V)
                assert sorted(seen)==sorted(S)
                for gas in range(2):
                    best=min(r['loss'][gas] for r in row['trials'])
                    near=[r for r in row['trials'] if r['loss'][gas]<=best+1e-12]
                    chosen=min(near,key=lambda r:(r['dimension'],c.ORDER[r['bank']],r['bank']))
                    assert row['selected_CO2_CO'][gas]==chosen['bank']
            choices.extend([{'H':H,**row} for row in ch])
        save(OUT/f'representation_fit_ledger_H{H}.json',data.ledger)
    save(OUT/'representation_choices.json',choices)
    original=c.representation_data(d,bb,0,config);held=original.groups[0]
    pred,ch=c.select_outer(original,held)
    altered={k:v.copy() for k,v in d.items()};altered['y'][altered['g']==held]=-1e6
    changed_banks={k:v.copy() for k,v in bb.items()};future=(d['g']==held)&(d['t']>100)
    for v in changed_banks.values():v[future]+=1000
    other=c.representation_data(altered,changed_banks,0,config);p2,ch2=c.select_outer(other,held)
    early=d['t'][original.target][original.g==held]<=100
    assert serial(ch)==serial(ch2)
    for budget in pred:assert np.array_equal(pred[budget][early],p2[budget][early])
    checks['representation_nested_isolation']={'outer_conditions':8,'candidate_groups':2,'outer_label_and_future_input_invariance':True,'inner_folds_exact_complements':True}

    # Actual jitter wrapper with only a small data/budget substitution in this QA process.
    jj={delta:{name:v[use].copy() for name,v in dd.items()} for delta,dd in jitter.items()}
    original_cache,original_data,original_fit=c.cache_representations,c.representation_data,c.fit_hgb
    c.cache_representations=lambda:(d,bb,jj)
    c.representation_data=lambda dd,bks,H=0:original_data(dd,bks,H,config)
    fit_calls=[]
    def small_fit(x,y,xt):
        fit_calls.append({'n_train':len(y),'n_test':len(xt),'dimension':x.shape[1]})
        return common.fit_hgb(x,y,xt,config=config)
    c.fit_hgb=small_fit
    jitter_out=OUT/'jitter_wrapper';jitter_out.mkdir();c.jitter_study(jitter_out)
    predictions=pd.read_csv(jitter_out/'predictions.csv')
    assert len(fit_calls)==16
    assert not predictions.duplicated(['heat','gas','target_time_s','model','delta_nm']).any()
    assert np.isfinite(predictions[['truth','prediction_raw','prediction']].to_numpy()).all()
    original=c.representation_data(d,bb,0)
    for held in original.groups:
        S=tuple(h for h in original.groups if h!=held);test=original.g==held
        for name in ['base93','edge93','contrast6','C_contrast7']:
            baseline=original.pool(S,name)[test]
            for j,gas in enumerate(['CO2','CO']):
                values=predictions.loc[(predictions.heat==held)&(predictions.model==name)&(predictions.gas==gas)&(predictions.delta_nm==0)].sort_values('target_time_s').prediction_raw.to_numpy()
                assert np.allclose(values,baseline[:,j],rtol=0,atol=1e-12)
    c.cache_representations,c.representation_data,c.fit_hgb=original_cache,original_data,original_fit
    checks['jitter_wrapper']={'prediction_rows':len(predictions),'fit_calls':len(fit_calls),'nominal_zero_delta_replays':32,'test_deltas':c.DELTAS,'no_delta_refit':True}

assert before=={p.name:sha(p) for p in SOURCES},'Source changed during independent review'
checks['status']='PASS';checks['source_hashes']=before
checks['seconds']=time.perf_counter()-start;checks['timestamp_utc']=datetime.now(timezone.utc).isoformat()
checks['scope']='ABC smallest-real-slice implementation review; no all-heat/full-budget rerun, performance conclusion, final figure or deferred D implementation.'
save(OUT/'independent_checks.json',checks)
print(json.dumps(serial(checks),indent=2,ensure_ascii=False))
