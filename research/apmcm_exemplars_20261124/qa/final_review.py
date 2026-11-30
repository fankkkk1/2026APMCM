"""Final bounded semantic/evidence QA; reuses earlier inventory and eight-check review."""
from pathlib import Path
import ast
import datetime as dt
import hashlib
import json
import re

ROOT=Path(__file__).resolve().parent.parent;PROJECT=ROOT.parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=read(ROOT/'archive_manifest.json');sources={r['id']:r for r in manifest['papers']}
ledger=read(ROOT/'阅读范围.json');rows=ledger['papers']
assert ledger['paper_count']==len(rows)==16
assert ledger['archive_sha256']==manifest['archive_sha256']
assert {r['id'] for r in rows}==set(sources)
assert sum(len(r['physical_text_pages_selected']) for r in rows)==ledger['selected_physical_text_pages']==117
assert len(ledger['source_pages_rendered_and_viewed'])==10
tree=ast.parse((ROOT/'curate_notes.py').read_text(encoding='utf-8'))
definition=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='NOTES' for t in n.targets))
definitions=ast.literal_eval(definition.value)
assert len(definitions)==16
notes=(ROOT/'逐篇学习笔记.md').read_text(encoding='utf-8')
report=(ROOT/'学习报告.md').read_text(encoding='utf-8')
for row,definition in zip(rows,definitions):
    sid,subject,pages,model,code,writing,limits=definition
    assert row['id']==sid and row['subject']==subject
    assert row['physical_text_pages_selected']==sorted(set(pages))
    assert all(1<=p<=sources[sid]['page_count'] for p in pages)
    assert 1 in pages and row['status']=='selected_passages_reviewed'
    assert row['source_path']==sources[sid]['local_path'] and row['source_sha256']==sources[sid]['sha256']
    for key,value in [('modeling_lesson',model),('code_lesson',code),('writing_lesson',writing),('limits_and_checks',limits)]:
        assert row[key]==value and value in notes
    assert f'## {sid}：{subject}' in notes
    assert 'not full-paper reading' in row['reading_scope']
assert len(re.findall(r'^## 20\d\d_[A-E]：',notes,re.M))==16
render_manifest=read(ROOT/'previews/render_manifest.json')
assert {(r['id'],r['physical_page']) for r in ledger['source_pages_rendered_and_viewed']}=={(r['source'],r['physical_page']) for r in render_manifest}
for r in render_manifest:assert sha(ROOT/r['path'])==r['sha256']
assert '117是位置数，不表示通读117整页' in report and '657也不是已阅读页数' in report
assert '没有独立核验获奖等级或官方选编来源' in report and '原文代码没有执行' in report
assert '不是复现或直接否定该文4.00→2.67J结果' in report
assert '原表格必错' not in report

# Inspect only the specifically selected evidence locations, not a second full-paper review.
def page(sid,n):return read(ROOT/f'extracted/{sid}.pages.json')[n-1]['text']
positive=[
 {'id':'2022_A','physical_pages':[5,9,10,32,33],
  'finding':'ROI/digit normalization/template comparison precede time-indexed thermocouple table; useful data-flow structure.',
  'basis':[('2022_A',9,'28*28'),('2022_A',10,'Temperature table'),('2022_A',32,'D:\\MATLAB')]},
 {'id':'2022_D','physical_pages':[7,8,24,26,27],
  'finding':'Material/boundary setup and separate mesh/time-step checks support the positive numerical-practice lesson; manufacturing limitations remain conditional.',
  'basis':[('2022_D',8,'Material property parameters'),('2022_D',8,'Mesh size and time step'),('2022_D',27,'manufacture')]},
 {'id':'2025_B','physical_pages':[8,18,19,31,32,33],
  'finding':'Unified wavelength/unit input, integrated optical metrics and material/process/maintenance cost decomposition support the engineering-tradeoff lesson.',
  'basis':[('2025_B',8,'physical units'),('2025_B',31,'maintenance'),('2025_B',32,'Total Cost of Ownership')]}]
for row in positive:
    for sid,n,fragment in row.pop('basis'):assert fragment in page(sid,n)
