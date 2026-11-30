"""Independent minimal recorded-domain low-rank implementation QA."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,subprocess,sys,time
import numpy as np
import pandas as pd
from scipy.linalg import svd
from scipy.interpolate import PchipInterpolator
from threadpoolctl import threadpool_limits

QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2];SRC=STAGE/'src'
OUT=QA/'independent_lowrank_p1_v1';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(SRC))
import common
import q1_lowrank as model
SOURCE=SRC/'q1_lowrank.py'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name,value):common.save(OUT/name,value)
before=sha(SOURCE);assert before=='0e006a7fe5cc0bc64af37e23bd6649431c5796993b1c7a9094d66e4e99150bfa'
start=time.perf_counter();checks={}

def oracle(coord,z,hidden,ranks=model.RANKS):
    obs=np.flatnonzero(~hidden);miss=np.flatnonzero(hidden)
    # Different LAPACK driver and raw-linear-then-project algebra from author factor interpolation.
    _,_,vt=svd(z[obs],full_matrices=False,check_finite=True,lapack_driver='gesvd')
    linear=np.column_stack([np.interp(coord[miss],coord[obs],z[obs,j]) for j in range(z.shape[1])])
    return {r:np.clip((linear@vt[:r].T)@vt[:r],0,65535) for r in ranks}

def inner_oracle(outer,size):
    n=len(outer);half=size//2;excluded=outer.copy();out=[]
    for target in [.25*(n-1),.75*(n-1)]:
        options=[]
        for center in range(half+1,n-half-1):
            block=np.arange(center-half,center+half+1)
            if not excluded[np.r_[block[0]-1,block,block[-1]+1]].any():options.append(center)
        if not options:raise ValueError('No legal inner blocks')
        chosen=sorted(options,key=lambda v:(abs(v-target),v))[0]
        mask=np.zeros(n,bool);mask[chosen-half:chosen+half+1]=True
        excluded|=mask;out.append(mask)
    return out

with threadpool_limits(limits=2):
    cmd=[sys.executable,'-B','-X','utf8',str(SOURCE),'minimal','--output',str(OUT/'author_entry_replay')]
    run=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf8',timeout=90)
    (OUT/'author_entry_replay.log').write_text(run.stdout+run.stderr,encoding='utf8')
    assert run.returncode==0,run.stdout+run.stderr
    checks['actual_entry_exit_code']=run.returncode

    old=pd.read_csv(STAGE/'results/spectral_blocks_v1/block_metrics.csv',float_precision='round_trip')
    records=[];maxerror=0.
    for heat,indices in [('6B03205',[0,10,17]),('6C02057',[2,3,14])]:
        path=sorted((STAGE/'results/injection_v1').glob(f'cases_{heat}_*.npz'))[0]
        window=int(path.stem.rsplit('w',1)[1])
        with np.load(path) as data:raw=data['reference'];t=data['time_s'];w=data['wavelength_nm']
        cases=list(model.cases(raw,t,w));assert len(cases)==18
        for number in indices:
            axis,size,location,coord,outer,z,dim=cases[number];untouched=z.copy()
            pred,identity=model.svd_predictions(coord,z,outer)
            expected=oracle(coord,z,outer)
            for r in model.RANKS:
                error=float(np.max(abs(pred[r]-expected[r])));maxerror=max(maxerror,error)
                assert np.allclose(pred[r],expected[r],rtol=1e-10,atol=1e-6)
                assert np.isfinite(pred[r]).all() and pred[r].min()>=0 and pred[r].max()<=65535
            assert np.array_equal(z,untouched)
            selected,ledger=model.choose_rank(coord,z,outer,size)
            blocks=inner_oracle(outer,size)
            for one,two in zip(blocks,ledger['inner_indices']):assert np.array_equal(np.flatnonzero(one),two)
            loss={r:[] for r in model.RANKS}
            for block in blocks:
                combined=outer|block
                pr=oracle(coord,z,combined)
                pos=np.searchsorted(np.flatnonzero(combined),np.flatnonzero(block));target=z[block]
                for r in model.RANKS:loss[r].append(float(np.linalg.norm(pr[r][pos]-target)/np.linalg.norm(target)))
                # Mutation of current held values cannot alter its fit's prediction.
                bad=z.copy();bad[combined]=np.nan
                p2,_=model.svd_predictions(coord,bad,combined)
                p1,_=model.svd_predictions(coord,z,combined)
                assert all(np.array_equal(p1[r],p2[r]) for r in model.RANKS)
            means={r:float(np.mean(v)) for r,v in loss.items()}
            for r in model.RANKS:
                assert np.isclose(means[r],ledger['loss_by_rank'][r],rtol=1e-9,atol=1e-10)
            minimum=min(means.values());rank=min(r for r in model.RANKS if means[r]<=minimum+1e-12)
            assert selected==rank
            for value in [np.nan,-1e12,1e12]:
                changed=z.copy();changed[outer]=value
                rr,ll=model.choose_rank(coord,changed,outer,size)
                pp,_=model.svd_predictions(coord,changed,outer)
                assert rr==selected and ll['loss_by_rank']==ledger['loss_by_rank']
                assert all(np.array_equal(pp[r],pred[r]) for r in model.RANKS)
            filled=z.copy();filled[outer]=pred[selected]
            assert np.array_equal(filled[~outer],z[~outer])
            # Reconstruct baselines independently from retained original values.
            known=~outer
            for name in ['linear','PCHIP']:
                if name=='linear':baseline=np.column_stack([np.interp(coord[outer],coord[known],z[known,j]) for j in range(z.shape[1])])
                else:baseline=PchipInterpolator(coord[known],z[known],axis=0,extrapolate=False)(coord[outer])
                for scoring,keep in [('all',np.ones(z[outer].shape,bool)),('uncapped',z[outer]!=65535)]:
                    p,y=baseline[keep],z[outer][keep]
                    target=old.loc[(old.heat==heat)&(old.window==window)&(old.axis==axis)&(old['size']==size)&(old.location==location)&(old.method==name)&(old.scoring==scoring)]
                    assert len(target)==1 and int(target.iloc[0].n)==len(y)
                    assert np.isclose(np.sqrt(np.mean((p-y)**2)),target.iloc[0].rmse,rtol=1e-11,atol=1e-9)
                    assert np.isclose(np.linalg.norm(p-y)/np.linalg.norm(y),target.iloc[0].relative_l2,rtol=1e-11,atol=1e-11)
            records.append({'heat':heat,'window':window,'axis':axis,'size':size,'location':location,'selected':selected,'independent_losses':means,'indices':ledger['inner_indices'],'identity':identity})
    checks['real_case_checks']=records
    checks['independent_gesvd_projector_max_abs_difference']=maxerror

    # Compatible rank2 matrix with factors linear in each actual coordinate.
    t=np.linspace(0,10,81);w=np.linspace(0,3,41)**1.2
    z=10+.4*t[:,None]+.6*w[None,:]+.03*t[:,None]*w[None,:]
    synthetic=[]
    for coord,values,size in [(t,z,5),(w,z.T,3)]:
        hidden=np.zeros(len(coord),bool);center=len(coord)//2;hidden[center-size//2:center+size//2+1]=True
        pred,_=model.svd_predictions(coord,values,hidden,[2])
        err=float(np.max(abs(pred[2]-values[hidden])));assert err<1e-10
        synthetic.append(err)
    checks['synthetic_linear_rank2_errors']=synthetic
    zeros=np.zeros((81,24));hidden=np.zeros(81,bool);hidden[38:43]=True
    try:model.choose_rank(np.arange(81),zeros,hidden,5)
    except ValueError as error:assert 'denominator' in str(error)
    else:raise AssertionError('Zero inner denominator accepted')
    zero_score=model.score(np.zeros((2,3)),np.zeros((2,3)))
    assert all(np.isnan(row['relative_l2']) for row in zero_score)
    capscore=model.score(np.full((2,3),65535.),np.full((2,3),65535.))
    assert capscore[1]['n']==0 and np.isnan(capscore[1]['rmse']) and np.isnan(capscore[1]['relative_l2'])
    try:model.inner_blocks(np.zeros(12,bool),11)
    except ValueError:pass
    else:raise AssertionError('Invalid inner support silently clamped')
    boundary=np.zeros(81,bool);boundary[:2]=True
    try:model.svd_predictions(np.arange(81),np.ones((81,24)),boundary)
    except ValueError:pass
    else:raise AssertionError('Extrapolation accepted')
    positive=np.full((81,24),100.)
    rank,_=model.choose_rank(np.arange(81),positive,hidden,5);assert rank==2
    checks['zero_empty_support_and_tie_controls']=True

assert sha(SOURCE)==before,'Frozen author source changed'
checks.update(status='PASS',source_sha256=before,seconds=time.perf_counter()-start,timestamp_utc=datetime.now(timezone.utc).isoformat(),
    scope='Independent minimal E implementation checks only; no full40window run or empirical lowrank superiority claimed.')
save('independent_checks.json',checks)
print(json.dumps({'status':checks['status'],'seconds':checks['seconds'],'real_cases':len(records),'max_projector_difference':maxerror,'source_sha256':before},indent=2))
