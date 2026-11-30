"""Freeze all delivered results and call the installed reproduction utility."""
from pathlib import Path
import json,sys,subprocess,shutil
import pymupdf as fitz
from refinement_common import ROOT,LOG,load_heats,save,digest,HGB
OUT=ROOT/'competition/results/b_full10_20261126'
def main():
 render=json.loads((LOG/'render_v4.json').read_text());assert all(r['returncode']==0 and not r['stderr'] for r in render)
 aliases={'B_full10_detailed_solution_v4.pdf':'B_完整数据三问详细解答.pdf','B_full10_notation_v4.pdf':'B_符号与口径说明.pdf'}
 for a,b in aliases.items():shutil.copy2(OUT/a,OUT/b)
 models=OUT/'models';(models/'模型使用说明.md').write_text('''# 全十炉合并模型：H=0

三个joblib文件分别是累计氧单变量、93维纯光谱、95维光谱加过程量。均在完成十炉留出评估后，用全部13589个标签训练；其训练集输出不可当作新准确率，准确率只引用已保存OOF。

气体列顺序CO2、CO，原模型输出须作max(0,prediction)，单位m³/s，目标是当前接收读数。它不是已独立识别的炉口真实当前状态。

从项目根目录把competition/src/b/full10加入Python模块路径。纯光谱使用refinement_featurebank.external93(prefix)[-1:]，只需当前及过去光谱和波长；95维用features(prefix)['fusion93_process2'][-1:]，额外需要已有时间与累计氧；累计氧输入是当前C/1000。前缀采样间隔0.5s。每个文件中的models列表按CO2、CO各一个回归器，保存的feature_dimension、HGB、training_heats和data_index_sha256可用于检查输入。

只加载本项目自己生成且校验值匹配的模型文件。运行环境应与项目锁定的scikit-learn等版本一致。新仪表校准、流量域或工况下仍需重新验证。
''',encoding='utf8')
 notes=OUT/'使用说明.md';text=notes.read_text(encoding='utf8');text=text.replace('`B_full10_detailed_solution_*.pdf`','`B_完整数据三问详细解答.pdf`');notes.write_text(text,encoding='utf8')
 py=ROOT/'C:/not_a_path' if False else Path('C:/Users/DELL/.codex/skills/math-modeling/references/roles/编程手/scripts/repro_manifest.py')
 manifest=OUT/'复现清单.json'
 command=[sys.executable,'-B','-X','utf8',str(py),'--project-root',str(ROOT),'--seed','20261126','--parameters',json.dumps(dict(heats=10,labels=13589,HGB=HGB,quality_masked=13446,horizon_common=12389),ensure_ascii=False),'--command','.venv/Scripts/python.exe -B -X utf8 competition/src/b/full10/reproduce_all.py','--runtime','python','--output',str(manifest)]
 for h in load_heats():command+=['--input',h['path']]
 for p in ['numpy','scipy','pandas','scikit-learn','threadpoolctl','joblib']:command+=['--package',p]
 if manifest.exists():command+=['--overwrite']
 r=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf8');(LOG/'reproduction_manifest_command.log').write_text(r.stdout+r.stderr,encoding='utf8')
 if r.returncode:raise RuntimeError('Installed reproduction utility failed: '+str(r.returncode))
 artifacts=set()
 for folder in [ROOT/'competition/src/b/full10',ROOT/'competition/results/b_full10_20261126/figure_inputs',ROOT/'competition/results/b_full10_20261126/models',ROOT/'competition/figures/b_full10_20261126']:
  artifacts.update(p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
 for p in OUT.iterdir():
  if p.is_file() and (p.suffix in ['.csv','.json','.md'] or p.name in aliases or p.name in aliases.values()) and p.name!='delivery_manifest.json':artifacts.add(p)
 artifacts.update([ROOT/'题目分析报告.md',ROOT/'术语表格.md',ROOT/'competition/src/b/full_data_update.py',ROOT/'competition/src/b/full10_frozen_check.py',ROOT/'competition/src/b/prepare_full10_code.py'])
 artifacts.update(ROOT/'utils'/n for n in ['apply_publication_style.m','export_publication_figure.m','audit_publication_figure.m'])
 artifacts.update(ROOT/f'competition/logs/repro/B10_{p.stem}.json' for p in (ROOT/'competition/figures/b_full10_20261126').glob('*.png'))
 artifacts.update(LOG/p for p in ['input_update_audit.json','model_contract.md','code_adaptation.json','metadata_corrections.json','inherited_gas_independent_artifacts.json','oof_aggregation_checks.json','figure_bindings.json','project_figure_audit.json','render_v4.json','report_build.json','final_models.json','prototype_config.json'])
 artifacts.update(LOG/p for p in ['provenance_delta_closure.json','qa/P2_flow_semantics.json','qa/native_fig_text_check.json'])
 artifacts.add(ROOT/'competition/paper/first_draft_20261126/matlab_figures_v3.log')
 artifacts.add(LOG/'qa/base_preparation_replay.json')
 artifacts.update(p for p in (LOG/'qa/base_preparation_replay/data').iterdir() if p.is_file())
 for name in ['gas_offline_v1','oxygen_replay_v1','onset_local_v1','causal_coarse_v1','featurebank93_v1','fusion_fixed_v1','clock_expanded_v2','common_horizon_v1','common_horizon_v2']:
  artifacts.update(p for p in (LOG/name).iterdir() if p.is_file() and p.suffix in ['.csv','.json','.npz'])
 artifacts.update(p for p in (LOG/'snapshots/full10_execution_v1').iterdir() if p.is_file())
 inputs=[dict(path=h['path'],sha256=h['sha256']) for h in load_heats()]
 inputs.append(dict(path='competition/data/derived/B_2026_updated_20261126/index.json',sha256=digest(ROOT/'competition/data/derived/B_2026_updated_20261126/index.json')))
 pdfs=[]
 for name in aliases.values():
  p=OUT/name
  with fitz.open(p) as d:n=len(d)
  pdfs.append(dict(path=p.relative_to(ROOT).as_posix(),sha256=digest(p),pages=n))
 data=dict(status='FROZEN_PENDING_FINAL_INDEPENDENT_REVIEW',artifacts=[dict(path=p.relative_to(ROOT).as_posix(),sha256=digest(p)) for p in sorted(artifacts)],inputs=inputs,final_pdfs=pdfs,figure_acceptance='PASS_WITH_DOCUMENTED_SVG_TEXT_OUTLINES; upstream strict FAIL retained for9SVGtext-node limitations; nativeFIG source editability and actual visibility independently verified.',runtime_installations_performed=False,full_fit_execution='All recorded individual full-study commands executed successfully; unified replay configuration --check also passed. Do not mistake the latter for a second full refit.',source_sha256=digest(__file__))
 save(OUT/'delivery_manifest.json',data);print(dict(status='FROZEN',artifacts=len(artifacts),inputs=len(inputs),PDF_pages=[x['pages'] for x in pdfs],installed_manifest_exit_code=r.returncode),flush=True)
if __name__=='__main__':main()
