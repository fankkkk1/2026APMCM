"""Read-only closeout review with isolated guard fixtures and exact small arithmetic."""
from pathlib import Path
from collections import Counter
import ast
import datetime as real_dt
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import re
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent;BASE=HERE.parents[2];PROJECT=BASE.parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def definitions(path,name):
    ns={'__name__':name,'__file__':str(path)}
    exec(compile(path.read_text(encoding='utf-8'),str(path),'exec'),ns)
    return ns

report=(BASE/'学习报告.md').read_text(encoding='utf-8')
transfer=(BASE/'题型迁移推演.md').read_text(encoding='utf-8')
communication=(BASE/'建模沟通补读.md').read_text(encoding='utf-8')
qa=(BASE/'qa/综合复核.md').read_text(encoding='utf-8')
assert '这是设计推演，不是实际题面' in transfer and '没有相应数据或已运行结果' in transfer
assert '不能在正式论文中改成已完成' in transfer
assert '不能直接当成本届比赛要求' in communication and '没有通读236页' in communication
pages=read(BASE/'extracted/M22.pages.json')
selected=[91,92,93,102,103,104,105,106,217,218,219,220,221]
selected_text={p['page_number']:p['text'] for p in pages if p['page_number'] in selected}
assert len(pages)==236 and len(selected_text)==13
assert all(text.strip().splitlines()[0]==str(page-2) for page,text in selected_text.items())
initial=set(range(14,22))|set(range(89,92));additional=set(selected)
assert initial&additional=={91} and len(initial|additional)==23
assert 'COMMUNICATING EFFECTIVELY' in selected_text[91]
assert 'Passive voice is acceptable' in selected_text[217]
assert 'ID numbers' in selected_text[218] and 'POINTS TOTAL' in selected_text[220]
assert 'STAND-ALONE EXECUTIVE SUMMARIES' in selected_text[221]

# Current metadata only: previous62 payload checks are reused, not rerun.
builder=definitions(BASE/'build_source_index.py','independent_index_module')
retrieval=[]
for name in builder['MANIFESTS']:
    retrieval.extend([{**r,'retrieval_manifest':name} for r in read(BASE/name)['sources']])
assert len(retrieval)==73 and len({r['id'] for r in retrieval})==73
counts=Counter(r['status'] for r in retrieval);assert counts=={'fetched':63,'failed':10}
extra=[dict(source_id=i,evidence_type=e,read_scope=s,adopted_lesson=l,limits=x) for i,e,s,l,x in builder['EXTENDED']]
assert len(extra)==21 and extra==read(BASE/'extended_reading_notes.json')['notes']
main_notes=read(BASE/'reading_notes.json')['notes'];assert len(main_notes)==38
notes=main_notes+extra;assert len({n['source_id'] for n in notes})==len(notes)==59
by_note={n['source_id']:n for n in notes};by_raw={r['id']:r for r in retrieval}
index=read(BASE/'all_sources_index.json');assert len(index['sources'])==73
for s in index['sources']:
    original=by_raw[s['id']]
    for k in ['status','sha256','bytes','local_path','retrieval_manifest']:
        if k in original:assert s[k]==original[k],(s['id'],k)
    assert s['retrieval_reading_status']==original.get('reading_status','not_recorded_in_original_retrieval')
    assert s.get('reading_note')==by_note.get(s['id'])
    if s.get('reading_note'):assert s['reading_status']=='reviewed_with_explicit_scope'