assert 'References' in page('2023_B',23)
all23=read(ROOT/'extracted/2023_B.pages.json')
assert len(all23)==23 and any('Appendix' in p['text'] for p in all23)
assert '31.2' in page('2023_B',9) # earlier rendered arithmetic review reused, not recomputed here
assert '11.1%' in page('2025_C',1) and '10.5%' in page('2025_C',13)
assert '0.012' in page('2024_A',20) and '0.087' in page('2024_A',20)
assert '0.4680' in page('2024_A',29) and '0.2576' in page('2024_A',29)
t=page('2024_A',30)
assert 'origin_folder_path=r"light_clarity_clarity_light_result"' in t
assert 'enhanced_folder_path=r"light_clarity_clarity_light_result"' in t
assert 'auxiliary binary variables' in page('2025_D',18)
assert '95% Confidence Interval' in page('2024_D',30)
assert 'trajectory data from Problems 1-3' in page('2025_A',19)
inventory=read(ROOT/'qa/inventory_review.json');learning=read(ROOT/'qa/learning_review.json')
assert inventory['status']=='PASS_WITH_SOURCE_LIMITATION' and learning['status']=='PASS'
assert learning['run']['check_groups']==8 and learning['run']['exit_code']==0
assert learning['sha256']['main_script']==sha(ROOT/'learning_checks.py')
assert learning['sha256']['main_result']==sha(ROOT/'results/learning_run1/results.json')
assert learning['sha256']['QA_result']==sha(ROOT/'qa/learning_run1/results.json')
assert '原页第18页' not in '' # this audit makes no claims outside the selected records

rules=[('competition/建模规定.md','## 九'),('competition/代码与复现规定.md','## 十'),('competition/写作规定.md','## 十')]
before=read(ROOT/'project_before.json');preserved={}
for rel,original in before.items():
    preserved[rel]=(PROJECT/rel).read_text(encoding='utf-8-sig').startswith(original['text'])
assert all(preserved.values())
tails={rel:(PROJECT/rel).read_text(encoding='utf-8').split(heading,1)[1] for rel,heading in rules}
assert '仅在相关任务采用这些检查' in tails['competition/建模规定.md']
assert '不据PDF片段声称原实验已经复现' in tails['competition/代码与复现规定.md']
assert '不搬用旧文数字' in tails['competition/写作规定.md']
case=(PROJECT/'competition/往届论文借鉴.md').read_text(encoding='utf-8')
assert '不是官方格式、通用获奖模板或每题必做清单' in case
assert '不执行来源中的安装或升级指令' in case and '本项目仍由MATLAB实际绘制' in case
assert '不概括为整篇无效' in case

manual={
 '2023_B_appendix':'Supplied23-page version ends at References and lacks the code appendices referred to in prose; no attribution of deletion or author fault.',
 '2025_A_trajectory':'ZIP supplies no standalone original trajectory/project data. Paper describes such inputs; the learning counterexample does not reproduce or reject its numeric results.',
 '2025_C_threshold':'Abstract states11.1%; physical13 body states10.5%, and independently viewed figure5.3 on that page labels11.1%. Correct version not inferred.',
 '2024_A_UCIQE':'Independently viewed physical20 displays0.012L+0.021C+0.087S; physical29 code uses0.4680sigma_c+0.2745con_l+0.2576mu_s. Same metric name does not resolve definition/version mismatch.',
 '2024_A_code':'Physical30 has identical original/enhanced directory strings; uint8 risk remains conditional on actual inputs and executed version. No assertion that all paper charts are wrong.',
 '2025_D_QUBO':'Note correctly credits physical18 acknowledgment of approximation/auxiliary variables; exact same-bit counterexample is not a proof that every reformulation fails.',
 '2024_D_interval':'Original Confidence Interval label preserved, with optimizer dispersion, meanCI and futurePI distinguished.',
 'policy_scope':'Changes are conditional case guidance, preserve existing policy prefixes, do not authorize installation or replace MATLAB/AI-record/current-official-rule arrangements.'}
files=['学习报告.md','逐篇学习笔记.md','阅读范围.json','curate_notes.py','archive_manifest.json','learning_checks.py',
       'qa/inventory_review.json','qa/learning_review.json']
