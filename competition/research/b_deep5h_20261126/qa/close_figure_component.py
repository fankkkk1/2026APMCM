"""Close only the standalone14-figure component after the local legend repair."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;ROOT=S.parents[2];D=Q/'figure_component_v2'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):
 p=Path(p);return dict(path=str(p.relative_to(ROOT)).replace('\\','/'),sha256=sha(p))
priorpath=Q/'P2_figures_standalone_round1.json';prior=json.loads(priorpath.read_text(encoding='utf8'))
hashes=json.loads((D/'input_hashes.json').read_text(encoding='utf8'))
for path,h in hashes.items():assert sha(ROOT/path)==h,('drift',path)
values=json.loads((D/'value_checks.json').read_text(encoding='utf8'));compare=json.loads((D/'reexport_comparison.json').read_text(encoding='utf8'))
assert values['native_data_objects_matched']==146
assert compare['native_changed']==['raw_q1_coherent_change.fig']
assert all(c['equal'] for c in compare['pdf_preview_comparisons']if c['figure']!='raw_q1_coherent_change_pdf150')
oldnative=json.loads((Q/'figure_component_v1/native_objects.json').read_text(encoding='utf8'))
newnative=json.loads((D/'native_objects.json').read_text(encoding='utf8'))
old={r['file']:r for r in oldnative};new={r['file']:r for r in newnative}
for key in old:
 if key!='raw_q1_coherent_change.fig':assert old[key]==new[key]
 else:
  a=dict(old[key]);b=dict(new[key]);a.pop('legends');b.pop('legends');assert a==b
reviews=prior['figure_reviews']
for r in reviews:
 r['final_width_pdf150_review']='PASS'
 if r['figure_id']=='raw_q1_coherent_change':
  r['scientific_scope']='Recorded flare/local-median and UV/NIR context; no clean-truth or identified mechanism. Panelb legend moved to clear south-west region and rechecked in color/grayscale/nativePDF.'
receipt=dict(schema_version=1,record_type='independent_P2_standalone_14figure_component_receipt',status='PASS_COMPONENT',
 overall_P2_status='NOT_SIGNED',reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Thirteen MATLAB data figures plus overallflow standalone science/data/color/grayscale/160mm-target review. Does not accept pendingDclockfigure, finalreport captions/embedding or overallP2.',
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 prior_round=rec(priorpath),bound_input_manifest=rec(D/'input_hashes.json'),bound_files=len(hashes),
 native_objects=rec(D/'native_objects.json'),native_series_checks=rec(D/'value_checks.json'),
 export_metadata=rec(D/'file_metadata.json'),reexport_comparison=rec(D/'reexport_comparison.json'),
 independent_scripts=[rec(Q/n)for n in ['inspect_figure_objects_v2.m','check_figure_files_v2.py','check_figure_values_v2.py']],
 counts=dict(figures=14,native_data_objects_matched=146,raw_profiles_regenerated=20,
  color_exports_viewed=14,grayscale_exports_viewed=14,native_pdf150dpi_previews_viewed=14,
  changed_figure_color_grayscale_pdf_rechecks=3,pixel_identical_other_pdf_previews=13),
 figure_reviews=reviews,
 closed_findings=[dict(from_round='round1',severity='MINOR',figure='raw_q1_coherent_change',panel='b',
  original='North-west legend touches NIR rise near0s',actual_fix='Legend moved to clear south-west region; no data/axes/other panels changed.',
  verification='Changed colorPNG, grayscalePNG and150dpi nativePDF individually viewed. All146dataobjects rechecked; all13other native objects and PDF previews identical.',status='CLOSED')],
 confirmed=['All146actual native data objects match saved/recomputed plotting inputs. Raw flare chosen at6B03270,691s;20uncapped-window profile/count rows independently regenerated from rawdata.',
  'All14colorand14grayscaleexports individually viewed for symbol/line redundancy, readable labels, data coverage, clipping, legends and schematic direction. All14nativePDFs viewed at their160mm-target page dimensions rendered150dpi.',
  'MainPDFtext7.5pt, logarithmicexponents6pt; readable at inspected size. ActualPDFwidth160.161mm is exportpoint rounding, not exactly160.000mm. PNGs1890pxwide support300dpi at160mm.',
  'Curvature peaks labelled native0.5sgrid; parameter envelopes and lowrank points not called confidence intervals. Test-axis jitter labelled hypothetical; optical/fusion normalizers differ explicitly.',
  'Three schematic branches are parallel; Q1offlinecenteredrepairs do not feed causalQ3. Nativeannotationtextnodes14; no unused numericaxes.',
  'Re-exported8phase1figures:13of14total nativeobjectrecordsandrenderedPDFpreviews unchanged; only the intended legend placement differs inrawq1. PNG/PDF bytechanges alone were not mistaken for scientific changes.'],
 metadata_notes=prior['metadata_notes'],
 remaining=['ActualfullDclockfigure','Finalcaption/source/claimrecords','Actualfinalreport/papervisualembedding','OverallP2'])
target=Q/'P2_figures_standalone.json';assert not target.exists();target.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(rec(target)),flush=True)
