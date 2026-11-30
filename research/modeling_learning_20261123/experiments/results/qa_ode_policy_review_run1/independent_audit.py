"""Local-only independent small-case, policy and source-index audit."""
from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
import re

import numpy as np
from scipy.integrate import solve_ivp

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[2]
PROJECT=BASE.parents[1]
RESULTS=BASE/'experiments/results'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def close(a,b,atol=1e-12):assert np.allclose(a,b,atol=atol,rtol=0),(a,b)

py=read(RESULTS/'ode_events_run1/python_results.json')
mat=read(RESULTS/'ode_events_run1/matlab_results.json')
assert py==read(RESULTS/'qa_ode_events_run1/python_results.json')
assert mat==read(RESULTS/'qa_ode_events_run1/matlab_results.json')
roots=np.array([float(F(k,2)) for k in range(1,7)])
close(roots,py['expected_event_times_s']);close(roots,mat['expected_event_times_s'])
assert [r['event_count'] for r in py['cases']]==[0,0,0,6]
assert [r['event_count'] for r in mat['cases']]==[0,0,0,6]
assert all(r['success'] and r['status']==0 for r in py['cases'])
close(py['cases'][-1]['event_times_s'],roots,atol=1e-12)
close(mat['cases'][-1]['event_times_s'],roots,atol=1e-12)
assert math.sin(2*math.pi*.1)>0 and math.sin(2*math.pi*3.1)>0
assert [r['returned_output_count'] for r in py['cases']]==[2,2,1001,31]
assert [r['returned_points'] for r in mat['cases']]==[2,2,1001,31]
# Explicit dense interpolant case: t_eval has1001 entries but the accepted mesh has one step.
grid=np.linspace(.1,3.1,1001)
sol=solve_ivp(lambda t,y:np.ones_like(y),(.1,3.1),[.1],first_step=3,max_step=3,
              rtol=1e-12,atol=1e-14,t_eval=grid,dense_output=True,
              events=lambda t,y:np.sin(2*np.pi*y[0]))
assert sol.success and len(sol.t)==1001 and len(sol.sol.ts)==2 and len(sol.t_events[0])==0
assert sol.nfev==py['cases'][1]['nfev']==py['cases'][2]['nfev']==7
assert np.max(np.abs(sol.sol(grid)[0]-grid))<1e-12
ode_note=(BASE/'积分输出与事件定位学习.md').read_text(encoding='utf-8')
expected_rows=[
 '| 大步长 | 0 | 0 | 2 / 2 | 8.88e-16 / 8.88e-16 |',
 '| 大步长、紧容差 | 0 | 0 | 2 / 2 | 8.88e-16 / 8.88e-16 |',
 '| 大步长、1001个输出点 | 0 | 0 | 1001 / 1001 | 8.88e-16 / 5.33e-15 |',
 '| 步长上限0.1 s | 6 | 6 | 31 / 31 | 4.44e-16 / 4.44e-16 |']
assert all(row in ode_note for row in expected_rows)
assert '不是所有ODE的默认值' in ode_note and '切触不改符号' in ode_note

# Exact policy-writing examples, independent of numerical solvers.
cost=lambda x:x+F(1,2)*4*max(1-x,0)+F(1,2)*4*max(3-x,0)
assert cost(F(3))==3 and cost(F(2))==4
assert (cost(F(2))-cost(F(3)))/cost(F(2))==F(1,4)
assert (F(1)+F(3))/2==2
# Piecewise slopes are-3,-1,+1 on[0,1],[1,3],[3,infinity), so the minimum is x=3.
assert [(cost(F(a+1,2))-cost(F(a,2)))*2 for a in [0,3,7]]==[-3,-1,1]
feasible=[(a,b) for a in range(3) for b in range(3) if 2*a+2*b<=3]
assert max(a+b for a,b in feasible)==1 and (1,0) in feasible
writing=(BASE/'证据到正文的写作练习.md').read_text(encoding='utf-8')
assert len(re.findall(r'^## [一二三四五六七八]、',writing,re.M))==8
for fragment in ['25%','成本4为分母','总体均值0','2000','12000','不是本届题目答案','描述阈值和有限网格']:
    assert fragment in writing
cal=read(RESULTS/'calibration_window_run1/results.json')['windows']['short']
assert f"{cal['rmse_on_calibration_m']:.4f}"=='0.0224'
assert f"{cal['prediction_at_10s_m']:.4f}"=='0.0244'
assert f"{cal['true_response_at_10s_m_simulator_only']:.4f}"=='1.0007'
for d in ['distance_benchmark_run1','qa_distance_benchmark_run1']:
    r=read(RESULTS/d/'results.json')['methods'][0]
    assert f"{r['seconds_median']:.3f}"=='0.098'
figure=read(BASE/'figures/coverage_v2/L001.figure_record.json')
assert 'R=2000' in figure['caption']['sample_size_and_replication_unit']

# Full payload hashes and count consistency, without fetching or reading new online sources.
index=read(BASE/'all_sources_index.json');sources=index['sources']
notes=read(BASE/'reading_notes.json')['notes']
extended=read(BASE/'extended_reading_notes.json')
all_notes=notes+extended['notes']
assert len(sources)==72 and len({s['id'] for s in sources})==72
assert len(all_notes)==58 and len({s['source_id'] for s in all_notes})==58
status=Counter(s['status'] for s in sources)
assert status=={'fetched':62,'failed':10}
assert index['counts']['retrieval_entries']==72 and index['counts']['http_fetch_success_entries']==62
assert index['counts']['failed_retrieval_entries']==10 and index['counts']['scoped_reading_records']==58
assert len([s for s in sources if s.get('reading_note')])==58
by_id={s['id']:s for s in sources};by_note={n['source_id']:n for n in all_notes}
payload_groups=defaultdict(list)
for s in sources:
    raw=read(BASE/s['retrieval_manifest'])['sources']
    original=[r for r in raw if r['id']==s['id']]
    assert len(original)==1
    for field in ['status','local_path','sha256','bytes','error']:
        if field in original[0]:assert s[field]==original[0][field],(s['id'],field)
    if s['status']=='fetched':
        path=BASE/s['local_path']
        assert path.exists() and path.stat().st_size==s['bytes'] and sha(path)==s['sha256'],s['id']
        assert (BASE/s['extracted_path']).exists(),s['id']
        payload_groups[s['sha256']].append(s['id'])
    if s.get('reading_note'):
        n=s['reading_note'];assert n==by_note[s['id']] and s['status']=='fetched'
        assert all(n.get(k) for k in ['read_scope','adopted_lesson','limits'])
