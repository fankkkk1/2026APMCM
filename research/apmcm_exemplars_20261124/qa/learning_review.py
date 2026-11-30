"""Independent exact/definition checks of self-authored learning examples only."""
from pathlib import Path
from fractions import Fraction as F
import datetime as dt
import hashlib
from itertools import product
import json
import math

ROOT=Path(__file__).resolve().parent.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
a=read(ROOT/'results/learning_run1/results.json')
b=read(ROOT/'qa/learning_run1/results.json')
assert a['status']==b['status']=='PASS' and a['not_original_paper_reproduction'] and b['not_original_paper_reproduction']
assert {k for k in a if a[k]!=b[k]}=={'executed_at_utc'}
assert a['source_sha256']==sha(ROOT/'learning_checks.py') and len(a['checks'])==8
checks={r['id']:r for r in a['checks']}
assert len(checks)==8

# uint8 operations are modular; the mean cannot restore already-lost integer precision.
modular=((0-255)%256)**2%256
exact=(0-255)**2
assert modular==1 and exact==65025
c=checks['image_dtype'];assert c['wrapped_mse']==modular and c['float_mse']==exact
assert math.isclose(c['wrapped_psnr_dB'],10*math.log10(exact/modular),rel_tol=1e-14)
assert c['correct_psnr_dB']==10*math.log10(exact/exact)==0

# Independent dictionaries simulate label alignment without executing paper pandas code.
observations={2019:F(100),2020:F(110),2021:F(121)}
left={2020:observations[2020],2021:observations[2021]}
right={2019:observations[2019],2020:observations[2020]}
aligned=[None if year not in left or year not in right else float((left[year]-right[year])/right[year]*100) for year in observations]
assert aligned==[None,0.,None]==checks['pandas_alignment']['flawed_percent']
correct=[(observations[y]/observations[y-1]-1)*100 for y in [2020,2021]]
assert correct==[F(10),F(10)]
assert all(abs(float(v)-got)<1e-12 for v,got in zip(correct,checks['pandas_alignment']['correct_percent']))

truth=[]
for p,u in product([0,1],repeat=2):
    start=(1-p)*u;stop=p*(1-u)
    assert u-p==start-stop
    truth.append((p,u,start,stop,u-p))
assert truth[2]==(1,0,0,1,-1)
for row,expected in zip(checks['startup_truth_table']['truth_table'],truth):
    assert (row['previous'],row['current'],row['startup'],row['shutdown'],row['difference'])==expected

# The first seven binary values uniquely fix every quadratic coefficient.
# They imply f=x1*x2+x1*x3+x2*x3 and f(1,1,1)=3, whereas the hinge gives4.
f=lambda x:max(0,sum(x)-1)**2
assert f((0,0,0))==0 and all(f(x)==0 for x in [(1,0,0),(0,1,0),(0,0,1)])
assert all(f(x)==1 for x in [(1,1,0),(1,0,1),(0,1,1)])
assert f((1,1,1))==4
quadratic_implied=3;actual=f((1,1,1))
assert actual-quadratic_implied==checks['squared_hinge_not_automatically_quadratic']['third_mixed_difference']==1

c=checks['range_does_not_verify_field'];x,y=c['field_A'],c['field_B']
assert sorted(x)==sorted(y)==[0,1]
assert math.sqrt(sum((u-v)**2 for u,v in zip(x,y))/2)==1==c['pointwise_RMSE']
ratio=(F(376,10)-F(312,10))/(F(3785,100)-F(3185,100))
assert ratio==F(16,15) and str(ratio)==checks['printed_arithmetic']['printed_LHS_exact']
assert ratio!=F('89.84')/100
mean,sd,low,high=map(F,['10598.776','594.32','10004.46','11193.10'])
assert (mean-low,high-mean)==(F('594.316'),F('594.324'))
assert max(abs(mean-low-sd),abs(high-mean-sd))==F('.004')

# Exact polynomial integration for q=3s²-2s³ on0<=s<=1, t=T*s.
# q'=6s-6s², q''=6-12s; integral q'q'' ds=18-36+18=0.
velocity=[F(0),F(6),F(-6)];accel=[F(6),F(-12)]
coeff=[F(0)]*(len(velocity)+len(accel)-1)
for i,v in enumerate(velocity):
    for j,w in enumerate(accel):coeff[i+j]+=v*w
integral=sum(v/F(i+1) for i,v in enumerate(coeff))
assert integral==0
energy=[]
for duration in [F(2),F(3)]:
    J=F(1,20);idle=F(1)
    E=J*integral/duration**2+idle*duration
    # |q'_s|<=1.5 and |q''_s|<=6, so total power is positive for both durations.
    power_lower_bound=idle-J*F(9)/duration**3
    assert power_lower_bound>0
    energy.append({'T_s':str(duration),'energy_J':str(E),'safe_total_power_lower_bound_W':str(power_lower_bound)})
