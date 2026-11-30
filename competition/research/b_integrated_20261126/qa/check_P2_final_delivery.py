"""Review frozen final explanation, public reproduction composition and 4-key API."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,sys,subprocess,importlib.util,importlib.metadata,io
import numpy as np
import pandas as pd
import pymupdf as fitz
from PIL import Image,ImageChops
import joblib
from threadpoolctl import threadpool_limits
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];D=R/'competition/research/b_deep5h_20261126';O=Q/'p2_final_v1';O.mkdir(exist_ok=False)
inputs={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bd(p):inputs[str(p.relative_to(R))]=sha(p);return p
def js(p):return json.loads(bd(p).read_text(encoding='utf8'))
def rd(p):return pd.read_csv(bd(p),float_precision='round_trip')
result=js(Q/'P2_result.json');assert result['status']=='PASS_COMPONENT'
for x in result['result_artifacts']+result['source_snapshots']:assert sha(bd(R/x['path']))==x['sha256']
manifest_path=bd(S/'integration_manifest.json');assert sha(manifest_path)=='6df39f3624ef5e8cb7ea169cb21397d74e9d99eea975594bab5dba176b5df7bf'
manifest=js(manifest_path);assert len(manifest['artifacts'])==43
for x in manifest['artifacts']:
 p=(S/x['path']).resolve();assert p.is_relative_to(S.resolve())and sha(bd(p))==x['sha256']and p.stat().st_size==x['bytes']
md=bd(S/'题目分析报告.md');text=md.read_text(encoding='utf8');assert sha(md)=='9241042dc3fc5196641043835b07d33d4f6a0c8390e709417b5acc54ff46d530'
render=js(S/'logs/render_integrated_v3.json')[0];pdf=bd(S/render['output']);assert render['returncode']==0 and not render['stderr']and sha(pdf)==render['output_sha256']and render['source_sha256']==sha(md)
assert sha(bd(S/render['derived']))==render['derived_sha256']
preview=[]
with fitz.open(pdf)as doc:
 assert len(doc)==4
 for p in doc:
  out=O/f'page_{p.number+1:02d}.png';p.get_pixmap(matrix=fitz.Matrix(150/72,150/72),alpha=False).save(out)
  parent=bd(Q/'pdf_integrated_v3'/f'page_{p.number+1:02d}.png')
  with Image.open(out)as a,Image.open(parent)as b:assert a.size==b.size and ImageChops.difference(a,b).getbbox()is None
  assert not p.get_images()and '\ufffd'not in p.get_text();preview.append(dict(page=p.number+1,preview=str(out.relative_to(R)),pixel_identical_to_actually_viewed_preview=True))
# Parse all five native Markdown tables, using verified evidence rather than report code.
tables=[];current=[]
for line in text.splitlines()+['']:
 if line.startswith('|'):current.append([x.strip()for x in line.strip('|').split('|')])
 elif current:tables.append(current);current=[]
assert len(tables)==5 and [x[0]for x in tables[0][2:]]==['Q1','Q2','Q3'];tablechecks=[]
def ck(i,expected):
 assert tables[i][2:]==[[str(v)for v in row]for row in expected],(i,tables[i][2:],expected)
 tablechecks.append(dict(table=i,data_rows=len(expected),status='PASS'))
low=rd(D/'results/phase2_summary_v3/lowrank_macro_metrics.csv');rows=[]
for axis,sizes in [('time',[1,3,11]),('wavelength',[3,9,25])]:
 for n in sizes:rows.append([('时间'+str(n)+'帧')if axis=='time'else('波长'+str(n)+'通道'),*[f"{low.loc[(low.axis==axis)&(low['size']==n)&(low.method==m)&(low.scoring=='all'),'relative_l2'].iloc[0]:.4f}"for m in ['linear','PCHIP','SVD_nested_linear']]])
ck(1,rows)
kon=110.86898797861518;qs=[2.4,3,4,5,6.5,9,12];ck(2,[['表观等待/s',*[f'{kon/q:.1f}'for q in qs]]])
macro=rd(S/'results/summary_v1/primary_metrics.csv');names=[('oxygen','累计供氧1维'),('contrasts6','纯光谱对比6维'),('fusion95','原95维融合'),('C_brightness5','固定5维C+亮度'),('fusion_brightness6','固定6维亮度+C+q10'),('selected_fusion','训练内5/6维选择策略')]
def value(frame,model,gas,col):
 z=frame[(frame.model==model)&(frame.gas==gas)];assert len(z)==1;return float(z[col].iloc[0])
ck(3,[[label,*[f'{value(macro,name,g,"rmse"):.4f}'for g in ['CO2','CO']],*[f'{100*value(macro,name,g,"volume_error"):.2f}'for g in ['CO2','CO']]]for name,label in names])
full=rd(S/'results/full_v1/macro_metrics.csv');full=full[full.evaluation=='full'];rows=[]
for p,label in [('6B_to_6C','6B→6C'),('6C_to_6B','6C→6B')]:
 z=full[full.protocol==p];rows.append([label,*[' / '.join(f'{value(z,name,g,"rmse"):.3f}'for g in ['CO2','CO'])for name in ['oxygen','selected_fusion']]])
ck(4,rows)
# Each numerical conclusion is checked within its own report section.
sections={k:text.split(k,1)[1]for k in ['### 6.1','### 6.2','### 6.3','### 6.4','### 6.5']};prose=[]
def claim(section,values,label):
 st=sections[section].replace('−','-')
 for v in values:assert str(v).replace('−','-')in st,(label,v)
 prose.append(dict(label=label,checked_values=values,status='PASS'))
measure=rd(D/'results/measurement_domain_v1/wavelength_and_cap_audit.csv');cap=int(measure.cap_nodes.sum());broad=int(measure.broad_cap_frames.sum())
assert cap==14805 and broad==25;claim('### 6.1',['14805','12767','25','86.234%'],'Measuredcensoringfacts')
natural=rd(D/'results/phase2_summary_v3/natural_gain_totals.csv');assert natural.loc[natural.method=='M3_gain_T31_W7','repairs'].iloc[0]==53;claim('### 6.1',['53'],'InheritedM3alterations')
corr=rd(S/'results/summary_v1/q2_relationship_ranges.csv')
claim('### 6.2',[f'{float(corr.loc[corr.variable==v,c].iloc[0]):.3f}'for v in ['CO2','CO','G_CO2','G_CO']for c in ['pearson_min','pearson_max']],'InheritedPearsonranges')
tot=rd(S/'results/summary_v1/q2_totals_by_heat.csv');claim('### 6.2',[f'{100*tot.CO_share_of_two_gases.min():.2f}%',f'{100*tot.CO_share_of_two_gases.max():.2f}%'],'Integratedgassharerange')
onset=rd(D/'results/inherited_context_v1/early_flow_origin_sensitivity.csv');onset=onset[onset.origin_s==10]
claim('### 6.2',[f'{onset.loc[onset.model==m,"mae_s"].iloc[0]:.3f}'for m in ['progress','constant']],'FrozenonsetMAE')
clock=rd(D/'results/clock_hgb_full_v1/macro_metrics.csv');clock=clock[clock.evaluation=='full'];claim('### 6.2',[f'{value(clock,m,g,"rmse"):.3f}'for m in ['zero_state686','state686']for g in ['CO2','CO']],'Clockalignmentmacroerrors')
claim('### 6.3',[f'{value(macro,"selected_fusion",g,c):.4f}'for c in ['r2','worst_rmse']for g in ['CO2','CO']],'SelectorR2andworstheat')
changes=[100*(value(macro,'selected_fusion',g,'rmse')/value(macro,'oxygen',g,'rmse')-1)for g in ['CO2','CO']]
claim('### 6.3',[f'{abs(x):.2f}%'for x in changes],'Selectorrelativemacrochanges')
pair=rd(S/'results/summary_v1/paired_oxygen_comparison.csv');z=pair[pair.model=='selected_fusion'];assert list(z.lower_rmse_heats)==[4,6];claim('### 6.3',['4/10','6/10'],'Actualheatwinrates')
final=next(x for x in js(S/'results/full_v1/choices.json')if x['protocol']=='all_ten_for_new_heat');claim('### 6.3',[f'{x["J"]:.6f}'for x in final['trials']],'FinalalltenCVchoice')
claim('### 6.3',[f'{value(macro,"contrasts6",g,"r2"):.4f}'for g in ['CO2','CO']],'PureopticalR2')
claim('### 6.4',[f'{value(full[full.protocol==p],"contrasts6","CO2","r2"):.3f}'for p in ['6B_to_6C','6C_to_6B']],'AdverseopticaldomainR2')
assert '116.930' in text and '115.368'in text and '110.869'in text
for phrase in ['旧版T9','不把固定5维候选的较低分数替代选择策略成绩','不产生新的测试成绩','当前读数','本轮没有新增科学图']:
 assert phrase in text or phrase in (S/'模型与结果使用说明.md').read_text(encoding='utf8'),phrase
# Final inference uses exactly the documented four input arrays; no target labels.
sys.path.insert(0,str(S/'src'));spec=importlib.util.spec_from_file_location('qa_final_inference',S/'src/integrated_q3.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
bundle=joblib.load(S/'results/full_v1/new_heat_models.joblib');inference=[]
with threadpool_limits(limits=4):
 for row in js(R/'competition/data/derived/B_2026_updated_20261126/index.json'):
  with np.load(bd(R/row['path']))as z:h={k:z[k].copy()for k in ['time_s','oxygen_m3','wavelength_nm','intensity']}
  pred=m.predict_heat(h,bundle);assert set(pred)=={'oxygen','contrasts6','C_brightness5'}
  for name,p in pred.items():assert p.shape==(len(h['time_s']),2)and np.isfinite(p).all()and np.all(p>=0)
  for n in [1,21,101]:
   prefix={k:v[:n].copy()if k!='wavelength_nm'else v.copy()for k,v in h.items()};short=m.predict_heat(prefix,bundle)
   for name in pred:assert np.array_equal(pred[name][:n],short[name])
  inference.append(dict(heat=row['heat'],rows=len(h['time_s']),input_keys=sorted(h),prefix_lengths=[1,21,101],max_difference=0))
runtime=js(S/'results/复现清单.json');assert runtime['runtime']['version']==sys.version.split()[0]
for package,version in runtime['runtime']['dependencies'].items():assert importlib.metadata.version(package)==version
for x in runtime['input_files']:
 p=bd(Path(x['path']));assert sha(p)==x['sha256']and p.stat().st_size==x['bytes']
assert len(runtime['input_files'])==10 and runtime['key_parameters']==bundle['parameters']
assert 'reproduce_integration.py --name reproduction_v1'in runtime['reproduce_command']
# The exact two public-wrapper subcommands are independently covered by the fullCLI
# replay and separately reconstructed summary tables. Do not refit them a third time.
author=S/'results/reproduction_author_v1';assert js(author/'run.json')['status']=='complete'
for name in ['predictions.csv','per_heat_metrics.csv','macro_metrics.csv']:
 pd.testing.assert_frame_equal(rd(author/name),rd(S/'results/full_v1'/name),check_exact=True)
assert js(author/'choices.json')==js(S/'results/full_v1/choices.json')
author_summary=S/'results/reproduction_author_v1_summary'
for name in ['all_macro_metrics.csv','primary_metrics.csv','primary_per_heat.csv','paired_oxygen_comparison.csv','selected_inputs.csv','q2_relationship_ranges.csv','q2_totals_by_heat.csv','q2_apparent_delay_scenarios.csv']:
 pd.testing.assert_frame_equal(rd(author_summary/name),rd(S/'results/summary_v1'/name),check_exact=True)
assert js(author_summary/'summary.json')['status']=='PASS_AUTHOR_SUMMARY'
# Actually exercise the public wrapper's non-overwrite path without another model run.
cmd=[sys.executable,'-B','-X','utf8',str(S/'src/reproduce_integration.py'),'--name','full_v1'];reject=subprocess.run(cmd,cwd=R,capture_output=True,text=True,encoding='utf8')
(O/'existing_name_probe.stderr.txt').write_text(reject.stderr,encoding='utf8');assert reject.returncode!=0 and 'FileExistsError'in reject.stderr
for x in manifest['artifacts']:assert sha(S/x['path'])==x['sha256']
assert sha(manifest_path)=='6df39f3624ef5e8cb7ea169cb21397d74e9d99eea975594bab5dba176b5df7bf'
out=dict(status='PASS_FINAL_DELIVERY_CHECKS',created_utc=datetime.now(timezone.utc).isoformat(),manifest_artifacts_checked=43,
 pdf_pages=4,pdf_visual_review='Allfourfinalpagesactuallyviewed;formulas/tables/pathsreadable,nocliporobstruction. Newlyrendered150dpipreviewsarepixel-identical.',
 pdf_previews=preview,table_checks=tablechecks,recommendation_route_table='Manuallyreviewedthreequestioncoverage;correctinherited/newboundaries',
 prose_checks=prose,final_four_key_inference=inference,all_data_models_not_scored_for_training_accuracy=True,
 M1_contract_addendum='PASS: archivedacceptedv7contracthashisretained;finalmethodskeepthesameQ1/Q2/Q3assumptionsandselectionrule,addexactsource-equivalentbrightnessformulaandverifiedresultsonly.',
 reproduction=dict(independent_full_core_actual='full_qc_v1exit0',independent_summary_evidence='Alleightsummarytablesindependentlyrebuiltandcompared',
  public_wrapper='StaticallyreviewedcorrectROOT,newnameguardsandsequentialsamecore+summarysubcommands',author_wrapper_actual_output='Savedfulland8summaryCSVsexactlyequalvalidatedresults;authorreportedactualexit0',
  repeated_full_refit_avoided='Parentrequestedcompositioncheckafteractualindependentfullreplay,so no thirdsuccessfulidenticalfulltrainingrun isclaimed',
  actual_existing_name_probe=dict(command=cmd,exit_code=reject.returncode,safely_rejected=True)),
 runtime_input_hashes=10,runtime_dependencies_checked=6,
 source_snapshots=[dict(path=str(p.relative_to(R)),sha256=sha(bd(p)))for p in [S/'src/integrated_q3.py',S/'src/summarize_integration.py',S/'src/reproduce_integration.py',S/'src/common.py']],
 inputs=[dict(path=k,sha256=v)for k,v in inputs.items()],
 scope='Chineseintegratedtechnicalsolution/frozenauthorartifacts,currentresultsandinference. Noscientificfigurewasnewlydrawn;futureformalEnglishpaper,newM3ten-heat3Dexportsandsubmissionoutsideacceptance.')
(O/'checks.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in out.items()if k not in ['inputs','prose_checks','final_four_key_inference','pdf_previews']},ensure_ascii=False,indent=2))