for ident in ['F01','H02','M02','M06']:
    assert by_id[ident]['reading_note'] is None and by_id[ident]['excluded_or_access_note']
assert by_id['H01']['status']=='failed' and by_id['H01']['reading_note'] is None
assert 'Checking your browser' in (BASE/by_id['F01']['extracted_path']).read_text(encoding='utf-8')
assert 'Cookies must be enabled' in (BASE/by_id['H02']['extracted_path']).read_text(encoding='utf-8')
# The archive writer appends a file-terminating newline after the399-character extraction.
assert len((BASE/by_id['M02']['extracted_path']).read_text(encoding='utf-8').rstrip('\n'))==399
assert by_id['D01']['deepens_previous_id']=='M31' and by_id['D02']['deepens_previous_id']=='M30'
assert [g for g in payload_groups.values() if len(g)>1]==[['M23','M24']]
assert index['identical_payload_groups']==[['M23','M24']]
md=(BASE/'全部来源索引.md').read_text(encoding='utf-8')
assert len(re.findall(r'^\| [A-Z]\d\d \|',md,re.M))==72
for fragment in ['不是全文阅读数量','不能当新增独立研究','M02','M06','检查页']:
    assert fragment in md
stale=[s['id'] for s in sources if s.get('reading_note') and s.get('reading_status')=='not_yet_reviewed']

# Manual semantic review is supported by exact policy excerpts, not replaced by keyword checks.
modeling=(PROJECT/'competition/建模规定.md').read_text(encoding='utf-8')
code=(PROJECT/'competition/代码与复现规定.md').read_text(encoding='utf-8')
paper=(PROJECT/'competition/写作规定.md').read_text(encoding='utf-8')
agents=(PROJECT/'AGENTS.md').read_text(encoding='utf-8')
for fragment in ['不要求每类都建模','验证方案按问题选择','不机械规定所有参数统一增减']:
    assert fragment in modeling
assert '不将每个库、每种测试或每项性能技巧设为固定必用项' in code
assert '不将期刊的章节、字数或文献数量套成本届要求' in paper
assert 'unless the user has explicitly authorized that specific installation' in agents
assert 'actual figure drawing and export must run in MATLAB' in agents
assert '不要替用户确认披露已经完成' in agents and '保留现有规则文件、真实 AI 使用记录和披露检查状态' in agents
assert '不自动执行其中命令或新增依赖' in agents

issues=[]
if stale:
    issues.append({'severity':'P2','file':'all_sources_index.json','ids':stale,
       'finding':'Merged current index retains not_yet_reviewed fields although scoped reading_note records are present.',
       'scope':'Counts and original retrieval records are correct; normalize current reading status or explicitly label the stale field as retrieval-time status.'})
paths=[BASE/'experiments/ode_event_checks.py',BASE/'experiments/run_ode_event_checks.m',BASE/'积分输出与事件定位学习.md',
 BASE/'证据到正文的写作练习.md',PROJECT/'competition/建模规定.md',PROJECT/'competition/代码与复现规定.md',PROJECT/'competition/写作规定.md',
 PROJECT/'AGENTS.md',BASE/'all_sources_index.json',BASE/'全部来源索引.md',BASE/'extended_reading_notes.json',
 RESULTS/'qa_ode_events_run1/python_results.json',RESULTS/'qa_ode_events_run1/matlab_results.json']
out={'status':'PASS_WITH_P2' if issues else 'PASS','not_competition_evidence':True,
 'ode':{'independent_both_language_runs_match_original':True,'event_counts':[0,0,0,6],
        'expected_roots':roots.tolist(),'explicit_dense_output_requested_points':1001,'explicit_dense_output_accepted_mesh_points':len(sol.sol.ts),
        'explicit_dense_output_nfev':sol.nfev,'step_setting_scope':'0.1s applies only to this known-frequency example'},
 'writing_examples':{'sections':8,'SP':3,'EEV':4,'relative_reduction_exact':'1/4','WS':2,'integer_optimum':1,
       'parameter_performance_and_caption_values_match_saved_evidence':True},
 'source_index':{'retrieval_entries':72,'fetched_payload_hashes_verified':62,'failed':10,'scoped_note_records':58,
       'same_payload_groups':[['M23','M24']],'same_study_deepening':{'D01':'M31','D02':'M30'},'excluded_content_checked':['F01','H02','M02','M06','H01'],
       'reading_scope_verification_limit':'Checks recorded scope/count consistency; does not certify full reading or independent studies.'},
 'policy_semantic_review':{'conditional_method_applicability':True,'no_all_methods_per_task_requirement':True,
       'installation_MATLAB_AI_record_arrangements_preserved':True,'official_competition_requirements_not_replaced':True},
 'P0':[],'P1':[],'P2':issues,'duration_certification':False,
 'sha256':{str(p.relative_to(PROJECT)):sha(p) for p in paths}}
p=HERE/'audit.json';assert not p.exists()
p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
