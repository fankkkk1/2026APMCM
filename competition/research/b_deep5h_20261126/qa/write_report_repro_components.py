from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):return dict(path=str(p.relative_to(R)),sha256=sha(p))
def js(p):return json.loads(p.read_text(encoding='utf8'))
now=datetime.now(timezone.utc).isoformat()
stand=js(Q/'P2_figures_standalone.json');clock=js(Q/'P2_clock_figure_component.json')
for p,h in js(Q/'figure_component_v2/input_hashes.json').items():assert sha(R/p)==h
for x in js(Q/'clock_figure_v1/data_export_checks.json')['bound']:assert sha(R/x['path'])==x['sha256']
rep=js(Q/'final_report_v2/checks.json');notes=js(Q/'final_notes_v3/checks.json')
for d in [rep,notes]:
 for x in d['bound']:assert sha(R/x['path'])==x['sha256']
embedded={x['figure_id']:x for x in rep['embedded_figures']};reviews=[]
for x in stand['figure_reviews']+clock['figure_reviews']:
 z=dict(x);identity=z['figure_id']
 if identity in embedded:
  z.update(manuscript_embedding='PASS_RESEARCH_REPORT',final_caption_claim_alignment='PASS_RESEARCH_REPORT',
   research_report_page=embedded[identity]['page'],actual_embedded_width_mm=embedded[identity]['width_mm'],
   embedding_review='Actual exported PNG pixels equal PDF image; viewed final-size rendered page, readable and unclipped; caption agrees with statistical scope.')
 else:
  assert identity in ['result_q1_gap_scale','process_q2_regularization']
  z.update(manuscript_embedding='NOT_EMBEDDED_BY_DESIGN',final_caption_claim_alignment='NOT_APPLICABLE_CANDIDATE_CONTRACT_ONLY',
   embedding_review='Retained candidate figure; no manuscript embedding claimed. Standalone scientific contract remains applicable.')
 reviews.append(z)
assert len(reviews)==15 and len(embedded)==13
r=dict(schema_version=1,record_type='independent_P2_final_report_and_embedding_component',status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=now,scope='Final Chinese research addendum v2 and bilingual revision paragraphs v3; not the formal English competition manuscript or submission approval.',
 evidence=[bind(Q/'final_report_v2/checks.json'),bind(Q/'final_notes_v3/checks.json'),bind(Q/'P2_figures_standalone.json'),bind(Q/'P2_clock_figure_component.json'),
  bind(S/'五小时深化研究报告.md'),bind(S/'论文修订建议_中英对照.md'),bind(S/'results/reports/B_deep_research_report_final_v2.pdf'),bind(S/'results/reports/B_manuscript_revision_notes_final_notes_v3.pdf'),bind(S/'logs/五小时深化研究报告_data_bindings.json'),bind(S/'logs/论文修订建议_中英对照_data_bindings.json')],
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 table_checks=dict(all_tables=22,numeric_tables=21,recommendation_tables=1,numeric_cells_including_row_identifiers=sum(x.get('cells',0)for x in rep['tables'])),
 actual_visual_review=dict(report_pages=15,report_v1_all_pages_previously_viewed=True,v2_changed_pages_viewed=[4,7,8],
  v2_other_pages_pixel_identical_to_viewed_v1=[x['page']for x in rep['page_comparison']if x['pixel_identical_to_viewed_v1']],
  revision_notes_v3_all_pages_viewed=[1,2,3],embedded_figures_viewed=13,
  result='No clipping, missing glyph, obstructed data or unreadable label found. Research-report pagination, including page15 reference continuation, accepted.'),
 confirmed=['All21numeric Markdown tables independently compared cell-for-cell to separately validated saved evidence; the recommendations table semantically reviewed.',
  'Twelve bilingual sections reviewed; eleven sections containing numerical result claims independently checked with correct gas order/support. Both render inputs and outputs bound to actual successful exit0 execution.',
  'F oxygen-versus-time heat wins independently recounted9/10and8/10. Early0–10sOLS independently recomputed from ten originalNPZcounters: nineordinary1.999–2.512m3/s andA5=7.198m3/s; high-flow support boundary correctly stated.',
  'Actual13PDFimages are pixel-identical to finalPNGexports and each160.0004mm wide. All15figure states recorded; two retained candidates are not embedded by design.',
  'The positive HGBclock20s/250m3preference is retained, alongside6–11near-optima,0/10PLSagreement and independent-physical-identification boundary. Event/clock targets and q/q^a definitions are separated.',
  'Full/common/clock supports, macro/pooled distinctions, inherited/no-refit context, single historical prelabel heat and developmental reuse are explicit. Unfavorable gases/heats/metrics remain visible.'],
 closed_findings=[dict(item='11-frame gap prose',fix='RelativeL2linearwinner and absoluteRMSESVDwinner stated separately',verified='Final reportv2page4and boundsource'),
  dict(item='Earlyflow extrapolation boundary',fix='Actual nineordinaryrange and lonehighflowheat quantified',verified='IndependentrawNPZOLS and finalreportv2pages7–8')],
 figure_reviews=reviews,limits=['Future English submission-paper captions, layout, page budget, disclosures, signatures and submission status are outside this research addendum acceptance.'])