assert index['counts']['retrieval_entries']==73 and index['counts']['http_fetch_success_entries']==63
assert index['counts']['failed_retrieval_entries']==10 and index['counts']['scoped_reading_records']==59
assert index['counts']['supplementary_scoped_reading_records']==21
assert set(index['expanded_existing_scope'])=={'W01','W03','M23','M11','M22'}
assert 'not an additional archived payload' in index['expanded_existing_scope']['W01']
md=(BASE/'全部来源索引.md').read_text(encoding='utf-8')
assert len(re.findall(r'^\| [A-Z]\d\d \|',md,re.M))==73
assert '73条归档获取记录' in md and '成功63条' in md and '阅读记录59条' in md
assert '共73条获取记录、63条成功下载、10条失败' in report
assert '主体38条选读记录与延长阶段21条记录' in report
original_manifest=read(BASE/'source_manifest.json')['sources']
assert len(original_manifest)==49 and sum(s['status']=='fetched' for s in original_manifest)==40
historical=(BASE/'来源目录.md').read_text(encoding='utf-8')
assert len(re.findall(r'^\| [A-Z]\d\d \|',historical,re.M))==49
assert '首阶段49条获取记录及当时阅读范围' in historical
teaching_groups=[len(read(BASE/f'experiments/results/{name}/results.json')['checks']) for name in ['minimal_run1','model_run2','decision_run1']]
matlab=read(BASE/'experiments/results/matlab_run2/results.json')
native_groups=['cross_language','linear_integer','convex_nlp','ode_accuracy','randomness']
assert all(k in matlab for k in native_groups) and sum(teaching_groups)+len(native_groups)==20
assert '不是独立研究数量' in report and '初次结论：FAIL，一项 P1' in qa
assert '旧快照' in qa
assert '首次 chunk_256' in qa and '初次绘图准备' in qa and 'square/diamond' in qa
assert '72条获取' in qa and '第八批' in qa # historical batch count, distinct from current73

# Newly added I01: verify this one payload and selected-page metadata only.
i=by_raw['I01'];ip=BASE/i['local_path']
assert ip.stat().st_size==i['bytes'] and sha(ip)==i['sha256']
ipages=read(BASE/i['extracted_path']);assert len(ipages)==19
assert 'doi 10.1287/opre.1030.0065' in ipages[0]['text']
assert 'Theorem 2.' in ipages[4]['text'] and 'independent and symmetri-' in ipages[4]['text']
inote=by_note['I01'];assert 'Physical PDF1–5' in inote['read_scope'] and '未通读19页' in inote['limits']
robust=read(BASE/'experiments/results/robust_budget_run1/results.json')
replica=read(BASE/'experiments/results/qa_robust_budget_run1/results.json')
ra=robust.copy();rb=replica.copy();ra.pop('created_at_utc');rb.pop('created_at_utc');assert ra==rb
exact=[]
for row,gamma in zip(robust['cases'],[F(0),F(1),F(3,2),F(3)]):
    # Exchange argument: spend budget in descending coefficient order4,2,1.
    remaining=gamma;support=F(0)
    for d in [4,2,1]:
        used=min(F(1),remaining);support+=d*used;remaining-=used
    t=F(15)/(10+support)
    assert F(row['support_primal'])==F(row['support_dual'])==support and F(row['optimal_t'])==t
    loads=[t*(10+4*a+2*b+c) for a,b,c in product([-1,1],repeat=3)]
    probability=F(sum(load>15 for load in loads),8)
    assert F(row['independent_symmetric_sign_violation_probability'])==probability
    assert F(row['max_load_in_budget_set'])==15 and F(row['max_load_in_full_box'])==max(loads)
    assert [F(v['load']) for v in row['sign_outcomes']]==loads
    assert [v['violates'] for v in row['sign_outcomes']]==[load>15 for load in loads]
    exact.append({'gamma':str(gamma),'support':str(support),'t':str(t),'P_strict_violation':str(probability)})
assert robust['cases'][2]['sign_outcomes'][-2]['load']=='15' and not robust['cases'][2]['sign_outcomes'][-2]['violates']
assert F(1)+F(1,2)<=F(3,2) and 4+2*F(1,2)==5
rtext=(BASE/'鲁棒保证与概率风险.md').read_text(encoding='utf-8')
assert '严格指L>15' in rtext
assert '没有用三维构造验证原文一般概率界' in rtext and '不能把Γ=1.5改写成' in rtext

