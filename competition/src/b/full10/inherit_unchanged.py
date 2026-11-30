"""Bind unchanged Q1 calculations to the updated all-label data version."""
from pathlib import Path
import json
import numpy as np
from refinement_common import ROOT,LOG,load_heats,save,digest
def main():
 old=json.loads((ROOT/'competition/data/derived/B_2026/index.json').read_text());checks=[]
 for h in load_heats():
  original=next(x for x in old if x['heat']==h['heat'])
  with np.load(ROOT/original['path']) as z:
   for field in ['sequence','time_s','wavelength_nm','intensity','oxygen_m3']:
    if not np.array_equal(h[field],z[field]):raise AssertionError(f'Changed inherited-input field: {h["heat"]}:{field}')
  checks.append(dict(heat=h['heat'],fields_equal=['sequence','time_s','wavelength_nm','intensity','oxygen_m3'],current_npz=h['path'],current_sha256=h['sha256'],prior_npz=original['path'],prior_sha256=original['sha256']))
 inherited=[]
 roots=[ROOT/'competition/logs/repro/b_refinement_20261126_1011/spectral_blocks_v2',ROOT/'competition/logs/repro/b_refinement_20261126_1011/saturation_budget_v1',ROOT/'competition/logs/repro/b_refinement_20261126_1011/counter_nested_v1',ROOT/'competition/paper/first_draft_20261126/figure_inputs']
 for folder in roots:
  for p in folder.iterdir():
   if p.is_file():inherited.append(dict(path=p.relative_to(ROOT).as_posix(),sha256=digest(p)))
 save(LOG/'inherited_gas_independent_artifacts.json',dict(status='PASS',input_checks=checks,artifacts=inherited,
  rule='Only gas-independent calculations with identical used fields. No inherited gas fit, gas aggregate, prediction model or ten-heat score.',
  independent_Q1_repair_receipt='competition/paper/first_draft_20261126/qa/P1_figure_data.json',script_sha256=digest(__file__)))
 print(dict(status='PASS',heats=len(checks),fields_per_heat=5,inherited_artifacts=len(inherited)),flush=True)
if __name__=='__main__':main()
