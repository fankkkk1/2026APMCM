from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
Q=Path(__file__).resolve().parent;S=Q.parent;R=S.parents[2]
def binding(p):return dict(path=str(p.relative_to(R)),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
review=dict(figure_id='result_q2_clock_profiles',data_consistency='PASS',standalone_color='PASS',standalone_grayscale='PASS',
 final_width_pdf150_review='PASS',actual_pdf_width_mm=160.1611111111111,actual_pdf_height_mm=155.22222222222223,
 actual_pdf_font_sizes_pt=[7.5],manuscript_embedding='PENDING_FINAL_REPORT_COMPONENT',final_caption_claim_alignment='PENDING_FINAL_REPORT_COMPONENT',
 scientific_scope='24-cell fold-normalized excess-loss mean, ten near-optimum counts and twenty same-state paired RMSE changes. Near sets are descriptive, not physical confidence regions; positive unfavorable changes are retained.')
r=dict(schema_version=1,record_type='independent_P2_clock_standalone_component',status='PASS_COMPONENT',overall_P2_status='NOT_SIGNED',
 reviewer_task='/root/b_m1_review',reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
 scope='Standalone actual MATLAB clock-figure values, color, grayscale and final-width PDF150 review; final report embedding is accepted separately.',
 severity_counts=dict(P0=0,P1=0,P2=0),findings=dict(P0=[],P1=[],P2=[]),
 evidence=[binding(Q/'clock_figure_v1/data_export_checks.json'),binding(Q/'clock_figure_v1/native_objects.json'),binding(Q/'clock_figure_v1/native_pdf150.png'),binding(Q/'check_clock_figure.py'),binding(Q/'inspect_clock_figure.m')],
 actual_checks=['Saved .fig read using MATLAB openfig; 24 heatmap values, ten bar values and twenty scatter values independently matched saved CSV inputs.',
 'Color PNG, grayscale PNG and the 150dpi preview of the native 160.161mm PDF were each actually viewed. Text, axes, symbols, heatmap scale, zero reference, negative and positive changes are readable and unclipped.',
 'The 1890 by 1831 PNG and 7.5pt searchable PDF text were measured; actual height155.222mm and width160.161mm reflect export-point rounding.',
 'Circle/square and vertical offsets preserve gas identity in grayscale. Bar axis includes zero. Heatmap has embedded raster cells and is not described as universally vector.'],
 qa_rework=['Initial PowerShell quoting failed to create the QA MATLAB script, and a missing-file MATLAB launch exited1. These were reviewer orchestration errors, affected no author artifact and were followed by the correctly saved script and actual successful MATLAB exit0.'],
 figure_reviews=[review],remaining=['Final report embedding/caption component','Research addendum overall P2'])
p=Q/'P2_clock_figure_component.json';assert not p.exists();p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(binding(p))
