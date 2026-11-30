"""Independent synthetic checks inspired by read paper fragments; not paper reproduction."""
from __future__ import annotations
import argparse
import datetime as dt
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import numpy as np
import pandas as pd


def serial(series):return [None if pd.isna(x) else float(x) for x in series]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args();args.output_dir.mkdir(parents=True,exist_ok=False)
    checks=[]

    a=np.array([0],dtype=np.uint8);b=np.array([255],dtype=np.uint8)
    wrapped=float(np.mean((a-b)**2))
    reference_mse=F((0-255)**2)
    safe=float(np.mean((a.astype(np.float64)-b.astype(np.float64))**2))
    assert wrapped==1 and safe==reference_mse==65025
    checks.append({'id':'image_dtype','source':'2024_A physical29–30','wrapped_mse':wrapped,
                   'float_mse':safe,'wrapped_psnr_dB':float(10*np.log10(255**2/wrapped)),
                   'correct_psnr_dB':0,'lesson':'Cast before subtraction and squaring; cast afterwards is too late.'})

    s=pd.Series([100.,110.,121.],index=[2019,2020,2021])
    flawed=(s.iloc[1:]-s.iloc[:-1])/s.iloc[:-1]*100
    corrected=s.pct_change(fill_method=None).iloc[1:]*100
    positional=(s.to_numpy()[1:]/s.to_numpy()[:-1]-1)*100
    assert serial(flawed)==[None,0.,None]
    assert np.allclose(corrected,[10.,10.]) and np.allclose(corrected,positional)
    checks.append({'id':'pandas_alignment','source':'2024_C physical34','input':s.to_dict(),
                   'flawed_index':list(flawed.index),'flawed_percent':serial(flawed),
                   'correct_index':list(corrected.index),'correct_percent':serial(corrected),
                   'lesson':'iloc slices preserve labels; use explicit year/lag alignment.'})

    truth=[]
    for previous,current in product((0,1),repeat=2):
        startup=int(previous==0 and current==1);shutdown=int(previous==1 and current==0)
        proposed=current-previous
        assert proposed==startup-shutdown
        truth.append({'previous':previous,'current':current,'difference':proposed,
                      'startup':startup,'shutdown':shutdown,'start_equals_difference_valid':proposed==startup})
    assert truth[2]['difference']==-1 and truth[2]['startup']==0
    checks.append({'id':'startup_truth_table','source':'2025_D physical17 Eq27','truth_table':truth,
                   'lesson':'Separate startup and shutdown indicators; check all four transitions.'})

    # Exact third mixed finite difference: any degree<=2 binary polynomial has zero.
    vals={bits:max(0,sum(bits)-1)**2 for bits in product((0,1),repeat=3)}
    cubic=sum((-1)**(3-sum(bits))*value for bits,value in vals.items())
    assert cubic==1
    checks.append({'id':'squared_hinge_not_automatically_quadratic','source':'2025_D physical18–20',
                   'function':'max(0,x1+x2+x3-1)^2 on binary inputs',
                   'values':[{'bits':list(b),'value':v} for b,v in vals.items()],
                   'third_mixed_difference':cubic,
                   'lesson':'A squared hinge is not generally QUBO on the same bits; require an explicit auxiliary-variable reformulation and verify equivalence.'})

    a=np.array([0.,1.]);b=a[::-1]
    overlap=F(1);rmse=float(np.sqrt(np.mean((a-b)**2)))
    assert rmse==1
    checks.append({'id':'range_does_not_verify_field','source':'2023_B physical7,9',
                   'field_A':a.tolist(),'field_B':b.tolist(),'range_overlap':float(overlap),
                   'pointwise_RMSE':rmse,'lesson':'Identical ranges can coexist with reversed spatial values; align coordinates and compare the field.'})

    lhs=(F('37.6')-F('31.2'))/(F('37.85')-F('31.85'))
    assert lhs==F(16,15)
    checks.append({'id':'printed_arithmetic','source':'2023_B physical9 Eq6; source render checked',
                   'printed_LHS_exact':str(lhs),'printed_RHS_percent':'89.84%',
                   'LHS_percent':float(lhs*100),'scope':'Checks displayed arithmetic only; intended interval endpoints and underlying data are unknown.'})

    mean=F('10598.776');sd=F('594.32');lo=F('10004.46');hi=F('11193.10')
    assert abs((mean-lo)-sd)<F('0.01') and abs((hi-mean)-sd)<F('0.01')
    checks.append({'id':'algorithm_dispersion_not_prediction_interval','source':'2024_D physical27,30',
                   'listed_mean':str(mean),'listed_SD':str(sd),'lower_half_width':str(mean-lo),
                   'upper_half_width':str(hi-mean),
                   'scope':'Arithmetic of supplied table only; does not derive or endorse a replacement95% interval from ten algorithm runs.'})

    # Analytic counterexample, independent of the original robot implementation.
    # q(t)=3(t/T)^2-2(t/T)^3, omega(0)=omega(T)=0. Thus
    # integral(J*alpha*omega) = J/2 * [omega(T)^2-omega(0)^2] = 0.
    # For this explicit signed-inertial-plus-idle power model, E=P_idle*T.
    original_energy=F(1)*F(2);stretched_energy=F(1)*F(3)
    assert stretched_energy/original_energy==F(3,2)
    checks.append({'id':'time_stretch_energy_condition','source':'2025_A physical19–23',
                   'synthetic_model':'One rest-to-rest joint; P=J*alpha*omega+P_idle, J=.05kg m2, P_idle=1W; signed inertial power',
                   'original_duration_s':2,'stretched_duration_s':3,
                   'original_energy_J':str(original_energy),'stretched_energy_J':str(stretched_energy),
                   'lesson':'Time scaling changes duration and idle cost; slower motion is not a universal energy-saving theorem.',
                   'scope':'Analytic counterexample to a universal slogan; not a reproduction or numeric rejection of the paper trajectory.'})

    result={'status':'PASS','not_competition_evidence':True,'not_original_paper_reproduction':True,
            'executed_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'versions':{'numpy':np.__version__,'pandas':pd.__version__},'checks':checks,
            'limits':['Only self-authored synthetic arrays, truth tables and exact arithmetic executed.',
                      'No downloaded/appendix code, original datasets, simulators or quantum services were run.',
                      'A demonstrated fragment risk does not establish that all published results used that fragment unchanged.']}
    (args.output_dir/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({'status':'PASS','check_groups':len(checks),'output':str(args.output_dir/'results.json')},ensure_ascii=False))


if __name__=='__main__':main()
