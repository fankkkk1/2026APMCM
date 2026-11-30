"""Pilot-resume/control orchestration QA, not new scientific study results."""
from pathlib import Path
from datetime import datetime,timezone
from types import SimpleNamespace
import sys,json,hashlib,subprocess,time,shutil
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

QA=Path(__file__).resolve().parent;STAGE=QA.parent;ROOT=STAGE.parents[2];SRC=STAGE/'src'
OUT=QA/'independent_clock_runner_v1';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(SRC))
import common
import run_clock_remaining as runner
from clock_hgb import ClockData
from refinement_common import HGB
source=SRC/'run_clock_remaining.py'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name,value):common.save(OUT/name,value)
before=sha(source);assert before=='198012fb8bd8609215f820bea3645619ae2e82913e7b639f3a0c428f1b1b47cb'
start=time.perf_counter();checks={}
def fit(x,y,xt,config):return np.column_stack([HistGradientBoostingRegressor(**{**HGB,**config}).fit(x,y[:,j]).predict(xt) for j in range(2)])
with threadpool_limits(limits=2):
    run=subprocess.run([sys.executable,'-B','-X','utf8',str(source),'minimal','--output',str(OUT/'author_entry_replay')],cwd=ROOT,capture_output=True,text=True,encoding='utf8',timeout=120)
    (OUT/'author_entry_replay.log').write_text(run.stdout+run.stderr,encoding='utf8')
    assert run.returncode==0,run.stdout+run.stderr
    checks['actual_minimal_CLI_exit_code']=run.returncode
    # Real small-data controls: direct independent sklearn fits and native zero state.
    heats=[]
    for h in common.load_heats():
        if h['attachment'] not in [1,2,5,7]:continue
        n=len(h['time_s']);heats.append({k:v[:600].copy() if isinstance(v,np.ndarray) and v.shape and v.shape[0]==n else v for k,v in h.items()})
    config={'max_iter':20,'max_leaf_nodes':3,'min_samples_leaf':20}
    small=ClockData(heats,[(0.,0.),(10.,100.),(30.,400.)],config);held=small.groups[0];test=small.g==held
    b,z=runner.controls(small,held,'state686')
    expectedb=fit(small.proc[~test,:1],small.y[~test],small.proc[test,:1],config)
    x=small.x((0.,0.),'state686');expectedz=fit(x[~test],small.y[~test],x[test],config)
    assert np.allclose(b,expectedb,rtol=0,atol=1e-12) and np.allclose(z,expectedz,rtol=0,atol=1e-12)
    from transport_clock_study import optical_state
    for h in heats:
        take=small.g==h['heat'];ix=np.rint(small.v[take]/.5).astype(int)
        assert np.array_equal(small.all_x[(0.,0.)][take],optical_state(h)[ix])
    checks['real_controls']={'rows':len(small.y),'zero_state_equals_instantaneous_state':True,'oxygen_and_zero_direct_fit_tolerance':1e-12}

    # Actual completed full-budget pilot import guard, without rerunning its clock search.
    realpilot=STAGE/'results/clock_pilot_v1'
    realrun=runner.pilot_sources(realpilot)
    assert realrun['status']=='pilot_complete'
    raw=common.cache_data()
    parent=pd.read_csv(ROOT/'competition/logs/repro/b_full10_20261126/clock_expanded_v2/oof_predictions.csv',float_precision='round_trip')
    parent=parent.loc[parent.model=='zero_clock'].sort_values(['heat','receipt_time_s'])
    lookup={(str(h),float(t)):i for i,(h,t) in enumerate(zip(raw['g'],raw['t']))}
    target=np.array([lookup[str(h),float(t)] for h,t in zip(parent.heat,parent.receipt_time_s)])
    light=SimpleNamespace(raw=raw,target=target,g=raw['g'][target],v=raw['t'][target],y=raw['y'][target])
    light.groups=tuple(np.unique(light.g));light.changed_counter_rows={h:0 for h in light.groups}
    actual=pd.read_csv(realpilot/'predictions.csv',float_precision='round_trip')
    retained=actual.loc[actual.model.isin(['state686','oxygen_same_support'])].copy()
    first=light.groups[0]
    assert runner.validate_pilot_rows(light,retained,'state686',first)
    assert len(target)==10785
    choice=[r for r in json.loads((realpilot/'choices.json').read_text(encoding='utf8')) if r['budget']=='state686']
    assert len(choice)==1 and choice[0]['held']==first and set(choice[0]['source_heats'])==set(light.groups)-{first}
    # Explicit corrupt-import cases, all on QA copies/in-memory tables only.
    corruptions=[('prediction_raw',np.nan),('prediction_raw',np.inf),('prediction',-1.),('quality_keep',False),('origin_time_s',-1.),('origin_C_m3',-1.),('horizon_s',1.),('truth',-999.),('gas','unknown'),('model','unknown'),('study','wrong')]
    rejected=[]
    for field,value in corruptions:
        bad=retained.copy();bad.loc[bad.index[0],field]=value
        try:runner.validate_pilot_rows(light,bad,'state686',first)
        except ValueError:rejected.append(field+':'+str(value))
        else:raise AssertionError('Corrupt pilot accepted '+field)
    for bad in [retained.iloc[:-1],pd.concat([retained.iloc[:-1],retained.iloc[:1]],ignore_index=True)]:
        try:runner.validate_pilot_rows(light,bad,'state686',first)
        except ValueError:pass
        else:raise AssertionError('Missing/duplicate pilot row accepted')
    checks['actual_pilot_import']={'rows_after_budget_filter':len(retained),'receiver_rows':int((light.g==first).sum()),'source_provenance_verified':True,'rejected_field_corruptions':rejected,'missing_duplicate_rejected':True,'unwanted688_not_in_filtered_rows':not(retained.model=='state_process688').any()}

    # Exercise complete evaluator control flow with the real10785keys and labeled mock predictions.
    mockpilot=OUT/'MOCK_PILOT_NOT_RESEARCH_DATA';(mockpilot/'executed_sources').mkdir(parents=True)
    (mockpilot/'QA_SCOPE.txt').write_text('Mock constant prediction vectors for orchestration tests only. Not research fit data.\n',encoding='utf8')
    source_rows=[]
    for name in ['clock_hgb.py','common.py']:
        p=SRC/name;shutil.copyfile(p,mockpilot/'executed_sources'/name);source_rows.append({'path':str(p.relative_to(ROOT)),'sha256':sha(p)})
    common.save(mockpilot/'design.json',{'sources':source_rows})
    mockrun={'status':'pilot_complete','outer_heats':[first],'budgets':['state686','state_process688'],'source_sha256':sha(SRC/'clock_hgb.py')}
    common.save(mockpilot/'run.json',mockrun)
    common.save(mockpilot/'support.json',{'rows':10785,'counter_envelope_changes':light.changed_counter_rows,'support':[]})
    def choice_for(held,budget):return {'held':held,'budget':budget,'source_heats':sorted(set(light.groups)-{held}),'selected':{'tau0_s':0.,'k_m3':0.,'loss':0.},'scope':'MOCK ORCHESTRATION ONLY'}
    common.save(mockpilot/'choices.json',[choice_for(first,'state686'),choice_for(first,'state_process688')])
    common.save(mockpilot/'timing.json',[{'held':first,'budget':'state686','seconds':0.},{'held':first,'budget':'state_process688','seconds':0.}])
    frames=[];take=light.g==first
    for name,vec in [('state686',[1.,2.]),('state_process688',[3.,4.]),('oxygen_same_support',[.5,1.])]:
        common.append_predictions(frames,raw,target[take],np.tile(vec,(take.sum(),1)),study='same_input_clock_HGB',model=name,horizon_s=0)
    pd.concat(frames,ignore_index=True).to_csv(mockpilot/'predictions.csv',index=False)
    # Runtime source/execute binding guards must reject each altered QA source record.
    runner.pilot_sources(mockpilot)
    badrun=dict(mockrun,source_sha256='0'*64);common.save(mockpilot/'run.json',badrun)
    try:runner.pilot_sources(mockpilot)
    except ValueError:pass
    else:raise AssertionError('Run source mismatch accepted')
    common.save(mockpilot/'run.json',mockrun)
    p=mockpilot/'executed_sources/clock_hgb.py';original=p.read_bytes();p.write_bytes(original+b'\n# QA mutation\n')
    try:runner.pilot_sources(mockpilot)
    except ValueError:pass
    else:raise AssertionError('Executed source mismatch accepted')
    p.write_bytes(original)
    class MockData:
        def __init__(self):
            self.raw=raw;self.target=target;self.g=light.g;self.v=light.v;self.y=light.y
            self.groups=light.groups;self.changed_counter_rows=light.changed_counter_rows;self.config={}
            self.proc=raw['proc16'][target][:,[1,3]];self.calls=[]
        def x(self,candidate,budget):return np.broadcast_to(np.zeros((len(target),1)),(len(target),686))
        def select(self,held,budget):
            self.calls.append(held);n=int((self.g==held).sum())
            return np.tile([1.,2.],(n,1)),choice_for(held,budget)
    mock=MockData();saved_data,saved_controls=runner.ClockData,runner.controls
    runner.ClockData=lambda:mock
    runner.controls=lambda data,held,budget:(np.tile([.5,1.],((data.g==held).sum(),1)),np.tile([.75,1.5],((data.g==held).sum(),1)))
    mockout=OUT/'MOCK_FULL_EVALUATOR_NOT_RESEARCH_DATA';mockout.mkdir()
    runner.evaluate(mockout,str(mockpilot),'state686')
    runner.ClockData,runner.controls=saved_data,saved_controls
    assert mock.calls==list(light.groups[1:])
    predictions=pd.read_csv(mockout/'predictions.csv',float_precision='round_trip')
    assert set(predictions.model)=={'state686','oxygen_same_support','zero_state686'}
    assert len(predictions)==10785*3*2
    assert not predictions.duplicated(['heat','gas','model','target_time_s']).any()
    for (heat,gas,model),dd in predictions.groupby(['heat','gas','model']):
        assert np.array_equal(dd.target_time_s.to_numpy(),light.v[light.g==heat])
    choices=json.loads((mockout/'choices.json').read_text(encoding='utf8'))
    assert sorted(r['held'] for r in choices)==sorted(light.groups)
    ledger=json.loads((mockout/'control_ledger.json').read_text(encoding='utf8'))
    assert len(ledger)==10
    for r in ledger:
        assert set(r['training_heats'])==set(light.groups)-{r['held']}
        assert r['training_rows']==int((light.g!=r['held']).sum()) and r['test_rows']==int((light.g==r['held']).sum())
        assert r['zero_candidate']==[0.,0.] and r['zero_features']==686 and r['oxygen_features']==1
    checks['mock_resume_evaluator']={'scope':'Constant mock predictions on real receiving keys; orchestration only, not a scientific fit.','new_select_calls':mock.calls,'pilot_fold_select_calls':mock.calls.count(first),'choice_fold_count':len(choices),'prediction_rows':len(predictions),'no_duplicate_keys':True,'all_ten_fold_models_and_controls_covered':True,'688_rows_excluded':True,'source_corruption_guards':True}
assert sha(source)==before,'Frozen runner source changed'
checks.update(status='PASS',seconds=time.perf_counter()-start,timestamp_utc=datetime.now(timezone.utc).isoformat(),source_sha256=before,
    scope='New pilot reuse,zero/C controls,coverage and import guard logic only. Frozen ClockData remains covered by P1_deltaD. No real remaining-nine-fold scan or performance claim.')
save('independent_checks.json',checks)
print(json.dumps({k:checks[k] for k in ['status','seconds','source_sha256','real_controls','actual_pilot_import','mock_resume_evaluator']},ensure_ascii=False,indent=2))