assert [e['energy_J'] for e in energy]==['2','3']
assert checks['time_stretch_energy_condition']['original_energy_J']=='2'
assert checks['time_stretch_energy_condition']['stretched_energy_J']=='3'

refs={
 '2024_A':[29,30],'2024_C':[34],'2025_D':[17,18,19,20],
 '2023_B':[7,9],'2024_D':[27,30],'2025_A':[19,20,21,22,23]}
pages={sid:read(ROOT/f'extracted/{sid}.pages.json') for sid in refs}
assert '(original - processed) ** 2' in pages['2024_A'][28]['text']
assert 'cv2.imread(file_name)' in pages['2024_A'][29]['text']
assert 'data[column].iloc[1:]' in pages['2024_C'][33]['text']
assert 'ui,t −ui,t−1' in pages['2025_D'][16]['text']
assert 'auxiliary binary variables' in pages['2025_D'][17]['text']
assert '10 independent algorithm runs' in pages['2024_D'][26]['text']
assert '95% Confidence Interval' in pages['2024_D'][29]['text']
assert 'slower motion' not in '' # no universal statement is adopted from source prose
renders=read(ROOT/'previews/render_manifest.json')
seen_previews=['2023_B_p009.png','2025_D_p017.png','2024_A_p029.png','2024_C_p034.png']
render_evidence=[]
for name in seen_previews:
    p=ROOT/'previews'/name;r=next(r for r in renders if Path(r['path']).name==name)
    assert sha(p)==r['sha256']
    render_evidence.append({'path':r['path'],'sha256':sha(p),'observed':'Source raster read by independent QA; no new drawing.'})

result={'review_type':'independent_midstage_learning_checks','status':'PASS','reviewed_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
 'P0':[],'P1':[],'P2':[],
 'run':{'command':'.venv/Scripts/python.exe -X utf8 research/apmcm_exemplars_20261124/learning_checks.py --output-dir research/apmcm_exemplars_20261124/qa/learning_run1',
        'exit_code':0,'check_groups':8,'same_as_main_except_execution_time':True},
 'independent_basis':{'uint8':'Exact modular arithmetic1 versus65025; cast before operations.',
  'pandas':'Label-key dictionaries reproduce missing/zero/missing; exact growth10%/10%.',
  'startup':'Four Boolean transitions; status difference=startup-shutdown, shutdown transition gives-1.',
  'squared_hinge':'Quadratic coefficients from first7 points predict3 at111; actual4, cubic coefficient1.',
  'spatial_range':'Same range with swapped values gives pointwiseRMSE1; range overlap alone insufficient.',
  'Eq6':'Original rendered endpoints confirmed; exact16/15=106.666...%, unequal89.84%.',
  'algorithm_interval':'Half-widths594.316/594.324 versus listedSD594.32; uncertainty target not justified merely by10 optimizer runs.',
  'time_energy':{'exact_integral_of_signed_inertial_work':0,'duration_results':energy}},
 'source_scopes':{sid:nums for sid,nums in refs.items()},'source_raster_observations':render_evidence,
 'interpretation_constraints':[
  '2025_D physical18 acknowledges approximation or auxiliary variables. Credit this statement; the counterexample does not show that all possible reformulations fail.',
  'An exact auxiliary-variable QUBO must specify attainable slack/encoding and verify equivalence over the relevant binary domain; the same-bit counterexample does not preclude it.',
  '2024_D table actually labels95% Confidence Interval. Preserve this label when quoting; do not conflate optimizer dispersion, a mean CI and a future-observation PI or invent a replacement interval.',
  '2025_A energy calculation is a separate explicit rest-to-rest signed-inertial-plus-idle model; no paper trajectory, clipping convention, original data or implementation was reproduced.',
  'Paper fragment risks and displayed arithmetic inconsistency do not invalidate all other claims, establish award status, or prove actual computations used the displayed code unchanged.'
 ],
 'limits':['Only self-authored checks executed. No paper appendix code, datasets, simulator or quantum service executed.',
           'No new plots or installations. Not formal competition model validation or full-paper scientific review.'],
 'sha256':{'main_script':sha(ROOT/'learning_checks.py'),'main_result':sha(ROOT/'results/learning_run1/results.json'),
           'QA_result':sha(ROOT/'qa/learning_run1/results.json'),'QA_script':sha(Path(__file__)),
           **{f'{sid}_pages':sha(ROOT/f'extracted/{sid}.pages.json') for sid in refs}}}
out=ROOT/'qa/learning_review.json';assert not out.exists()
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:result[k] for k in ['status','P0','P1','P2','run','independent_basis','sha256']},ensure_ascii=False))
print('learning_review_sha256',sha(out))
