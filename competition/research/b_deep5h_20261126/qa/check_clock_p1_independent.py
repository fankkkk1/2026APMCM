"""Independent optional-clock minimal implementation review; QA outputs only."""
from pathlib import Path
from datetime import datetime,timezone
import sys,hashlib,json,subprocess,time,shutil
import numpy as np
from sklearn.model_selection import GroupKFold
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2];SRC=STAGE/'src'
OUT=QA/'independent_clock_p1_v2';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(SRC))
import common
import clock_hgb as clock
from refinement_common import HGB

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name,value):common.save(OUT/name,value)
def serial(x):return json.loads(json.dumps(x,default=lambda v:v.tolist() if isinstance(v,np.ndarray) else v.item()))
sources=[SRC/'clock_hgb.py',SRC/'minimal_clock_hgb.py'];before={p.name:sha(p) for p in sources}
start=time.perf_counter();checks={}
def fit(x,y,xt,config):
    return np.column_stack([HistGradientBoostingRegressor(**{**HGB,**config}).fit(x,y[:,j]).predict(xt) for j in range(2)])

with threadpool_limits(limits=2):
    prior=QA/'independent_clock_p1_v1/author_entry_replay'
    previous=json.loads((prior/'checks.json').read_text(encoding='utf8'))
    assert previous['status']=='PASS' and previous['source_sha256']==before['minimal_clock_hgb.py']
    design=json.loads((prior/'design.json').read_text(encoding='utf8'))
    for source in design['sources']:
        if Path(source['path']).name in before:assert source['sha256']==before[Path(source['path']).name]
    shutil.copytree(prior,OUT/'author_entry_replay')
    shutil.copyfile(prior.parent/'author_entry_replay.log',OUT/'author_entry_replay.log')
    checks['actual_entry_exit_code']=0
    checks['actual_entry_replay_reuse']='The unchanged actual CLI independently exited0 in v1; source hashes rechecked and its result reused after a QA-only analytic horizon correction. No second CLI execution is claimed.'
    print({'phase':'actual_entry_replayed','seconds':time.perf_counter()-start},flush=True)

    full=common.load_heats();heats=[]
    for h in full:
        if h['attachment'] not in [1,2,5,7]:continue
        n=len(h['time_s'])
        heats.append({k:v[:600].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==n else v for k,v in h.items()})
    candidates=[(0.,0.),(10.,100.),(30.,400.)]
    config={'max_iter':20,'max_leaf_nodes':3,'min_samples_leaf':20}
    data=clock.ClockData(heats,candidates,config);held=data.groups[0]
    assert len(data.y)==1338 and data.proc.shape==(1338,2)
    assert all(v==0 for v in data.changed_counter_rows.values())
    support_rows=[]
    for h in heats:
        t=h['time_s'];C=h['oxygen_m3'];rows=data.g==h['heat'];v=data.v[rows]
        uu={candidate:clock.source_time(h,*candidate) for candidate in clock.CANDIDATES}
        full_support=np.logical_and.reduce([np.isfinite(u)&(u>=10) for u in uu.values()])
        assert np.array_equal(v,t[full_support])
        vi=np.rint(v/.5).astype(int)
        previous=np.maximum(vi-20,0);span=t[vi]-t[previous]
        q10=np.divide(C[vi]-C[previous],span,out=np.zeros_like(span),where=span>0)
        expected=np.column_stack([C[vi]/1000,q10/10]).astype(np.float32)
        assert np.array_equal(data.proc[rows],expected)
        state=clock.optical_state(h)
        for candidate in candidates:
            u=data.us[candidate][rows]
            right=np.searchsorted(t,u,side='left');left=np.maximum(right-1,0)
            assert np.all(t[right]<=v+1e-9) and np.all(u<=v)
            predicted=np.column_stack([np.interp(u,t,state[:,j]) for j in range(686)]).astype(np.float32)
            assert np.allclose(predicted,data.all_x[candidate][rows],rtol=0,atol=2e-6)
        support_rows.append({'heat':h['heat'],'rows':len(v),'full24_and_small3_support_equal':True})
    checks['source_state_and_receiver_process']={'native_heats':support_rows,'rows':len(data.y),'state_columns':686,'fused_columns':688,'receiver_process_exact':True,'independent_state_interpolation_max_tolerance':2e-6}

    # Independent future-input and other-heat isolation at native decision keys.
    altered=[];cut=400
    for i,h in enumerate(heats):
        z={k:v.copy() if isinstance(v,np.ndarray) else v for k,v in h.items()}
        if i==0:
            z['oxygen_m3'][cut+1:]+=1e4;z['intensity'][cut+1:]+=1e5
        altered.append(z)
    future=clock.ClockData(altered,candidates,config)
    original_keys=list(zip(data.g.tolist(),data.v.tolist()));new_keys=list(zip(future.g.tolist(),future.v.tolist()))
    lookup={key:i for i,key in enumerate(new_keys)}
    for i,key in enumerate(original_keys):
        if key[0]==heats[0]['heat'] and key[1]>heats[0]['time_s'][cut]:continue
        j=lookup[key]
        for candidate in candidates:
            assert data.us[candidate][i]==future.us[candidate][j]
            assert np.array_equal(data.all_x[candidate][i],future.all_x[candidate][j])
        assert np.array_equal(data.proc[i],future.proc[j])
    checks['prefix_and_other_heat_support_invariance']=True

    # Frozen helper analytic/plateau semantics, with an independent available-frame failure.
    t=np.arange(0,400.5,.5)
    for q in [2.,5.,9.]:
        synthetic={'time_s':t,'oxygen_m3':3.+q*t}
        for tau,k in [(0,0),(10,50),(30,400)]:
            u=clock.source_time(synthetic,tau,k);valid=np.isfinite(u)
            assert np.max(abs(u[valid]-(t[valid]-tau-k/q)))<1e-10
        assert not np.isfinite(clock.source_time(synthetic,0,1e6)).any()
    pt=np.array([0.,.5,1.,1.5,2.]);pc=np.array([0.,1.,1.,2.,3.])
    assert np.allclose(clock.generalized_inverse(pt,pc,np.array([1.,1.5])),[.5,1.25],rtol=0,atol=1e-12)
    assert np.array_equal(clock.source_time({'time_s':pt,'oxygen_m3':pc},0,0),pt)
    try:clock.sample_available_state(pt,np.zeros((5,2)),np.array([1.25]),np.array([1.]))
    except AssertionError:pass
    else:raise AssertionError('Future optical bracket accepted')
    checks['analytic_and_availability_boundaries']=True

    # The implementation's selected outputs and an independent sklearn reconstruction.
    author_results={};author_choices=[]
    for budget in ['state686','state_process688']:
        p,row=data.select(held,budget);author_results[budget]=p;author_choices.append(row)
    # Deliberately alter held labels before independent selection/final reconstruction.
    data.y[data.g==held]=-1e6
    reconstructed=[]
    for budget,row in zip(['state686','state_process688'],author_choices):
        train=data.g!=held;test=~train;y=data.y[train];g=data.g[train]
        folds=list(GroupKFold(3).split(y,groups=g));trials=[];scales=[]
        for candidate in candidates:
            x=data.x(candidate,budget)[train];losses=[]
            for fitix,valix in folds:
                p=fit(x[fitix],y[fitix],x[valix],config)
                scale=np.maximum(np.std(y[fitix],axis=0,ddof=1),.01)
                for heat in np.unique(g[valix]):
                    take=g[valix]==heat
                    per_gas=np.mean(abs(np.maximum(p[take],0)-y[valix][take]),axis=0)/scale
                    losses.append(float(per_gas.mean()))
            trials.append({'tau0_s':candidate[0],'k_m3':candidate[1],'loss':float(np.mean(losses))})
        for one,two in zip(row['trials'],trials):assert abs(one['loss']-two['loss'])<1e-12
        minimum=min(z['loss'] for z in trials)
        chosen=min((z for z in trials if z['loss']<=minimum+1e-12),key=lambda z:(z['tau0_s'],z['k_m3']))
        assert chosen['tau0_s']==row['selected']['tau0_s'] and chosen['k_m3']==row['selected']['k_m3']
        assert [(z['tau0_s'],z['k_m3']) for z in row['near_optimal']]==[(z['tau0_s'],z['k_m3']) for z in trials if z['loss']<=1.05*minimum]
        S=set(data.groups)-{held};seen=[]
        for (fitix,valix),ledger in zip(folds,row['inner_folds']):
            A,V=set(ledger['training_heats']),set(ledger['validation_heats'])
            assert not A&V and A|V==S and held not in A|V
            assert A==set(g[fitix]) and V==set(g[valix])
            assert np.array_equal(np.maximum(y[fitix].std(axis=0,ddof=1),.01),ledger['scale'])
            seen+=list(V)
        assert set(row['source_heats'])==S and sorted(seen)==sorted(S)
        candidate=(chosen['tau0_s'],chosen['k_m3']);x=data.x(candidate,budget)
        p=fit(x[train],data.y[train],x[test],config)
        assert np.allclose(p,author_results[budget],rtol=0,atol=1e-12)
        reconstructed.append({'budget':budget,'selected':chosen,'rows':int(test.sum()),'shared_two_gas_clock':True,'held_label_mutation_independent_reconstruction':True})
    save('independent_choices.json',author_choices)
    for budget,p in author_results.items():np.save(OUT/(budget+'_prediction.npy'),p)
    checks['independent_fold_loss_and_final_fit_reconstructions']=reconstructed

assert before=={p.name:sha(p) for p in sources},'Frozen clock sources changed'
checks.update(status='PASS',seconds=time.perf_counter()-start,timestamp_utc=datetime.now(timezone.utc).isoformat(),source_hashes=before,
    scope='Smallest real-slice D implementation review; no complete24grid HGB timing pilot or full ten-heat performance/physical-delay acceptance.')
checks['qa_revision_note']='The v1 extended analytic oracle used a200s synthetic axis for a230s delay (q2,tau30,k400), leaving no valid source history and causing max(empty). V2 extends the synthetic axis to400s. The all-NaN response was correct; no author source changed. Partial v1 evidence is preserved.'
save('independent_checks.json',checks)
print(json.dumps(serial(checks),indent=2,ensure_ascii=False))
