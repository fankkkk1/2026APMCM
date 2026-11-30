"""Create a versioned ten-label adaptation of the reviewed nine-label pipeline.

Only input paths, explicit former-blind exclusions, expected counts, and the
expert budget change. All other numerical methods remain byte-for-byte intact.
"""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[3];SRC=Path(__file__).parent;DEST=SRC/'full10'
LOG=ROOT/'competition/logs/repro/b_full10_20261126'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 DEST.mkdir(exist_ok=True);LOG.mkdir(exist_ok=True)
 files=['feasibility.py','refinement_common.py','refinement_prediction.py','refinement_featurebank.py',
 'refinement_fusion.py','refinement_gas.py','refinement_counter.py','refinement_dynamics.py',
 'refinement_clock.py','transport_clock_study.py','refinement_spectra.py','refinement_saturation_budget.py']
 edits={
 'feasibility.py':[("parents[3]","parents[4]"),("b_preparation_20261126\"","b_full10_20261126\""),("derived/B_2026\"","derived/B_2026_updated_20261126\""),("not a nine-heat final performance estimate","not a whole-study final performance estimate")],
 'refinement_common.py':[("b_refinement_20261126_1011'","b_full10_20261126'"),("        if h['heat']=='6B03205':continue\n",'')],
 'refinement_prediction.py':[("assert '6B03205' not in set(g) and ","assert '6B03205' in set(g) and "),("==11967","==13446"),(" for hh in heats if hh['heat']!='6B03205'"," for hh in heats"),("sorted(h['heat'] for h in heats if h['heat']!='6B03205')","sorted(h['heat'] for h in heats)"),("nine heats reused across studies","ten labeled heats in this update; nine had prior repeated development")],
 'refinement_featurebank.py':[("heats=[h for h in load_heats() if h['heat']!='6B03205']","heats=load_heats()")],
 'refinement_fusion.py':[("heats=[h for h in load_heats() if h['heat']!='6B03205']","heats=load_heats()"),("assert len(training_heats)==8","assert len(training_heats)==9"),("experts_mean19","experts_mean17"),("rounds=19 if","rounds=17 if")],
 'refinement_gas.py':[("        if h['heat']=='6B03205':continue\n",''),
  ('from refinement_counter import gap','from refinement_counter import gap\nfrom gas_quality import clean_gas'),
  ('hidden=gap(n,fraction);keep=~hidden','hidden=gap(n,fraction);keep=~hidden\n                y_kept,_,_=clean_gas(t[keep],y[keep])'),
  ('s=make_smoothing_spline(t[keep],y[keep])\n                notes.extend','s=make_smoothing_spline(t[keep],y_kept)\n                notes.extend'),
  ("np.interp(t[hidden],t[keep],y[keep])","np.interp(t[hidden],t[keep],y_kept)"),
  ("PchipInterpolator(t[keep],y[keep],extrapolate=False)(t[hidden])","PchipInterpolator(t[keep],y_kept,extrapolate=False)(t[hidden])"),
  ('s=make_smoothing_spline(t,y);g=np.maximum','y_clean,_,_=clean_gas(t,y)\n            s=make_smoothing_spline(t,y_clean);g=np.maximum')],
 'refinement_dynamics.py':[("labeled=[h for h in heats if h['heat']!='6B03205']","labeled=list(heats)"),("len(p)==405","len(p)==450"),("set(x['heat'] for x in heats)-{'6B03205'}","set(x['heat'] for x in heats)"),("        if h['heat']=='6B03205':continue\n",'')],
 'transport_clock_study.py':[("        if heat[\"heat\"]==CONFIG[\"blind_heat\"]:continue\n",''),("nine outer held-out heats","ten outer held-out heats")]
 }
 records=[]
 for name in files:
  before=(SRC/name).read_text(encoding='utf8');after=before;applied=[]
  for old,new in edits.get(name,[]):
   n=after.count(old)
   expected=2 if name=='refinement_fusion.py' and old=='experts_mean19' else 1
   if n!=expected:raise AssertionError(f'{name}: expected {expected} rewrites, found{n}: {old}')
   after=after.replace(old,new);applied.append(dict(old=old,new=new,occurrences=n))
  target=DEST/name
  if target.exists() and target.read_text(encoding='utf8')!=after:
   previous=LOG/'code_adaptation.json'
   old_records=json.loads(previous.read_text(encoding='utf8'))['files'] if previous.exists() else []
   match=[r for r in old_records if r['adapted']==target.relative_to(ROOT).as_posix()]
   if len(match)!=1 or sha(target)!=match[0]['adapted_sha256']:raise FileExistsError('Untracked adaptation drift; do not overwrite '+str(target))
  target.write_text(after,encoding='utf8')
  records.append(dict(original=(SRC/name).relative_to(ROOT).as_posix(),original_sha256=sha(SRC/name),adapted=target.relative_to(ROOT).as_posix(),adapted_sha256=sha(target),edits=applied))
 config=json.loads((ROOT/'competition/logs/repro/b_preparation_20261126/prototype_config.json').read_text(encoding='utf8'))
 config['blind_heat']=None;config['labeled_heats']=10;config['status']='All ten gas labels available; numerical settings inherited unchanged'
 (LOG/'prototype_config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf8')
 (LOG/'code_adaptation.json').write_text(json.dumps(dict(generator_sha256=sha(__file__),files=records),ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps(dict(status='PASS',files=len(records),ten_heat_index='competition/data/derived/B_2026_updated_20261126/index.json'),indent=2))
if __name__=='__main__':main()
