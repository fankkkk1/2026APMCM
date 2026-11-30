"""Check final bilingual result paragraphs, evidence bindings and render sources."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,re
import pandas as pd
import pymupdf as fitz
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'final_notes_v3';O.mkdir(exist_ok=False)
bound={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bd(p):bound[str(p.relative_to(R))]=sha(p);return p
def rd(p):return pd.read_csv(bd(p),float_precision='round_trip')
def js(p):return json.loads(bd(p).read_text(encoding='utf8'))
t=bd(S/'论文修订建议_中英对照.md').read_text(encoding='utf8')
parts={}
for p in t.split('\n## ')[1:]:
 k=p.split('.',1)[0];parts[k]=p
assert set(parts)=={'1','2','3','4','5','6','6a','7','8','9','10','11'}
checks=[]
def check(sec,values,source):
 rendered=[f'{x:.4f}'if n==4 else f'{x:.3f}'for x,n in values]
 for x in rendered:assert x in parts[sec],(sec,x)
 checks.append(dict(section=sec,values=rendered,source=source,status='PASS'))
P=S/'results/phase2_summary_v3'
g=rd(P/'gain_macro.csv');old=g[(g.method=='M0_raw_T9')&(g['case']=='L5_M4p0')].iloc[0];new=g[(g.method=='M3_gain_T31_W7')&(g['case']=='L5_M4p0')].iloc[0]
check('1',[(old.repair_recall,4),(new.repair_recall,4)],'gain_macro.csv')
n=rd(P/'natural_gain_totals.csv');n=n[n.method=='M3_gain_T31_W7'].iloc[0];assert int(n.repairs)==53 and n.cap_changed==0 and '53 of 27,816,683'in parts['1']
l=rd(P/'lowrank_macro_metrics.csv');l=l[(l.axis=='time')&(l['size']==1)&(l.scoring=='all')]
check('2',[(l.loc[l.method==m,'relative_l2'].iloc[0],4)for m in ['PCHIP','linear','SVD_nested_linear']],'lowrank_macro_metrics.csv')
c=rd(P/'physical_curvature_heat_envelope.csv');c=c[c.heat=='6C02057'].iloc[0];check('3',[(c.qmax_min,3),(c.qmax_max,3)],'physical_curvature_heat_envelope.csv')
o=rd(S/'results/inherited_context_v1/early_flow_origin_sensitivity.csv');o=o[o.origin_s==10];check('4',[(o.loc[o.model==m,'mae_s'].iloc[0],3)for m in ['progress','constant']],'early_flow_origin_sensitivity.csv')
clock=rd(P/'clock_macro_metrics.csv');clock=clock[clock.evaluation=='full'];vals=[]
for model in ['state686','zero_state686']:
 for gas in ['CO2','CO']:vals.append((clock.loc[(clock.model==model)&(clock.gas==gas),'rmse'].iloc[0],3))
check('5',vals,'clock_macro_metrics.csv')
ch=rd(P/'clock_responder_comparison.csv');assert (ch.HGB_tau0_s==20).all()and(ch.HGB_k_m3==250).all()and not ch.same_candidate.any()and ch.HGB_near_count.max()==11
a=rd(S/'results/ablation_v1/macro_metrics.csv');a=a[(a.protocol=='full_H0')&(a.evaluation=='full')]
check('6',[(a.loc[(a.model==m)&(a.gas==g),'rmse'].iloc[0],3)for m in ['oxygen','optical93','fusion95']for g in ['CO2','CO']],'ablation_v1 macro_metrics.csv')
tm=rd(S/'results/time_baseline_v1/macro_metrics.csv');tm=tm[(tm.protocol=='full_H0')&(tm.evaluation=='full')]
check('6a',[(tm.loc[(tm.model==m)&(tm.gas==g),'rmse'].iloc[0],3)for m in ['elapsed_time','oxygen','oxygen_elapsed_time']for g in ['CO2','CO']],'time_baseline_v1 macro_metrics.csv')
r=rd(S/'results/residual_v1/macro_metrics.csv');r=r[(r.horizon_s==0)&(r.evaluation=='full')]
check('7',[(r.loc[(r.model==m)&(r.gas==g),'rmse'].iloc[0],3)for m in ['optical93_matched_base','optical93_nested']for g in ['CO2','CO']],'residual_v1 macro_metrics.csv')
rep=rd(P/'representation_macro.csv');rep=rep[(rep.horizon_s==0)&(rep.evaluation=='full')]
check('8',[(rep.loc[(rep.kind==k)&(rep.model==m)&(rep.gas==g),'rmse'].iloc[0],3)for k,m in [('nested','fusion'),('fixed','oxygen')]for g in ['CO2','CO']],'representation_macro.csv')
d=rd(S/'results/domains_v1/macro_metrics.csv');d=d[(d.protocol=='6C_to_6B')&(d.horizon_s==0)&(d.evaluation=='full')]
check('9',[(d.loc[(d.model==m)&(d.gas==g),'rmse'].iloc[0],3)for m in ['optical93','oxygen']for g in ['CO2','CO']],'domains_v1 macro_metrics.csv')
b=rd(S/'results/inherited_context_v1/prelabel_all_scores_inherited.csv')
check('10',[(b.loc[(b.candidate_id==m)&(b.gas==g),'rmse'].iloc[0],3)for m in ['fusion93_process2__full__rows','oxygen__full__rows']for g in ['CO2','CO']],'prelabel_all_scores_inherited.csv')
assert b.candidate_id.nunique()==10 and len(b)==20 and '1,479'in parts['10']
binding=js(S/'logs/论文修订建议_中英对照_data_bindings.json');assert binding['output_sha256']==sha(S/'论文修订建议_中英对照.md')
for x in binding['evidence']:assert sha(bd(R/x['path']))==x['sha256']
render=js(S/'logs/render_final_notes_v3.json')[0];pdf=bd(S/render['output']);assert render['returncode']==0 and sha(pdf)==render['output_sha256'] and render['source_sha256']==sha(S/'论文修订建议_中英对照.md')
pages=[]
with fitz.open(pdf)as doc:
 assert len(doc)==3
 for p in doc:
  out=O/f'page_{p.number+1:02d}.png';p.get_pixmap(matrix=fitz.Matrix(150/72,150/72),alpha=False).save(out)
  txt=p.get_text();assert '\ufffd'not in txt
  pages.append(dict(page=p.number+1,text_characters=len(txt),preview=str(out.relative_to(R))))
record=dict(status='PASS_NUMERIC_AND_RENDER_SOURCE',overall_P2_status='NOT_SIGNED',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 sections=12,numeric_claim_checks=checks,bound=[dict(path=k,sha256=v)for k,v in bound.items()],pages=pages,
 visual_acceptance='Separate actual page viewing required',
 semantic_review=['Optical task retained; oxygen and time controls remain predictive comparisons rather than causal effects.',
 'Nonnegative spline integral is fitted to C; no flow truth or physical confidence interval claimed.',
 'Clock aligned model uses oxygen for alignment; state dimension686, response-specific preference, inner selection and common support explicit.',
 'Nested residual limitations, mixed gas results and adverse transfer results preserved.',
 'Historical prelabel evidence is one heat; new methods developmental. Formal manuscript/submission, human authorship declarations and later embedding outside acceptance.'])
(O/'checks.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in record.items()if k!='bound'},ensure_ascii=False,indent=2))
