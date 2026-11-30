"""Read-only comparison of the report's nineteen numeric tables with evidence."""
from pathlib import Path
import json,re,hashlib,datetime
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[5];R=ROOT/'competition/logs/repro/b_full10_20261126';Q=R/'qa'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=ROOT/'题目分析报告.md';before=sha(report);lines=report.read_text(encoding='utf8').splitlines();tables=[]
for i,line in enumerate(lines):
 if line.startswith('|') and (i==0 or not lines[i-1].startswith('|')):
  end=i+2
  while end<len(lines) and lines[end].startswith('|'):end+=1
  tables.append(dict(line=i+1,header=line,rows=[[x.strip() for x in s.strip('|').split('|')] for s in lines[i+2:end]]))
assert len(tables)==19
checks=0
def num(cell,value,digits=3):
 global checks
 assert abs(float(cell)-float(value))<=.5*10**(-digits)+1e-10,(cell,value,digits)
 checks+=1
def pair(cell,d,col,digits=3):
 vals=cell.split(' / ');assert len(vals)==2 and len(d)==2
 for text,gas in zip(vals,['CO2','CO']):num(text,d.loc[d.gas==gas,col].iloc[0],digits)
def data(path):return pd.read_csv(R/path)
q1=pd.read_csv(ROOT/'competition/paper/first_draft_20261126/figure_inputs/heat_summary.csv')
for row in tables[0]['rows']:
 a,h=row[0].split('/');s=q1[q1.heat==h].iloc[0];num(a,s.attachment,0)
 for x,v,n in zip(row[1:],[s.rows,s.end_s,s.flagged,s.capped],[0,1,0,0]):num(x,v,n)
sp=pd.read_csv(ROOT/'competition/logs/repro/b_refinement_20261126_1011/spectral_blocks_v2/macro_metrics.csv')
for axis,method,rl,rmse in tables[1]['rows']:
 s=sp[(sp.protocol=='original_protocol')&(sp.scored=='all_observed')&(sp.axis==axis)&(sp.method==method)];assert len(s)==1;num(rl,s.relative_l2.iloc[0],5);num(rmse,s.rmse.iloc[0],2)
ox=data('oxygen_replay_v1/diagnostics.csv')
for row in tables[2]['rows']:
 s=ox[ox.heat==row[0]].iloc[0]
 for x,v,n in zip(row[1:],[s.q_mean_m3_s,s.cumulative_fit_rmse_m3,s.irls_iterations,s.min_dense_flow],[3,3,0,4]):num(x,v,n)
gm=data('gas_offline_v1/macro_metrics.csv')
for gas,model,rmse,mae in tables[3]['rows']:
 s=gm[(gm.gas==gas)&(gm.model==model)].iloc[0];num(rmse,s.rmse,5);num(mae,s.mae,5)
gs=data('gas_offline_v1/offline_signals.csv');idx=json.loads((ROOT/'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'));heats={i['heat']:dict(np.load(ROOT/i['path'])) for i in idx}
for row in tables[4]['rows']:
 h=row[0];s=gs[gs.heat==h].iloc[-1];v=heats[h];num(row[1],v['time_s'][-1],1);num(row[2],v['oxygen_m3'][-1]-v['oxygen_m3'][0],2);num(row[3],s.G_co2_m3,2);num(row[4],s.G_co_m3,2);num(row[5],100*s.G_co_m3/(s.G_co_m3+s.G_co2_m3),2)
for row in tables[5]['rows']:
 s=gs[gs.heat==row[0]]
 for cell,col in zip(row[1:],['co2_fit','co_fit','G_co2_m3','G_co_m3']):num(cell,np.corrcoef(s.C_m3,s[col])[0,1])
on=data('onset_local_v1/onset_macro.csv');on=on[on.origin_s==10]
for row in tables[6]['rows']:
 for cell,model in zip(row[1:],['constant','progress','offset_progress']):num(cell,on[(on.threshold_m3_s==float(row[0]))&(on.model==model)].mae_s.iloc[0])
op=data('onset_local_v1/onset_predictions.csv');op=op[(op.origin_s==10)&(op.threshold_m3_s==1)&(op.model=='progress')]
for row in tables[7]['rows']:
 s=op[op.heat==row[0]].iloc[0]
 for cell,col,n in zip(row[1:],['early_q_m3_s','truth_s','prediction_s','error_s'],[3,1,3,3]):num(cell,s[col],n)
ks={}
for th in [.5,1,2,3]:
 xx=[];yy=[]
 for v in heats.values():
  t=v['time_s'][:21];c=v['oxygen_m3'][:21];q=np.sum((t-t.mean())*(c-c.mean()))/np.sum((t-t.mean())**2);xx.append(1/q);yy.append(v['time_s'][np.flatnonzero(v['co2_m3_s']>=th)[0]])
 x=np.array(xx);ks[th]=float(x@yy/(x@x))
for q,mid,ran in tables[8]['rows']:
 q=float(q);num(mid,ks[1]/q,1);lo,hi=ran.split('—');num(lo,min(ks.values())/q,1);num(hi,max(ks.values())/q,1)
