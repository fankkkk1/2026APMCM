"""Independently compare all final report tables and PDF embedding to saved evidence."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,re,io
import numpy as np
import pandas as pd
import pymupdf as fitz
from PIL import Image,ImageChops
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'final_report_v2';O.mkdir(exist_ok=False)
inputs={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):inputs[str(p.relative_to(R))]=sha(p);return p
def rd(p):return pd.read_csv(bind(p),float_precision='round_trip')
def js(p):return json.loads(bind(p).read_text(encoding='utf8'))
def f(x,n=3):return '—' if pd.isna(x) else f'{x:.{n}f}'
def pair(d,col,n=3):
 assert len(d)==2 and set(d.gas)=={'CO','CO2'}
 return ' / '.join(f(d.loc[d.gas==g,col].iloc[0],n) for g in ['CO2','CO'])
text=bind(S/'五小时深化研究报告.md').read_text(encoding='utf8');T=[];cur=[]
for l in text.splitlines()+['']:
 if l.startswith('|'):cur.append([x.strip() for x in l.strip('|').split('|')])
 elif cur:T.append(cur);cur=[]
assert len(T)==22
checks=[]
def ck(i,rows):
 actual=T[i][2:];expected=[[str(x) for x in r]for r in rows]
 assert actual==expected,(i,actual,expected)
 checks.append(dict(table_index=i,header=T[i][0],rows=len(actual),cells=sum(map(len,actual)),status='PASS'))
summary=S/'results/phase2_summary_v3'
m=rd(S/'results/measurement_domain_v1/wavelength_and_cap_audit.csv')
ck(0,[[int(r.axis_group),f'{r.first_nm:.3f}—{r.last_nm:.3f}',f'{r.step_min_nm:.3f}—{r.step_max_nm:.3f}',f(r.mean_step_nm,6)]for _,r in m.drop_duplicates('axis_group').iterrows()])
ck(1,[[int(r.attachment),int(r.cap_nodes),int(r.broad_cap_frames),f(100*r.broad_share_of_cap_nodes,1),int(r.K_candidate_cap_nodes)]for _,r in m.iterrows()])
ck(2,[['完整H=0','每炉全部记录',13589,13446],['共同H=0/20/60 s','v≥60 s',12389,12246],['时钟对照','全部24候选源历史≥10 s',10785,10642]])
g=rd(summary/'gain_macro.csv');n=rd(summary/'natural_gain_totals.csv');rows=[]
for method,label in [('M0_raw_T9','原T9'),('M1_gain_T9','增益T9'),('M2_gain_T5_W7','增益T5/W7'),('M3_gain_T31_W7','增益T31/W7')]:
 z=n[n.method==method].iloc[0]
 rows.append([label,*[f(g.loc[(g.method==method)&(g['case']==c),'repair_recall'].iloc[0],4)for c in ['L1_M0p25','L1_M4p0','L5_M4p0']],int(z.repairs),int(z.repairs_in_candidate_NaK_bands)])
ck(3,rows)
low=rd(summary/'lowrank_macro_metrics.csv');rows=[]
for axis,sizes in [('time',[1,3,11]),('wavelength',[3,9,25])]:
 for size in sizes:
  row=[('时间/帧'if axis=='time'else'波段/通道')+f' {size}']
  for method in ['linear','PCHIP','SVD_nested_linear']:
   z=low[(low.axis==axis)&(low['size']==size)&(low.method==method)&(low.scoring=='all')].iloc[0];row.append(f'{z.relative_l2:.4f} / {z.rmse:.1f}')
  rows.append(row)
ck(4,rows)
sat=rd(S/'results/inherited_context_v1/saturation_iteration_budget_inherited.csv');sat=sat[sat['case']=='natural']
ck(5,[[r.heat,int(r.budget),f(r.maximum_prediction,1),f(r.max_to_cap,2),'是'if r.converged else'否']for _,r in sat.iterrows()])
c=rd(summary/'physical_curvature_heat_envelope.csv')
ck(6,[[r.heat,f'{r.C_rmse_min:.3f}—{r.C_rmse_max:.3f}',f'{r.qmax_min:.3f}—{r.qmax_max:.3f}']for _,r in c.iterrows()])
gap=rd(summary/'physical_gaps_macro.csv');ck(7,[[r.model,f(r.spacing_s,1),f(r.rmse_m3),f(r.worst_heat_rmse_m3)]for _,r in gap.iterrows()])
tail=rd(S/'results/events_v1/tail_events.csv');ck(8,[[r.heat,f(r.time_s,1),f(r.counter_jump_m3,2),f(r.brightness_ratio_after_before),int(r.post_rows)]for _,r in tail.iterrows()])
a=rd(S/'results/ablation_v1/macro_metrics.csv');masked=a[(a.protocol=='full_H0')&(a.model=='fusion95')]
ck(9,[[label,int(masked.loc[(masked.evaluation==ev)&(masked.gas=='CO2'),'n'].iloc[0]),pair(masked[masked.evaluation==ev],'rmse')]for ev,label in [('full','全记录'),('quality_masked','另屏蔽143行')]])
on=rd(S/'results/inherited_context_v1/early_flow_origin_sensitivity.csv')
ck(10,[[o,*[f(on.loc[(on.origin_s==o)&(on.model==m),'mae_s'].iloc[0])for m in ['constant','progress','offset_progress']]]for o in [5,10,15]])
cm=rd(summary/'clock_macro_metrics.csv');cm=cm[cm.evaluation=='full'];cp=rd(summary/'clock_parent_pls_macro.csv');cp=cp[cp.evaluation=='full']
ck(11,[[label,pair(df[df.model==name],'rmse'),pair(df[df.model==name],'r2')]for df,name,label in [(cp,'zero_clock','PLS8零时钟'),(cp,'selected_clock','PLS8内选时钟'),(cm,'zero_state686','HGB零时钟'),(cm,'state686','HGB内选时钟'),(cm,'oxygen_same_support','同支持累计氧')]])
cc=rd(summary/'clock_responder_comparison.csv')
ck(12,[[r.heat,f(r.HGB_tau0_s,0),f(r.HGB_k_m3,0),int(r.HGB_near_count),f(r.PLS_tau0_s,0),f(r.PLS_k_m3,0)]for _,r in cc.iterrows()])
full=a[(a.protocol=='full_H0')&(a.evaluation=='full')]
names=[('oxygen','累计氧1维'),('process2','累计氧+流率'),('contrasts6','谱带对比6维'),('brightness4','亮度4维'),('shape82','分箱谱形82维'),('optical93','光谱93维'),('fusion95','融合95维')]
ck(13,[[label,*[pair(full[full.model==name],v)for v in ['rmse','r2','volume_error']]]for name,label in names])
tm=rd(S/'results/time_baseline_v1/macro_metrics.csv');tm=tm[tm.evaluation=='full']
ck(14,[[p,label,*[pair(tm[(tm.protocol==p)&(tm.model==name)],v)for v in ['rmse','volume_error']]]for p in ['full_H0','common_H0']for name,label in [('elapsed_time','已过去时间'),('oxygen','累计氧复算'),('oxygen_elapsed_time','累计氧+时间')]])
r=rd(S/'results/residual_v1/macro_metrics.csv');r=r[(r.horizon_s==0)&(r.evaluation=='full')]
ck(15,[[label,*[pair(r[r.model==name],v)for v in ['rmse','r2','volume_error']]]for name,label in [('optical93_matched_base','匹配累计氧基线'),('optical93_nested','光谱残差收缩'),('fusion95_nested','融合残差收缩')]])
rep=rd(summary/'representation_macro.csv');rep=rep[(rep.horizon_s==0)&(rep.evaluation=='full')]
names=[('fixed','base93','原93维'),('fixed','quad93','积分分箱93'),('fixed','edge93','移边界93'),('fixed','uv93','UV扣除93'),('fixed','contrast6','仅对比6维'),('fixed','oxygen','累计氧'),('fixed','base95','原95维融合'),('fixed','C_brightness5','C+亮度5维'),('nested','fusion','内选融合预算')]
ck(16,[[label,*[pair(rep[(rep.kind==kind)&(rep.model==name)],v)for v in ['rmse','volume_error']]]for kind,name,label in names])
dom=rd(S/'results/domains_v1/macro_metrics.csv');dom=dom[(dom.horizon_s==0)&(dom.evaluation=='full')]
ck(17,[[p,m,*[pair(dom[(dom.protocol==p)&(dom.model==m)],v)for v in ['rmse','r2']]]for p in ['6B_to_6C','6C_to_6B']for m in ['oxygen','optical93','fusion95']])
fusion=rd(R/'competition/logs/repro/b_full10_20261126/fusion_fixed_v1/macro_metrics.csv');fusion=fusion[(fusion.budget=='fusion93_process2')&(fusion.evaluation=='full')]
ck(18,[[l,b,pair(fusion[fusion.strategy==n],'rmse')]for n,l,b in [('pooled_rows150','按行合并','1×150'),('pooled_heats150','等炉加权合并','1×150'),('experts_mean150','单炉专家平均','9×150'),('experts_mean17','近总轮数专家平均','9×17')]])
gate=rd(S/'results/gating_v1/macro_metrics.csv');gate=gate[(gate.horizon_s==0)&(gate.evaluation=='full')]
ck(19,[[l,pair(gate[gate.model==n],'rmse')]for n,l in [('fusion95_matched_base','同支持合并95维'),('fusion95_nested','内选专家/合并组合')]])
bl=rd(S/'results/inherited_context_v1/prelabel_all_scores_inherited.csv')
ck(20,[[l,*[pair(bl[bl.candidate_id==n],v)for v in ['rmse','r2','absolute_relative_volume_error']]]for n,l in [('oxygen__full__rows','累计氧'),('optical93__full__rows','93维光谱'),('fusion93_process2__full__rows','95维融合')]])
assert len(T[21][2:])==4 and [x[0]for x in T[21][2:]]==['Q1','Q2','Q3','验证']
checks.append(dict(table_index=21,status='MANUAL_SEMANTIC_REVIEW',rows=4,scope='Recommendations, no empirical result cells'))
th=rd(S/'results/time_baseline_v1/per_heat_metrics.csv');th=th[(th.protocol=='full_H0')&(th.evaluation=='full')]
w=th.pivot(index=['heat','gas'],columns='model',values='rmse').reset_index();wins={g:int(((w.gas==g)&(w.oxygen<w.elapsed_time)).sum())for g in ['CO2','CO']}
assert wins=={'CO2':9,'CO':8} and 'CO₂的9/10炉、CO的8/10炉' in text
raw=[]
for item in js(R/'competition/data/derived/B_2026_updated_20261126/index.json'):
 p=bind(R/item['path']);assert sha(p)==item['sha256']
 with np.load(p) as z:
  t=z['time_s'];C=z['oxygen_m3'];take=t<=10;X=np.column_stack([np.ones(take.sum()),t[take]])
  q=np.linalg.lstsq(X,C[take],rcond=None)[0][1]
  raw.append(dict(heat=item['heat'],q_early=float(q)))
others=[x['q_early']for x in raw if x['heat']!='6C02057'];high=next(x['q_early']for x in raw if x['heat']=='6C02057')
assert f'{min(others):.3f}—{max(others):.3f}' in text and f'{high:.3f}'in text
sup=js(S/'results/clock_hgb_full_v1/support.json')['support'];starts=[x['first_receipt_s']for x in sup]
assert f'{min(starts):.1f}—{max(starts):.1f} s开始'in text
ev=rd(S/'results/inherited_context_v1/replayed_onset_events.csv');ev=ev[(ev.origin_s==10)&(ev.threshold_m3_s==1)]
assert len(ev)==10
# Bind final Markdown, render execution and actual images without reusing author Report.build.
b=js(S/'logs/五小时深化研究报告_data_bindings.json');assert b['report_sha256']==sha(S/'五小时深化研究报告.md')
for x in b['inputs']:assert sha(bind(R/x['path']))==x['sha256']
render=js(S/'logs/render_final_v2.json')[0];pdf=bind(S/render['output']);assert sha(pdf)==render['output_sha256']and render['returncode']==0 and render['source_sha256']==sha(S/'五小时深化研究报告.md')
expected={}
for x in b['figures']:
 p=bind(S/'figures'/(x['id']+'.png'));assert sha(p)==x['output_sha256']
 with Image.open(p)as im:expected[hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()]=x
embedded=[]
with fitz.open(pdf)as doc:
 assert len(doc)==15
 for p in doc:
  for info in p.get_image_info(xrefs=True):
   pix=fitz.Pixmap(doc,info['xref']);key=hashlib.sha256(pix.samples).hexdigest();assert key in expected,(p.number+1,info)
   x=expected[key];width=(info['bbox'][2]-info['bbox'][0])*25.4/72;assert abs(width-160)<.1
   embedded.append(dict(figure_id=x['id'],page=p.number+1,width_mm=width,pixel_identity=True))
assert len(embedded)==13 and {x['figure_id']for x in embedded}=={x['id']for x in b['figures']}
changes=[]
for i in range(1,16):
 p=Q/'report_final_layout_v1'/f'page_{i:02d}.png';q=Q/'report_final_layout_v2'/f'page_{i:02d}.png'
 with Image.open(p)as im1,Image.open(q)as im2:
  same=im1.size==im2.size and ImageChops.difference(im1,im2).getbbox()is None
 changes.append(dict(page=i,pixel_identical_to_viewed_v1=same))
out=dict(status='PASS_NUMERIC_AND_EMBEDDING_MECHANICAL',overall_P2_status='NOT_SIGNED',created_utc=datetime.now(timezone.utc).isoformat(),tables=checks,
 table_count=22,numeric_tables_checked=21,oxygen_vs_time_wins=wins,independent_raw_early_flow=raw,
 clock_start_range_s=[min(starts),max(starts)],embedded_figures=embedded,page_comparison=changes,
 bound=[dict(path=k,sha256=v)for k,v in inputs.items()],visual_acceptance='Separate actual rendered-page viewing required')
(O/'checks.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in out.items()if k!='bound'},ensure_ascii=False,indent=2))
