"""Independent local P1 QA. Writes only under this QA directory."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import subprocess
import sys
import time
import shutil

import numpy as np
import pandas as pd
from scipy.integrate import fixed_quad
from threadpoolctl import threadpool_limits

QA = Path(__file__).resolve().parent
STAGE = QA.parent
ROOT = STAGE.parents[2]
SRC = STAGE / "src"
OUT = QA / "independent_p1_v2"
OUT.mkdir(exist_ok=False)
sys.path.insert(0, str(SRC))
import common
import q1_stress as q1
import q2_diagnostics as q2
import q3_nested as q3
import q3_ablation as ab
from feasibility import oxygen_spline

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def save(p, value):
    common.save(p, value)

SOURCES = [SRC / name for name in ["common.py", "q1_stress.py", "q2_diagnostics.py", "q3_nested.py", "minimal.py", "q3_ablation.py"]]
BEFORE = {p.name: sha(p) for p in SOURCES}
START = time.perf_counter()
checks = {}

def copied(h):
    return {k: v.copy() if isinstance(v, np.ndarray) else v for k, v in h.items()}

def jsonable(x):
    return json.loads(json.dumps(x, default=lambda z: z.tolist() if isinstance(z, np.ndarray) else z.item()))

with threadpool_limits(limits=2):
    # Execute the actual entry point with a new absolute QA output path.
    replay = OUT / "author_entry_replay"
    cmd = [sys.executable, "-B", "-X", "utf8", str(SRC / "minimal.py"), "--output", str(replay)]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf8", timeout=90)
    (OUT / "author_entry_replay.log").write_text(run.stdout + run.stderr, encoding="utf8")
    assert run.returncode == 0, run.stdout + run.stderr
    checks["actual_entry_exit"] = run.returncode

    heats = common.load_heats()
    full = common.cache_data()
    assert len(heats) == 10 and len(full["t"]) == 13589
    # Recompute rather than accepting the cache receipt's status.
    assembled = {k: [] for k in full}
    for h in heats:
        bank = common.features(h)
        for k, value in {
            "x93": bank["optical93"], "proc16": bank["fusion93_process16"][:, 93:],
            "C": h["oxygen_m3"], "y": h["gas"], "t": h["time_s"],
            "g": np.repeat(h["heat"], len(h["time_s"])),
            "keep": common.quality_mask(h["heat"], h["time_s"]),
            "attachment": np.repeat(h["attachment"], len(h["time_s"]))
        }.items(): assembled[k].append(value)
    for key in full:
        fresh = np.concatenate(assembled[key])
        assert np.array_equal(fresh, full[key]), key
    checks["cache_fresh_recomputation"] = {"heats": 10, "rows": 13589, "arrays": sorted(full), "exact": True}

    # Corrupt a QA-only receipt; the real cache and its receipt remain untouched.
    cache_sources=[SRC/"common.py",common.FROZEN/"refinement_featurebank.py",common.FROZEN/"refinement_common.py"]
    source_key=hashlib.sha256("".join(sha(p) for p in cache_sources).encode()).hexdigest()[:12]
    real_cache=STAGE/f"results/feature_cache_{source_key}.npz"
    cache_test=OUT/"cache_source_guard"
    (cache_test/"results").mkdir(parents=True)
    local_cache=cache_test/"results"/real_cache.name
    shutil.copyfile(real_cache,local_cache)
    receipt=json.loads(real_cache.with_suffix('.json').read_text(encoding='utf8'))
    receipt['sources'][0]['sha256']='0'*64
    save(local_cache.with_suffix('.json'),receipt)
    original_stage=common.STAGE
    try:
        common.STAGE=cache_test
        try: common.cache_data()
        except ValueError as error: assert 'source drift' in str(error)
        else: raise AssertionError('Stale source receipt accepted')
    finally: common.STAGE=original_stage
    checks['cache_source_corruption_rejected']=True

    # Causal bank: both wavelength-grid domains, beginning and later prefixes.
    prefix_tests = 0
    for h in [heats[0], heats[4]]:
        bank = common.features(h)
        for cut in [0, 1, 3, 17, 123]:
            altered = copied(h)
            altered["intensity"][cut+1:] += 100000
            altered["oxygen_m3"][cut+1:] += 10000
            prefix = {k: v[:cut+1].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0] == len(h["time_s"]) else v for k,v in h.items()}
            changed, short = common.features(altered), common.features(prefix)
            for k in bank:
                assert np.array_equal(bank[k][:cut+1], changed[k][:cut+1])
                assert np.array_equal(bank[k][:cut+1], short[k])
                prefix_tests += 2
    checks["raw_feature_prefix_comparisons"] = prefix_tests

    targets = []
    for H in [0, 20, 60]:
        origin, target = common.paired(full, H, True)
        assert np.array_equal(full["g"][origin], full["g"][target])
        assert np.all(full["t"][target] - full["t"][origin] == H)
        assert np.all(full["t"][target] >= 60)
        targets.append(target)
    assert all(np.array_equal(targets[0], target) for target in targets[1:])
    checks["horizon_pairing"] = {"horizons_s": [0,20,60], "common_receiver_rows": len(targets[0]), "exact": True}

    # Real Q1 reference windows: saved patches and masks independently unpacked.
    q1cases = []
    for h in [heats[0], heats[4]]:
        raw = h["intensity"][20:157].copy()
        _, D, T = q1.rule(raw)
        for length in [1,3,5]:
            ix = q1.injection_positions(raw,length,np.random.default_rng(93+length),count=12)
            assert len(ix) > 0
            assert np.all((raw[tuple(ix.T)] >= 100) & (raw[tuple(ix.T)] <= 16000))
            masks = []
            for m in [.25,4.]:
                inj,A = q1.apply_injection(raw,ix,m)
                clean,Dp,Tp = q1.rule(inj)
                assert np.max(inj) <= 65535 and not np.any((inj==65535)&(raw!=65535))
                metrics = q1.summarize_case(raw,inj,clean,A,D,Dp,Tp,{})
                assert metrics["n_injected"] == int(A.sum())
                assert metrics["off_injection_new_repairs"] == np.count_nonzero(Dp & ~(D | A))
                assert np.isclose(metrics["rmse_recovery"], np.linalg.norm(clean[A]-raw[A])/np.sqrt(A.sum()),rtol=1e-12,atol=1e-9)
                encoding = {}
                q1.save_case(encoding,"x",raw,inj,clean,A,D,Dp,T,Tp)
                for name, expected in [("A",A),("D",D),("Dp",Dp),("T",T),("Tp",Tp)]:
                    mask = np.unpackbits(encoding["x_"+name],count=raw.size).reshape(raw.shape).astype(bool)
                    assert np.array_equal(mask,expected)
                reconstructed = raw.copy()
                r,c = encoding["x_injection_rc"].T
                reconstructed[r,c] = encoding["x_injection_values"]
                assert np.array_equal(reconstructed,inj)
                r,c = encoding["x_repair_rc"].T
                reconstructed[r,c] = encoding["x_repair_values"]
                assert np.array_equal(reconstructed,clean)
                masks.append(A)
                q1cases.append({"heat":h["heat"],"length":length,"m":m,"nodes":int(A.sum()),"repair_recall":metrics["repair_recall"]})
            assert np.array_equal(*masks)
    save(OUT/"q1_real_cases.json",q1cases)
    checks["q1_real_patch_roundtrips"] = len(q1cases)

    raw=np.full((41,51),1000.)
    raw[10,10]=4000
    _,D,T=q1.rule(raw)
    inj,A=q1.apply_injection(raw,np.array([[10,10],[20,25]]),.25)
    clean,Dp,Tp=q1.rule(inj)
    m=q1.summarize_case(raw,inj,clean,A,D,Dp,Tp,{})
    assert D[10,10] and not D[20,25]
    assert m["incremental_recall"]==float(Dp[A&~D].mean())
    for dim, coord in [(0,np.arange(41.)),(1,np.arange(51.))]:
        hidden=np.zeros(raw.shape[dim],bool)
        hidden[18:23]=True
        changed=raw.copy()
        if dim==0: changed[hidden,:]=9e8
        else: changed[:,hidden]=9e8
        for method in ["linear","PCHIP"]:
            assert np.array_equal(q1.interpolate_gap(coord,raw,hidden,dim,method),q1.interpolate_gap(coord,changed,hidden,dim,method))
    nearcap=np.full((41,51),40000.)
    nearcap[20,20:31]=65535
    assert np.array_equal(q1.rule(nearcap)[0][20,20:31],nearcap[20,20:31])
    checks["q1_mask_overlap_and_hidden_axes"]={"baseline_overlap_present":True,"hidden_axis_methods":4,"natural_caps_retained":True}

    # Recompute two real oxygen fits' original-model integrals independently.
    oxygen=[]
    for h in [heats[0],heats[4]]:
        t,c=h["time_s"][:200],h["oxygen_m3"][:200]
        fit=oxygen_spline(t,c,10.,.001)
        assert fit["status"]>0 and fit["iterations"]<30
        assert fit["coefficients_min"]>=-1e-10 and fit["q"].min()>=-1e-10
        breaks=np.unique(fit["knots"])
        val=sum(float(fixed_quad(fit["function"],a,b,n=3)[0]) for a,b in zip(breaks[:-1],breaks[1:]))
        err=abs(val-(fit["c"][-1]-fit["c"][0]))
        assert err<1e-9
        oxygen.append({"heat":h["heat"],"status":fit["status"],"iterations":fit["iterations"],"quadrature_difference_m3":err})
    checks["oxygen_independent_quadrature"]=oxygen

    use=np.isin(full["attachment"],[1,2,5,7])&(full["t"]<150)
    d={k:v[use].copy() for k,v in full.items()}
    config={"max_iter":20,"max_leaf_nodes":3,"min_samples_leaf":20}
    nested=[]
    baselines={}
    for H in [0,20,60]:
        data=q3.Data(d,H,True,config)
        for held in data.groups:
            rp,rb,rc=q3.residual_outer(data,held,"optical93")
            gp,gb,gc=q3.gating_outer(data,held)
            assert np.isfinite(rp).all() and np.isfinite(gp).all()
            S=set(data.groups)-{held}
            assert set(rc["sources"])==set(gc["sources"])==S
            expected_alpha=np.array([min(r["alpha"] for r in rc["trials"] if r["loss"][j]<=min(z["loss"][j] for z in rc["trials"])+1e-12) for j in range(2)])
            assert np.array_equal(expected_alpha,rc["alpha"])
            for rec in data.ledger:
                # A cached entry may belong to another outer fold; inspect its own sources.
                sources=set(rec["sources"])
                for cf in rec.get("crossfits",[]):
                    assert set(cf["baseline_sources"])==sources-{cf["residual_group"]}
            nested.append({"H":H,"held":held,"alpha":rc["alpha"],"gating_selected":gc["selected"]})
            if H==0 and held==data.groups[0]: baselines={"rp":rp,"rb":rb,"rc":rc,"gp":gp,"gb":gb,"gc":gc}
        save(OUT/f"fit_ledger_H{H}.json",data.ledger)
    save(OUT/"nested_choices.json",nested)
    checks["nested_real_outer_evaluations"]={"four_heats":list(data.groups),"H_s":[0,20,60],"outer_cases":len(nested),"ledger_exact_complement":True}

    held=str(np.unique(d["g"])[0])
    original=q3.Data(d,0,True,config)
    S=tuple(h for h in original.groups if h!=held)
    # Outer-held labels and future inputs cannot affect train selection or earlier predictions.
    changed={k:v.copy() for k,v in d.items()}
    changed["y"][changed["g"]==held]=-1e6
    future=(changed["g"]==held)&(changed["t"]>100)
    changed["x93"][future]+=500
    changed["proc16"][future]+=500
    changed["C"][future]+=100000
    altered=q3.Data(changed,0,True,config)
    rp,rb,rc=q3.residual_outer(altered,held,"optical93")
    gp,gb,gc=q3.gating_outer(altered,held)
    early=original.raw["t"][original.target][original.g==held]<=100
    assert np.array_equal(rp[early],baselines["rp"][early])
    assert np.array_equal(gp[early],baselines["gp"][early])
    assert jsonable(rc)==jsonable(baselines["rc"])
    assert jsonable(gc["trials"])==jsonable(baselines["gc"]["trials"])
    for c1,c2 in zip(gc["selected"],baselines["gc"]["selected"]):
        for key in ["gas","beta","bandwidth","scale","source_heats"]:
            assert jsonable(c1[key])==jsonable(c2[key])
    # Separately mutate an inner validation heat: its predictions must not enter fitting.
    j=S[0];A=tuple(h for h in S if h!=j)
    changed={k:v.copy() for k,v in d.items()}
    changed["y"][changed["g"]==j]=1e6
    altered_inner=q3.Data(changed,0,True,config)
    ix=original.g==j
    assert np.array_equal(original.pool(A)[ix],altered_inner.pool(A)[ix])
    assert np.array_equal(original.residual(A,"optical93")[ix],altered_inner.residual(A,"optical93")[ix])
    for bw in q3.BANDWIDTHS:
        ep,w,s,scale=original.experts(A,bw)
        ep2,w2,s2,scale2=altered_inner.experts(A,bw)
        assert np.array_equal(ep[ix],ep2[ix]) and np.array_equal(w[ix],w2[ix]) and np.array_equal(scale,scale2)
        assert np.all(w>=0) and np.allclose(w.sum(axis=1)[s],1,atol=1e-12,rtol=0)
        # Independent median/support/IQR reconstruction at a validation row.
        row=int(np.flatnonzero(ix)[30])
        z_train=original.z[original.mask(A)].astype(np.float64)
        scale_ref=np.maximum(np.percentile(z_train,75,axis=0)-np.percentile(z_train,25,axis=0),.05)
        assert np.array_equal(scale,scale_ref)
        logs=[]
        for source in sorted(A):
            source_ix=(original.g==source)&(abs(original.C-original.C[row])<=100)
            logs.append((-np.mean(((original.z[row]-np.median(original.z[source_ix],axis=0))/scale_ref)**2)/(2*bw*bw) if bw!='uniform' else 0.) if source_ix.sum()>=10 else -np.inf)
        finite=np.isfinite(logs)
        wr=np.zeros(len(logs))
        if finite.any():
            a=np.exp(np.array(logs)[finite]-np.max(np.array(logs)[finite]));wr[finite]=a/a.sum()
        assert np.allclose(w[row],wr,rtol=0,atol=1e-14)
    for source in S: original.profiles[source]=(np.zeros_like(original.z),np.zeros(len(original.y),bool))
    ep,w,s,_=original.experts(S,.5)
    assert not s.any() and np.array_equal(w,np.zeros_like(w))
    assert np.array_equal(ep,original.pool(S,"fusion95"))
    checks["held_mutation_checks"]={"outer_labels_and_future_features":True,"prediction_prefix_until_s":100,"selection_details_exact":True,"inner_validation_label_fit_invariance":True,"expert_weights_recomputed_independently":True,"all_unsupported_exact_fallback":True}

    # Equal-loss selection follows the smaller coefficient / larger bandwidth rule.
    vals=[{"alpha":a,"loss":[1.,1.]} for a in q3.ALPHAS]
    assert all(r["alpha"]==0 for r in q3.select_minimum(vals,lambda r:r["alpha"]))
    vals=[{"beta":b,"bandwidth":bw,"loss":[1.,1.]} for b in q3.BETAS for bw in q3.BANDWIDTHS]
    picked=q3.select_minimum(vals,lambda r:(r["beta"],-float('inf') if r["bandwidth"]=='uniform' else -r["bandwidth"]))
    assert all(r["beta"]==0 and r["bandwidth"]=='uniform' for r in picked)
    checks["tie_rules"]=True

    # Newly added orchestration on the same small real slice and 20-iteration budget.
    class SmallData(q3.Data):
        def __init__(self,dd,H=0,common=True): super().__init__(dd,H,common,config)
    def small_fit(x,y,xt,**kwargs): return common.fit_hgb(x,y,xt,config=config)
    ab.cache_data=lambda:d
    ab.Data=SmallData
    ab.fit_hgb=small_fit
    for mode in ['fixed','nested','domains']:
        target=OUT/('ablation_'+mode)
        target.mkdir()
        if mode=='fixed': ab.fixed(target)
        elif mode=='nested': ab.nested(target,[0])
        else: ab.cross_domain(target)
        pred=pd.read_csv(target/'predictions.csv')
        ids=[c for c in ['study','protocol','model','horizon_s','heat','gas','target_time_s'] if c in pred]
        assert not pred.duplicated(ids).any()
        assert np.isfinite(pred[['truth','prediction_raw','prediction']].to_numpy()).all()
        assert (pred.prediction>=0).all()
        if mode=='nested':
            choices=json.loads((target/'choices.json').read_text(encoding='utf8'))
            for ch in choices:
                S=set(ch['sources']);held=ch['held'];valid_seen=[]
                assert held not in S
                for fold in ch['inner_folds']:
                    A,V=set(fold['training_heats']),set(fold['validation_heats'])
                    assert not A&V and A|V==S and held not in A|V
                    valid_seen+=list(V)
                assert sorted(valid_seen)==sorted(S)
        else:
            ledger=json.loads((target/'fit_ledger.json').read_text(encoding='utf8'))
            for fit in ledger:
                S=set(fit['source_heats'])
                if mode=='fixed': assert fit['outer_held'] not in S and len(S)==3
                else:
                    V=set(fit['target_heats'])
                    assert not S&V and S|V==set(np.unique(d['g']))
                    assert all(h.startswith(fit['source_domain']) for h in S)
                    assert all(h.startswith(fit['target_domain']) for h in V)
        # Independent RMSE/MAE/macro reaggregation from exported rows.
        per=pd.read_csv(target/'per_heat_metrics.csv')
        groupkeys=[c for c in ['study','protocol','model','horizon_s','heat','gas'] if c in pred]
        for key,rows in pred.groupby(groupkeys):
            mask=np.ones(len(per),bool)
            for col,val in zip(groupkeys,key): mask &= per[col].to_numpy()==val
            for evaluation in ['full','quality_masked']:
                ss=rows if evaluation=='full' else rows.loc[rows.quality_keep]
                r=per.loc[mask&(per.evaluation==evaluation)].iloc[0]
                e=ss.prediction.to_numpy()-ss.truth.to_numpy()
                assert int(r['n'])==len(ss)
                assert np.isclose(r.rmse,np.sqrt(np.mean(e*e)),rtol=1e-12,atol=1e-10)
                assert np.isclose(r.mae,np.mean(abs(e)),rtol=1e-12,atol=1e-10)
        macro=pd.read_csv(target/'macro_metrics.csv')
        mkeys=[c for c in groupkeys if c not in ['heat']]+['evaluation']
        for key,rows in per.groupby(mkeys):
            mask=np.ones(len(macro),bool)
            for col,val in zip(mkeys,key): mask &= macro[col].to_numpy()==val
            r=macro.loc[mask].iloc[0]
            assert np.isclose(r.rmse,rows.rmse.mean(),rtol=1e-12,atol=1e-10)
        checks['ablation_'+mode]={'prediction_rows':len(pred),'per_heat_metric_rows':len(per),'macro_rows':len(macro),'independent_reaggregation':True,'model_budget':config}

    # Fault injection of only the solver return, to exercise both alternative guards.
    original_loader,original_solver=q2.load_heats,q2.oxygen_spline
    q2.load_heats=lambda:[heats[4]]
    for fault in ['iterations','negative_flow']:
        calls=[0]
        def fake_solver(t,c,spacing,penalty):
            calls[0]+=1
            q=np.zeros_like(t)
            if calls[0]==10 and fault=='negative_flow': q[0]=-1e-3
            return {'iterations':30 if calls[0]==10 and fault=='iterations' else 1,'q':q,'c':c.copy(),'spacing_s':spacing,'penalty':penalty,'status':2,'objective_history':[0.]}
        q2.oxygen_spline=fake_solver
        target=OUT/('alternative_guard_'+fault);target.mkdir()
        try: q2.oxygen_sensitivity(target)
        except (RuntimeError,AssertionError) as error:
            assert calls[0]==10 and 'Alternative-level' in str(error)
        else: raise AssertionError('Alternative guard failed '+fault)
    q2.load_heats,q2.oxygen_spline=original_loader,original_solver
    checks['alternative_solver_guards']={'max_iteration_rejected':True,'negative_flow_rejected':True,'scope':'synthetic solver-return fault injection on real heat axes; not a scientific fit'}

assert BEFORE=={p.name:sha(p) for p in SOURCES}, "Author sources changed during independent run"
checks["status"]="PASS"
checks["source_hashes"]=BEFORE
checks["seconds"]=time.perf_counter()-START
checks["timestamp_utc"]=datetime.now(timezone.utc).isoformat()
checks["not_claimed"]="No full-budget replay, scientific figure, physical identification, empirical improvement, or untouched-test result."
checks["qa_revision_note"]="The v1 QA run stopped on an overly strict oracle using scalar float32 percentile arithmetic versus vector float64 percentiles. V2 makes the independently recomputed percentile input explicitly float64; author code was not changed for this oracle correction. Failed v1 files are preserved."
save(OUT/"independent_checks.json",checks)
print(json.dumps(jsonable(checks),indent=2,ensure_ascii=False))
