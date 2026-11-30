"""Independent QR/SVD least-squares replay of the fixed Q1 ridge test.

Source uses normal equations; this checker solves an augmented ridge system.
No penalty, band, window or method is selected and no published file changes.
"""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2];OUT=HERE/'checks'
PAPER=ROOT/'competition/paper/full10_third_draft_20261128'


def features(intensity,wave,center,width):
    j=int(np.argmin(abs(wave-center)));left=j-width//2;right=j+width//2
    intervals=[(left-6,left-1),(right+2,right+7),(left-16,left-6),
               (right+7,right+17),(left-31,left-16),(right+17,right+32)]
    assert all(a>=0 and b<=len(wave) and (b<=left or a>right) for a,b in intervals)
    endpoints=intensity[:,[left-1,right+1]]
    x=np.column_stack([endpoints,*[intensity[:,a:b].mean(axis=1) for a,b in intervals]])
    f=(wave[left:right+1]-wave[left-1])/(wave[right+1]-wave[left-1])
    bridge=endpoints[:,0,None]*(1-f)+endpoints[:,1,None]*f
    y=intensity[:,left:right+1]
    q=[left-2,left-1,right+1,right+2]
    cubic=PchipInterpolator(wave[q],intensity[:,q],axis=1)(wave[left:right+1])
    return np.log1p(x),bridge,y,cubic


def main():
    index=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    data={}
    for item in index:
        with np.load(ROOT/item['path']) as z:data[item['heat']]=(z['wavelength_nm'],z['intensity'])
    rows=[];conditions=[]
    for wavelength in [450,589,767,770,900]:
        for width in [3,9,25]:
            prepared={h:features(a,w,wavelength,width) for h,(w,a) in data.items()}
            for heat,(wave,_) in data.items():
                sources=[s for s,(w,_) in data.items() if s!=heat and np.array_equal(w,wave)]
                assert len(sources) in [3,5]
                x=np.concatenate([prepared[s][0] for s in sources])
                y=np.concatenate([np.log1p(prepared[s][2])-np.log1p(prepared[s][1]) for s in sources])
                weight=np.concatenate([np.full(len(prepared[s][0]),1/(len(sources)*len(prepared[s][0]))) for s in sources])
                mean=weight@x;scale=np.maximum(np.sqrt(weight@((x-mean)**2)),1e-6)
                design=(x-mean)/scale;intercept=weight@y
                augmented=np.vstack([np.sqrt(weight[:,None])*design,np.sqrt(.01)*np.eye(8)])
                response=np.vstack([np.sqrt(weight[:,None])*(y-intercept),np.zeros((8,width))])
                coefficient,_,rank,singular=np.linalg.lstsq(augmented,response,rcond=None)
                assert rank==8
                condition=float((singular[0]/singular[-1])**2)
                assert condition<=801.+1e-7
                conditions.append(dict(heat=heat,center=wavelength,width=width,
                    source_heats=sources,normal_matrix_condition_number=condition))
                xt,linear,truth,cubic=prepared[heat]
                predictions=dict(linear=linear,PCHIP=cubic,
                    template=np.clip(np.expm1(np.log1p(linear)+intercept),0,65535),
                    ridge=np.clip(np.expm1(np.log1p(linear)+intercept+(xt-mean)/scale@coefficient),0,65535))
                for window,fraction in enumerate([.1,.35,.6,.85]):
                    middle=round((len(xt)-1)*fraction);start=max(0,min(middle-68,len(xt)-137))
                    target=truth[start:start+137]
                    for method,pred in predictions.items():
                        e=pred[start:start+137]-target
                        rows.append(dict(heat=heat,center=wavelength,width=width,window=window,method=method,
                            loss=float(np.linalg.norm(e)/np.linalg.norm(target)),rmse=float(np.sqrt(np.mean(e*e)))))
    f=pd.DataFrame(rows)
    saved=pd.read_csv(PAPER/'results/q1_ridge.csv')
    key=['heat','center','width','window','method']
    assert not f.duplicated(key).any() and not saved.duplicated(key).any()
    joined=f.merge(saved,on=key,suffixes=('_independent','_saved'),validate='one_to_one')
    assert len(joined)==len(f)==len(saved)==2400
    dl=float(abs(joined.loss_independent-joined.loss_saved).max())
    dr=float(abs(joined.rmse_independent-joined.rmse_saved).max())
    assert dl<1e-9 and dr<1e-5,(dl,dr)
    perheat=f.groupby(['heat','width','method'])[['loss','rmse']].mean().reset_index()
    macro=perheat.groupby(['width','method'])[['loss','rmse']].mean().reset_index()
    paired=perheat.pivot(index=['heat','width'],columns='method',values='loss')
    counts=(paired.ridge<paired.linear).groupby('width').sum().to_dict()
    assert counts=={3:10,9:10,25:10}
    f.to_csv(OUT/'q1_ridge_independent_cases.csv',index=False)
    macro.to_csv(OUT/'q1_ridge_independent_macro.csv',index=False)
    pd.DataFrame(conditions).to_csv(OUT/'q1_ridge_conditioning.csv',index=False)
    report=dict(status='PASS_AUGMENTED_LS_REPLAY',created_utc=datetime.now(timezone.utc).isoformat(),
        compared_case_method_rows=len(joined),fixed_ridge_fits=len(conditions),
        maximum_relative_l2_score_difference=dl,maximum_RMSE_score_difference=dr,
        maximum_normal_matrix_condition_number=max(r['normal_matrix_condition_number'] for r in conditions),
        improving_heats_by_width={str(k):int(v) for k,v in counts.items()},
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_method='Augmented weighted ridge solved by np.linalg.lstsq, not the source normal-equation solve.',
        scope='Independent numerical replay of the already fixed recorded-domain Q1 comparison on the same data. No new method selection, independent heat, natural clean truth or uncapped peak information is added; Q3 predictors are unchanged.')
    (OUT/'q1_ridge_independent_receipt.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(macro.round(7).to_string(index=False));print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    with threadpool_limits(limits=2):main()