cc=json.loads((R/'clock_expanded_v2/choices.json').read_text(encoding='utf8'))
for h,tau,k,near in tables[9]['rows']:
 c=next(c for c in cc if c['heat']==h);num(tau,c['selected']['tau0_s'],1);num(k,c['selected']['k_m3'],1);num(near,len(c['near_optimal']),0)
coarse=data('causal_coarse_v1/macro_metrics.csv');fixed=data('featurebank93_v1/macro_metrics.csv');fuse=data('fusion_fixed_v1/macro_metrics.csv')
base=coarse[(coarse.study=='main_full_support')&(coarse.family=='HGB')&(coarse.horizon_s==0)&(coarse.evaluation=='full')]
fix=fixed[(fixed.study=='fixed_featurebank93')&(fixed.evaluation=='full')]
spec=[(base,'oxygen',1),(fix,'process2',2),(base,'process',16),(base,'optical',54),(fix,'optical93',93),(base,'fusion',70),(fix,'fusion93_process2',95),(fix,'fusion93_process16',109)]
for row,(d,budget,dimension) in zip(tables[10]['rows'],spec):
 d=d[d.budget==budget];num(row[1],dimension,0)
 for cell,col in zip(row[2:],['rmse','r2','absolute_relative_volume_error']):pair(cell,d,col)
for budget,rmse,r2 in tables[11]['rows']:
 d=coarse[(coarse.study=='main_full_support')&(coarse.family=='PLS')&(coarse.horizon_s==0)&(coarse.evaluation=='full')&(coarse.budget==budget)];pair(rmse,d,'rmse');pair(r2,d,'r2')
pc=data('fusion_fixed_v1/pooled_point_metrics.csv');pf=data('featurebank93_v1/pooled_point_metrics.csv')
for row in tables[12]['rows']:
 name=row[0]
 d=pc[(pc.budget=='oxygen')&(pc.strategy=='pooled_rows150')&(pc.evaluation=='full')] if name=='C-only' else pf[(pf.study=='fixed_featurebank93')&(pf.budget=={'optical93':'optical93','fusion95':'fusion93_process2'}[name])&(pf.evaluation=='full')]
 pair(row[1],d,'rmse');pair(row[2],d,'r2')
phc=data('fusion_fixed_v1/per_heat_metrics.csv');phc=phc[(phc.budget=='oxygen')&(phc.strategy=='pooled_rows150')&(phc.evaluation=='full')]
phf=data('featurebank93_v1/per_heat_metrics.csv');phf=phf[(phf.study=='fixed_featurebank93')&(phf.evaluation=='full')]
for table,gas in [(13,'CO2'),(14,'CO')]:
 for row in tables[table]['rows']:
  for cell,d,budget in zip(row[1:],[phc,phf,phf],['oxygen','optical93','fusion93_process2']):
   z=d[(d.heat==row[0])&(d.gas==gas)&(d.budget==budget)];assert len(z)==1;a,b=cell.split(' / ');num(a,z.rmse.iloc[0]);num(b,z.r2.iloc[0])
for strategy,rounds,rmse,ve in tables[15]['rows']:
 assert rounds=={'pooled_rows150':'1×150','pooled_heats150':'1×150','experts_mean150':'9×150','experts_mean17':'9×17'}[strategy]
 d=fuse[(fuse.budget=='fusion93_process2')&(fuse.strategy==strategy)&(fuse.evaluation=='full')];pair(rmse,d,'rmse');pair(ve,d,'absolute_relative_volume_error')
for train,evaluation,n,rmse,r2 in tables[16]['rows']:
 study='fixed_featurebank93' if train=='full' else 'fixed_featurebank93_masked_training';d=fixed[(fixed.study==study)&(fixed.budget=='fusion93_process2')&(fixed.evaluation==evaluation)];num(n,d.n.iloc[0],0);pair(rmse,d,'rmse');pair(r2,d,'r2')
hor=data('common_horizon_v2/macro_metrics.csv');hor=hor[hor.evaluation=='full']
for row in tables[17]['rows']:
 for cell,budget in zip(row[1:],['oxygen','optical','fusion']):pair(cell,hor[(hor.horizon_s==float(row[0]))&(hor.budget==budget)],'rmse')
frozen=data('frozen_prelabel_scores.csv')
for row in tables[18]['rows']:
 cid={'累计氧':'oxygen__full__rows','93维光谱':'optical93__full__rows','95维融合':'fusion93_process2__full__rows'}[row[0]];d=frozen[frozen.candidate_id==cid]
 for cell,col in zip(row[1:],['rmse','r2','absolute_relative_volume_error']):pair(cell,d,col)
assert sha(report)==before
out=dict(status='PASS',checked_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),report_sha256=before,script_sha256=sha(__file__),tables=len(tables),data_rows=sum(len(t['rows']) for t in tables),numeric_cells_or_pair_components=checks,table_locations=[dict(line=t['line'],header=t['header'],rows=len(t['rows'])) for t in tables],scope='All19displayednumerictables checked against precise sourcepolicies; Pearson/scenario tables directly recomputed. Savedsourceoutputs separately independently replayed in P2_numeric_replay. This does not grant finalfigure/PDFacceptance.')
(Q/'P2_report_tables.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(out,ensure_ascii=False,indent=2))