p=Q/'P2_final_report_component.json';assert not p.exists();p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(bind(p))
entry=js(Q/'reproduce_entry_review_v3/checks.json');audit=js(Q/'evidence_replay_independent_final_v1/checks.json')
assert entry['status']=='PASS_COMPONENT'and audit['status']=='PASS_AUDIT'and not audit['fast']and not audit['allow_pending_clock']
assert sha(S/'src/reproduce_research.py')==entry['source_sha256']==audit['source_sha256']
assert len(audit['studies'])==22 and len(audit['gates'])==11 and sum(x['prediction_rows']for x in audit['prediction_replays'])==4312970
assert audit['frozen_artifact_count']==462 and entry['plan_jobs']==13
repro=dict(schema_version=1,record_type='independent_P2_reproduction_entry_component',status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=now,scope='Clean-process non-executing refit plan, current source-gate fault probes, actual default complete saved-evidence audit and static refit inspection.',
 evidence=[bind(S/'src/reproduce_research.py'),bind(Q/'check_reproduction_entry_v3.py'),bind(Q/'reproduce_entry_review_v3/checks.json'),bind(Q/'evidence_replay_independent_final_v1/checks.json')],
 counts=dict(studies=22,gates=11,planned_numerical_jobs=13,prediction_rows_recomputed=4312970,previous_frozen_artifacts_rehashed=462,explicit_source_schemas_fault_tested=5),
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 actual_checks=['--refit--plan ranexit0 and createdno sibling or model output; includes Ffixedtimebaselinebeforephase2summary.',
  'Digest fault injection for allfive explicit sourcebinding schemas rejected drift, includingnewF source and inheriteddependency; no authorfilemodified.',
  'Current default CLI independently ran22.48sexit0, no pendingclockallowance, nonfast; all22studiescomplete, all11gatesaccepted,4312970savedpredictionrows rescored,462oldartifacts rehashed.',
  'Full refit statically inspected: createsfreshsibling; copies actualcode/contracts/publicsources/gates; inheritedacceptance labelled; Fisorderedbeforefinalsummary; optionalfigures useMATLABonly.'],
 limits=['Default audit is saved-output metric/provenance replay, not estimator refitting or full revalidation of nonpredictionphysics/gain metrics.',
  'The full hours-long--refit/--with-figureschain has not been executed by this QA; model component replays and actual original runs are separately bound.',
  'New research-manifest freeze and packagedfigure-record/runtime integration are reviewed separately; this source audit does not confer submission approval.'])
p=Q/'P2_reproduction_component.json';assert not p.exists();p.write_text(json.dumps(repro,ensure_ascii=False,indent=2),encoding='utf8');print(bind(p))