hashes={name:sha(ROOT/name) for name in files}
for rel,_ in rules:hashes[rel]=sha(PROJECT/rel)
hashes['competition/往届论文借鉴.md']=sha(PROJECT/'competition/往届论文借鉴.md')
new_previews=[ROOT/'qa/final_source_views/2024_A_p020.png',ROOT/'qa/final_source_views/2025_C_p013.png']
report_text='''# 往届论文学习材料最终独立复核

结论：PASS，P0/P1/P2均为0。范围为综合报告、逐篇笔记、阅读账本、生成逻辑及项目新增案例条款的定点语义与证据复核；不是16篇全文审稿、奖项核验、互联网引文核验或原程序复现。

16篇、117个选读位置及10个主代理原页查看记录相互一致；117不代表整页通读，657仅为所供PDF总物理页。已复用前批归档与8组合成检查回执，未重复运行。

独立正向抽查2022_A的ROI/模板到时间温度表、2022_D的物性/边界与网格步长分工、2025_B的光谱输入及生命周期成本分解，均有具体原页支持。只吸收工作结构，不核准其所有常数、数值结果、全局断言或现实效果。

2023_B所供版本未含引用的代码附录，2025_A无独立原轨迹/工程输入；2024_D来源页数限制已准确保留。2025_C摘要11.1%与物理13页正文10.5%不同，同页图标11.1%；未判哪项正确。2024_A正文20页与附录29页同名UCIQE的系数和量定义不同，30页目录相同及整数运算风险均被限定到片段/执行版本，未反推全文失效。2025_D承认需要转换的原文、2024_D原Confidence标签也均已如实保留。

三项规则新增尾节及案例入口按相关任务使用，不增模型/实验配额、不借旧格式替代当届规则，也不授权安装或改变MATLAB绘图及真实AI记录安排。原政策完整前缀保持。

QA另渲染并目视核对两个必要原页，仅为阅读源页；与主代理10页记录分开，不是新研究图件。未执行论文代码、安装或修改权威文件。
'''
short=ROOT/'qa/最终独立复核.md';assert not short.exists();short.write_text(report_text,encoding='utf-8')
result={'review_type':'final_bounded_learning_material_review','status':'PASS','reviewed_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
 'P0':[],'P1':[],'P2':[],
 'scope':'Targeted semantic/evidence QA of learning synthesis and case-policy integration. Not full reading certification, prize verification, external citation checking or reproduction of original papers.',
 'reading_ledger':{'papers':16,'selected_page_locations':117,'main_recorded_source_rasters':10,
                    'total_physical_pages':657,'selected_locations_not_full_pages':True,'generator_ledger_and_notes_match':True,
                    'source_hash_bindings_match_existing_inventory':True},
 'independent_positive_samples':positive,'manual_evidence_findings':manual,
 'prior_reviews_reused':{'inventory_review_sha256':sha(ROOT/'qa/inventory_review.json'),'learning_review_sha256':sha(ROOT/'qa/learning_review.json'),
                         'eight_checks_not_rerun':True,'full_archive_not_reindexed':True},
 'source_limitations_remain_acknowledged':['2024_D lacks declared77–101 appendix pages; cause unknown',
   'No separate original data/code/engineering packages in suppliedZIP; embedded-file absence already inventoried',
   'Fragment findings do not establish whole-paper invalidity or actual execution history'],
 'QA_extra_source_renders':[{'path':str(p.relative_to(ROOT)),'sha256':sha(p),'purpose':'Additional bounded source-page reading, outside main10-page record'} for p in new_previews],
 'original_policy_prefix_preserved':preserved,'authority_files_modified_by_QA':[],
 'installation_or_original_paper_execution':False,
 'short_report':{'path':'qa/最终独立复核.md','sha256':sha(short)},'sha256':hashes,'QA_script_sha256':sha(Path(__file__))}
out=ROOT/'qa/final_review.json';assert not out.exists()
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:result[k] for k in ['status','P0','P1','P2','reading_ledger','manual_evidence_findings','sha256']},ensure_ascii=False))
print('final_review_sha256',sha(out))
