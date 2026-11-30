"""Recompute the ten-label experiments into a NEW isolated result directory.

--check validates the data, source rewrites and complete command sequence only;
it explicitly does not refit models. Default executes every listed command.
The checked Q1/counter block results may be regenerated with --include-spectral.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json,sys,subprocess,ast,shutil
from refinement_common import ROOT,LOG,load_heats,save,digest

def main(check=False,include_spectral=False):
 heats=load_heats();assert len(heats)==10 and sum(len(h['time_s']) for h in heats)==13589
 tag='b_full10_replay_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
 target=ROOT/'competition/logs/repro'/tag;source=Path(__file__).parent;clone=source.parent/('source_'+tag)
 entries=[('audit_gas_quality.py',[]),('oxygen_replay.py',['all']),('refinement_gas.py',['evaluate','--output','gas_offline_v1']),('refinement_dynamics.py',['evaluate','--output','onset_local_v1']),
 ('refinement_featurebank.py',['evaluate','--output','featurebank93_v1']),('refinement_clock.py',['evaluate','--output','clock_expanded_v2']),
 ('refinement_prediction.py',['evaluate','--output','causal_coarse_v1','--horizons','0','20']),('refinement_fusion.py',['evaluate','--output','fusion_fixed_v1']),
 ('refinement_prediction.py',['horizon','--output','common_horizon_v1','--source','causal_coarse_v1']),('add_horizon_oxygen.py',['all']),('summarize_outputs.py',[])]
 if include_spectral:entries=[('refinement_spectra.py',['evaluate','--output','spectral_blocks_v2']),('refinement_saturation_budget.py',['evaluate','--output','saturation_budget_v1']),('refinement_counter.py',['evaluate','--output','counter_nested_v1'])]+entries
 forbidden={'reproduce_all.py','prepare_figures.py','build_detailed_report.py','publish_results.py','fit_final_models.py','bind_figures.py','correct_metadata.py','close_figure_records.py','render_report.py','validate_delivery.py','create_manifest.py'}
 sources=[]
 for p in sorted(source.glob('*.py')):
  if p.name in forbidden:continue
  text=p.read_text(encoding='utf8');modified=text
  if p.name in ['feasibility.py','refinement_common.py']:
   if text.count('b_full10_20261126')!=1:raise AssertionError('Unexpected central output path count')
   modified=text.replace('b_full10_20261126',tag)
  ast.parse(modified);sources.append((p,modified))
 for file,args in entries:
  if file not in [p.name for p,_ in sources]:raise FileNotFoundError(file)
 if check:
  print(json.dumps(dict(status='PASS',mode='configuration_and_commands_only',model_refits_performed=False,heats=10,records=13589,steps=len(entries),commands=[[sys.executable,str(clone/file),*args] for file,args in entries]),indent=2));return
 target.mkdir(exist_ok=False);clone.mkdir(exist_ok=False)
 for p,text in sources:(clone/p.name).write_text(text,encoding='utf8')
 shutil.copy2(LOG/'prototype_config.json',target/'prototype_config.json')
 records=[]
 for file,args in entries:
  command=[sys.executable,'-B','-X','utf8',str(clone/file),*args]
  with (target/(file+'.'+str(len(records))+'.log')).open('w',encoding='utf8') as stream:
   r=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
  records.append(dict(command=command,returncode=r.returncode,source_sha256=digest(clone/file)))
  save(target/'execution.json',records)
  if r.returncode:raise RuntimeError('Replay failed; retained exact log and sources: '+str(target))
 print(json.dumps(dict(status='PASS',result_directory=target.relative_to(ROOT).as_posix(),execution_steps=len(records)),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');p.add_argument('--include-spectral',action='store_true');a=p.parse_args();main(a.check,a.include_spectral)
