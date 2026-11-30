"""Independently audit actual per-figure/runtime provenance and final acceptance scopes."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,csv,importlib.metadata,sys
import numpy as np
from scipy.io import whosmat
import pymupdf as fitz
from PIL import Image
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2];O=Q/'package_final_v1';O.mkdir(exist_ok=False)
bound={};verified=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):bound[str(p.relative_to(R))if p.is_relative_to(R)else str(p)]=sha(p);return p
def js(p):return json.loads(bind(p).read_text(encoding='utf8'))
def target(value):
 p=Path(value)
 if p.is_absolute():return p
 if (R/p).is_file():return R/p
 if (S/p).is_file():return S/p
 raise AssertionError('Missing bound file: '+value)
def walk(d,trail=''):
 if isinstance(d,dict):
  if 'path'in d and 'sha256'in d:
   p=target(d['path']);assert sha(bind(p))==d['sha256'],(trail,d['path'])
   if 'bytes'in d:assert p.stat().st_size==d['bytes'],(trail,d['path'])
   verified.append((trail,d['path']))
  if 'script'in d and 'script_sha256'in d:
   assert sha(bind(target(d['script'])))==d['script_sha256'],trail
  for k,v in d.items():walk(v,trail+'/'+k)
 elif isinstance(d,list):
  for i,v in enumerate(d):walk(v,trail+'/'+str(i))
idx=js(S/'logs/repro/figure_records_index.json');walk(idx)
template=js(R/'competition/logs/repro/figure.template.json');report=js(S/'logs/五小时深化研究报告_data_bindings.json')
embedded={x['id']:x for x in report['figures']};expected=set(x['figure_id']for x in js(Q/'P2_final_report_component.json')['figure_reviews'])
files=[target(x['path'])for x in idx['figures']];assert len(files)==15 and len(set(files))==15
reviews=[];unit_fallbacks=[]
for p in files:
 d=js(p);identity=d['figure_id'];assert identity in expected
 assert d['record_type']=='figure_record'and d['schema_version']==template['schema_version']==1
 for field in ['question_ids','figure_kind','research_question','supported_claim','panels','sources','transformations','plotting','exports','caption','reviews']:assert d[field],(identity,field)
 walk(d,identity)
 assert d['plotting']['backend']=='MATLAB'and d['plotting']['matlab_version']=='R2026b'
 assert d['plotting']['target_width_mm']==160
 assert [z['panel_id']for z in d['panels']]==list('abcdef'[:len(d['panels'])])
 for src in d['sources']:
  sp=target(src['path']);v=src['variables_and_units']
  if sp.suffix=='.csv':
   with sp.open(encoding='utf-8-sig',newline='')as f:cols=next(csv.reader(f))
   assert v['column_order']==cols and set(v['units'])==set(cols)
   for k,u in v['units'].items():
    if u.startswith('Metadata'):unit_fallbacks.append(dict(figure=identity,column=k))
  elif sp.suffix=='.mat':assert v['array_shapes']=={name:list(shape)for name,shape,_ in whosmat(sp)}
 formats={x['format']:x for x in d['exports']};assert set(formats)=={'svg','png','pdf','fig','grayscale_png'}
 with fitz.open(target(formats['pdf']['path']))as doc:
  assert len(doc)==1;page=doc[0]
  assert abs(page.rect.width*25.4/72-formats['pdf']['width_mm'])<1e-10
  assert abs(page.rect.height*25.4/72-formats['pdf']['height_mm'])<1e-10
  sizes=sorted(set(float(x['size'])for b in page.get_text('dict')['blocks']for l in b.get('lines',[])for x in l['spans']))
  assert sizes==formats['pdf']['actual_font_sizes_pt']and min(sizes)==d['plotting']['minimum_font_size_pt']
 with Image.open(target(formats['png']['path']))as im:
  assert list(im.size)==formats['png']['pixels']and im.width>=1889
  np.testing.assert_allclose(im.info['dpi'],formats['png']['actual_dpi'])
 rev=d['reviews'];assert not d['unresolved_issues']and rev['records']
 for k in ['data_consistency','final_size_visual']:assert rev[k]=='PASS_COMPONENT',(identity,k,rev[k])
 assert 'separate from scientific/visual acceptance'in rev['automated_precheck']
 if identity in embedded:
  assert rev['manuscript_embedding']==rev['caption_claim_alignment']=='PASS_RESEARCH_REPORT'
  assert d['caption']['text']==embedded[identity]['caption']and len(d['manuscript_claims'])==1
  assert d['manuscript_claims'][0]['figure_number']==embedded[identity]['number']
 else:
  assert identity in ['result_q1_gap_scale','process_q2_regularization']
  assert rev['manuscript_embedding']=='NOT_EMBEDDED_BY_DESIGN'and rev['caption_claim_alignment']=='candidate_contract_only'and not d['manuscript_claims']
 assert any('Future submission'in x for x in d['scope_exclusions'])
 for rc in rev['records']:
  receipt=js(target(rc['receipt']['path']));assert receipt['status']in ['PASS','PASS_COMPONENT']
  assert rc['review']in receipt.get('figure_reviews',[])
 reviews.append(dict(figure_id=identity,panels=len(d['panels']),sources=len(d['sources']),review_states={k:rev[k]for k in ['data_consistency','final_size_visual','manuscript_embedding','caption_claim_alignment']}))
assert {x['figure_id']for x in reviews}==expected
assert not unit_fallbacks,unit_fallbacks
run=js(S/'logs/repro/runtime_manifest_execution.json');assert run['returncode']==0 and not run['stderr'];walk(run)
assert 'repro_manifest.py'in run['command'][4]
runtime=js(S/'results/复现清单.json');assert runtime['runtime']['version']==sys.version.split()[0]
for name,version in runtime['runtime']['dependencies'].items():assert importlib.metadata.version(name)==version,(name,version)
for row in runtime['input_files']:
 p=Path(row['path']);assert sha(bind(p))==row['sha256']and p.stat().st_size==row['bytes']
assert len(runtime['input_files'])==16
params=runtime['key_parameters'];assert params['important_supports']==[13589,12389,10785]and params['no_untouched_final_test']and params['no_software_installed']
assert '--refit --with-figures'in runtime['reproduce_command']and 'does not rerun models'in run['limits']
frozen=js(R/'competition/results/b_full10_20261126/delivery_manifest.json')
for row in frozen['artifacts']:assert sha(bind(R/row['path']))==row['sha256']
assert len(frozen['artifacts'])==462
out=dict(status='PASS_PACKAGE_COMPONENT_CHECKS',created_utc=datetime.now(timezone.utc).isoformat(),figure_records=reviews,
 figure_count=15,embedded_count=13,not_embedded_by_design_count=2,nested_hash_references_verified=len(verified),
 runtime_inputs_checked=len(runtime['input_files']),runtime_dependencies_checked=len(runtime['runtime']['dependencies']),
 frozen_previous_artifacts_checked=462,unit_fallbacks=unit_fallbacks,
 bound=[dict(path=k,sha256=v)for k,v in bound.items()],
 limits=['Saved provenance packaging does not itself redraw MATLAB figures, refit estimators, sign future manuscript embedding or confer submission approval.',
 'Research manifest is frozen only after final QA; a separate post-freeze read-only audit must bind its hash and every listed artifact.'])
(O/'checks.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in out.items()if k!='bound'},ensure_ascii=False,indent=2))
