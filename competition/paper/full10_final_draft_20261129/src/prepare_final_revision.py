"""Create the final evidence outline without altering the accepted baseline."""
from pathlib import Path
import hashlib
import json
import shutil

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[2]
BASE=ROOT/'competition/paper/full10_sixth_draft_20261128'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,r):Path(p).write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf8')

def main():
    outline=dict(status='PROPOSED_FOR_W1',base=str(BASE.relative_to(ROOT)),
        scientific_contract='Preserve ten-heat main numerical fits, labels, evaluation supports, metrics and adverse results; add source-bound computational audits without treating them as new independent validation.',
        sections=[
            dict(section='Abstract and Introduction',role='Answer all three tasks; distinguish reconstruction, predictive alignment and soft sensing.',evidence=['evidence/paper_numbers.json','results/macro_metrics.csv','results/diagnostics_v4/onset_macro.csv']),
            dict(section='Q1',role='Explain conservative sparse repair and node-preserving native-grid continuous surfaces for all ten heats; unify J/I* and fix orphan line.',evidence=['results/q1_final_node_decisions.csv','results/q1_resolved_seven.csv','V6 MATLAB surfaces and gap validation']),
            dict(section='Q2',role='Integral-consistent oxygen/gas curves, receiver crossing vs flow, alignment diagnostics and physical identifiability boundaries.',evidence=['results/diagnostics_v4/oxygen_settings.csv','results/diagnostics_v4/onset_macro.csv','results/clock_choices.csv']),
            dict(section='Q3',role='Clarify links from Q1/Q2, exact41-bin arithmetic brightness, dimensional EMA and feature scaling; separate training/test row-count symbols.',evidence=['src/replay_leads_v4.py','runs/minimal_initial','results/predictions.csv','results/diagnostics_v4/strata_macro.csv']),
            dict(section='Appendices',role='Retain every ten-heat requested reconstruction and all scientific source/config listings, plus new plotting/reproduction files actually used.',evidence=['evidence/scientific_source_closure.json'])],
        formula_changes=[dict(equation=11,change='Replace 0.5/T by delta_t/T, delta_t=0.5 s; identical numerical alpha.'),
            dict(equation=13,change='Explicit units in1000m3 and10m3/s feature normalizers; identical numerical features.'),
            dict(equation=17,change='Use test-row symbol n_h^test, while training weights use n_h^train; preserve macro averaging.')],
        figures=dict(count=22,candidates=25,backend='MATLAB',width_mm=146,
            policy='Fresh MATLAB label exports where revised; reuse exact native arrays. Copy actual MATLAB PDF Form for suitable2D figures, proportional placement; dense spectral surfaces/heatmaps retain >=400dpi PNG. Word retains native OMML and MATLAB PNGs.',
            vector_checks=['Source PDF and input hashes','Copied Form stream exact content','Actual font files embedded','Proportional mapping','Native Word text/positions outside figure boxes unchanged','Actual final-size visual review']),
        negative_results=['A5 removal reverses onset ranking','CO whole-heat volume9.097vs9.060%','CO H60 optical7.575vsprocess7.470','Adverse low/high counter strata and group transfer','Clock alignment not better than oxygen-only on same support','Only ten reused developmental heats'],
        page_budget=dict(non_appendix_max=25,summary=1,contents=2,body_start=3,appendix='Record actual PDF page'),
        outputs=['Bapmcm26308942.docx','Bapmcm26308942.pdf','build_manifest.json','最终版修改说明.md'],
        timing='Do not claim five-hour completion before2026-11-29T06:34:36Z; record actual completion time and duration.',
        guardrails=['No installation','No unsupported references or results','No simulated signatures/upload/disclosure completion','No blanket all-vector/Nature acceptance claim'])
    save(HERE/'evidence/final_evidence_outline.json',outline)
    for f in ['installation_check.json','environment_check.json']:
        shutil.copy2(ROOT/'setup_validation'/f,HERE/'qa'/f)
    print('Final evidence outline saved for independent W1')

if __name__=='__main__':main()