# Real completion is never invoked. Freeze an isolated clone one second before the user deadline.
session=read(BASE/'session.json')
assert session['not_before_finish_utc']=='2026-11-23T14:48:00+00:00'
assert session['user_extended_deadline_local']=='2026-11-23T22:48:00+08:00'
verify_path=BASE/'verify_study_artifacts.py'
verify=definitions(verify_path,'independent_guard_module')
deadline=real_dt.datetime.fromisoformat(session['not_before_finish_utc'])
fixture=HERE/'early_completion_fixture';fixture.mkdir()
(fixture/'session.json').write_text(json.dumps(session),encoding='utf-8')
before=sha(fixture/'session.json')
class Frozen:
    @staticmethod
    def now(tz=None):return deadline-real_dt.timedelta(seconds=1)
    @staticmethod
    def fromisoformat(s):return real_dt.datetime.fromisoformat(s)
class FakeParser:
    def add_argument(self,*a,**kw):pass
    def parse_args(self):return SimpleNamespace(complete_session=True)
verify['ROOT']=fixture;verify['PROJECT']=fixture
verify['dt']=SimpleNamespace(datetime=Frozen,timezone=real_dt.timezone)
verify['argparse']=SimpleNamespace(ArgumentParser=FakeParser)
try:verify['main']()
except RuntimeError as e:assert str(e)=='Requested study time has not reached the user deadline'
else:raise AssertionError('Early completion was not rejected')
assert list(p.name for p in fixture.iterdir())==['session.json'] and sha(fixture/'session.json')==before
tree=ast.parse(verify_path.read_text(encoding='utf-8'))
main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
failed=next(n for n in main.body if isinstance(n,ast.If) and ast.unparse(n.test)=='args.complete_session and errors')
try:exec(compile(ast.Module(body=[failed],type_ignores=[]),'<isolated-error-guard>','exec'),{'args':SimpleNamespace(complete_session=True),'errors':['synthetic integrity error']})
except RuntimeError as e:assert 'Do not complete a failed verification' in str(e)
else:raise AssertionError('Failed integrity check did not block completion')
verification=read(BASE/'verification.json')
assert verification['not_formal_competition_certification'] and verification['time_requirement']['completion'] is None
assert verification['status']=='technical_checks_pass_time_pending' and not verification['errors']
assert 'Integrity checks do not establish model validity' in verification['limits'][0]

paths=['题型迁移推演.md','建模沟通补读.md','学习报告.md','来源目录.md','qa/综合复核.md','build_source_index.py',
       'verify_study_artifacts.py','all_sources_index.json','全部来源索引.md','extended_reading_notes.json',
       '鲁棒保证与概率风险.md','experiments/robust_budget_checks.py','experiments/results/robust_budget_run1/results.json',
       'extracted/M22.pages.json','late_robustness_source_manifest.json']
out={'status':'PASS','not_competition_evidence':True,'P0':[],'P1':[],'P2':[],
 'transfer_review':'Three hypothetical designs clearly distinguished from completed studies; teaching rubrics not competition rules.',
 'M22_scope':{'physical_pages':selected,'printed_pages':[p-2 for p in selected],'overlap_with_first_read':[91],
              'all_guide_pages':236,'unique_combined_selected_pages':23},
 'current_source_counts':{'retrieval':73,'downloaded':63,'failed':10,'scoped_notes':59,'extended_notes':21},
 'source_checks':'Metadata join/current states verified; prior62 payload QA reused, only newI01 payload hashed.',
 'original_stage_check_groups':{'python':teaching_groups,'MATLAB':5,'total':20,'not_independent_studies':True},
 'robust_exact_results':exact,
 'time_guard':{'isolated_one_second_early_completion_rejected':True,'fixture_writes_after_rejection':0,
               'failed_integrity_guard_rejected':True,'real_completion_not_invoked':True,'duration_certification':False},
 'integrity_checker_scope':'File identity, syntax, links and selected-source binding; not scientific validity or competition certification.',
 'sha256':{p:sha(BASE/p) for p in paths}}
out_path=HERE/'audit.json';assert not out_path.exists()
out_path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
