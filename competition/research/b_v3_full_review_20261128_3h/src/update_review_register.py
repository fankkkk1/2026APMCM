"""Maintain review judgments, separating defects from optional improvements."""
from pathlib import Path
from datetime import datetime, timezone
import json

HERE=Path(__file__).resolve().parents[1]
path=HERE/'notes/issue_register_draft.json'
register=json.loads(path.read_text(encoding='utf8'))
items={r['id']:r for r in register['items']}
items['R03'].update(proposal='Supply a clear safe execution map and isolated staging/output root in a future authorized revision, preserving the frozen version. Static inspection has confirmed similar fixed writes in q1_boundary_resolution.py and default figure-input preparation; checks/safe_execution_map.json records the actual entry types. No unsafe writer was executed in this review.',
    evidence_files=['checks/safe_execution_map.json','checks/independent_review_pass1.json'])
items['R02'].update(proposal='Explain the design connection: Q1 supports retaining coherent brightness histories; Q2 motivates the available oxygen-progress index; online features are recomputed from raw prefixes. Treat physical-delay identifiability and forecast-lead comparisons as separate questions. Neither nonidentifiability nor weaker aligned 686-input controls proves H=0 globally optimal.')
items['R04'].update(status='confirmed_existing_evidence_reporting_opportunity',severity='IMPROVEMENT',
    evidence='The bound prior run contains equal-heat oxygen/tree/reference/mixture ablations. The current frozen half mixtures and deterministic source-only references now also recover the as-used component outputs algebraically, with mixture identity error at most 3.56e-15. No tree has been refitted.',
    impact='The architecture-matched optical increment is valid, but Table 6 omits the slightly stronger equal-heat oxygen tree and does not show why averaging the two optical/process branches helps.',
    proposal='Use a compact as-used component table. Keep pure-spectrum and adverse controls accessible. Report that the optical half mixture improves macro point RMSE over both component branches, while different volume metrics favor different weights or branches. Preserve the fixed half mixture; do not choose a new weight from the descriptive outer-output grid.',
    evidence_files=['checks/independent_review_pass1.json','checks/branch_recovery_contract.json','checks/recovered_branch_macro.csv','checks/recovered_branch_error_algebra.csv'])
items['R05'].update(status='confirmed_frozen_scoring_sensitivity_available',severity='IMPROVEMENT',
    evidence='Related tails_omitted analysis already existed. New exact rescoring of frozen current predictions omits 23 A5 and 120 A7 target rows, leaving 13,446 frames, with unchanged training, model parameters and prediction values. Independent review reproduced 80 per-heat groups and eight macro groups.',
    impact='A precisely labeled sensitivity table would make the full-data decision easier to assess. This is not evidence that the tails are faulty.',
    proposal='Keep full-support results primary. Add the frozen-scoring-only table in the unlimited appendix and one main-text pointer. State that shortened prefixes, not bridges over removed interior points, define integration and 30 s windows.',
    evidence_files=['checks/frozen_scoring_sensitivity_contract.json','checks/frozen_scoring_sensitivity_macro.csv','checks/independent_review_pass1.json'])
items['R06'].update(status='verified_primary_domain_positioning_opportunity',
    evidence='Two relevant primary full texts are locally readable: Scientific Reports 2023, DOI 10.1038/s41598-023-41751-9 (endpoint temperature/carbon), and Applied Sciences 2026, DOI 10.3390/app16063059 (cumulative decarburization). Crossref bibliographic metadata and publisher-deposited abstracts for two directly related Sage studies were read; their full text remains inaccessible in this pass.',
    impact='A short domain-positioning paragraph could distinguish recorded-gas soft sensing and measurement constraints from endpoint/cumulative-target literature. Literature scores, channel counts, delay values and hardware identities are not transferable to these ten supplied heats.',
    proposal='Replace generic introduction text with a concise sourced positioning paragraph. Use only claims actually read in primary material; do not benchmark across different datasets/targets or present bibliographic access as full-text verification.',
    evidence_files=['sources/primary_literature_registry.json','sources/scirep_2023_primary_text.json'])
items['R07'].update(status='confirmed_existing_final_structure_lead_evidence_reporting_opportunity',
    evidence='The bound q3_process_templates run already evaluates the corresponding optical/process mixture structures at H=0,10,20,30,40,50,60 on 12,389 common receiver targets. Every H refits on that lead-specific cropped support. Current Figure 14 accurately shows different companion controls.',
    impact='The current manuscript does not present the most relevant existing lead study, but it does not falsely label its companion controls. The saved prior lead summaries are rounded and do not establish preserved branch/frame-level forecasts.',
    proposal='Consider replacing Figure 14 with the existing structure-corresponding study after preserving the exact run/protocol/predictions needed for manuscript use. Keep the H=60 CO reversal (optical 7.5746 versus process 7.4701), and do not call this an untouched test or a physical-lag estimate.',
    evidence_files=['checks/existing_component_horizon_study_binding.json','checks/independent_review_pass1.json'])

additional=[
dict(id='R08',status='confirmed_protocol_and_variant_description_opportunity',severity='MINOR',location='Section 3.1 and Figure 3; PDF pages 6–7',
    evidence='Narrow-channel interior perturbations originate at recorded intensities 100–16000; this does not describe separate coherent-band/frame injections. Boundary perturbations use 100<I<15000 and 320 positions re-used at three multipliers, giving 960 node-intervention instances. M0/M1 already include broadband and same-sign-neighbor protection; M0 to M1 also changes raw/log domain, MAD floor and cap statistics along with gain normalization.',
    impact='Explicit support and complete-variant descriptions prevent overgeneralizing recall or uniquely attributing M0/M1 differences to gain. No numerical-score defect or claim of 960 independent heats has been established.',
    proposal='Clarify common protection and simultaneous rule changes, and state narrow-channel/boundary support. A log-only/no-gain control is needed only for a future isolated-gain attribution claim; do not force a new experiment for the current bounded comparison.',
    source_files=['competition/research/b_deep5h_20261126/src/q1_stress.py','competition/research/b_deep5h_20261126/src/q1_gain.py','competition/paper/full10_third_draft_20261128/src/q1_boundary_resolution.py']),
dict(id='R09',status='confirmed_parameter_reporting_opportunity',severity='MINOR',location='Section 4.1 and Appendix B.1',
    evidence='The candidate grid is printed, but the ten delivered knot-spacing/penalty pairs are not presented together. The replay reads the pre-existing selected_parameters.json; its generating selection script is included. The original XLSB parser is also included, so a missing-parser accusation was rejected.',
    impact='The mathematical family is clear; a small selected-settings table and dependency/order map would reduce reproduction guesswork.',
    proposal='Put the ten chosen settings and source receipt path in Appendix B.1; distinguish historical selection from current ten-heat replay. Do not call this proof of a wrong oxygen model.'),
dict(id='R10',status='confirmed_normalized_weight_wording_issue',severity='MINOR',location='Section 5.2; PDF page 19',
    evidence='The sentence says that beyond a source range its endpoint is used and its weight decreases. The unnormalized exp(-D/2) term decreases with its own distance, but its normalized share need not decrease when all source distances change.',
    impact='Formula and implementation are correct; the monotonic-weight wording overstates what softmax normalization guarantees.',
    proposal='State that the oxygen-range penalty component increases with excursion beyond the source range. Optical mismatch and normalized source shares can change differently. Do not interpret a normalized weight or effective source count as a calibrated uncertainty probability.'),
dict(id='R11',status='verified_existing_robust_event_baseline_opportunity',severity='IMPROVEMENT',location='Section 4.4 and Figure 10',
    evidence='The included q2_thresholds source and its hash-bound successful prior log contain a training-median constant baseline. At the main threshold it gives all-ten/ordinary-only MAE 4.850/1.694 s, compared with the reported mean baseline 7.067/1.806 s and inverse-flow model 3.214/3.384 s.',
    impact='The qualitative dependence on the sole high-flow heat remains. The comparison against a robust constant is more informative when MAE is the reported loss.',
    proposal='Add median-baseline results to the appendix or a compact parenthesis, retaining the declared original mean baseline. Do not replace the metric/baseline after seeing adverse results or call the older run independent validation.',
    evidence_files=['competition/research/b_paper_review_20261127/runs/source_checks/q2_thresholds.txt','competition/research/b_paper_review_20261127/runs/source_checks/manifest.json']),
dict(id='R12',status='optional_academic_label_and_space_improvement',severity='OPTIONAL',location='Sections 2.1, 5 and 6; Abstract',
    evidence='Names such as "Original" and "Revised" and the phrase "Attachment 1 now contains" describe development chronology. Current conclusions are scientifically cautious but can foreground the delivered quantities more directly.',
    impact='Architecture-based labels and a bounded Q1 result would make a final contest paper more self-contained without changing scientific meaning.',
    proposal='Prefer names based on inputs, weighting and architecture; replace "now" by a stable description of the supplied revision. Keep necessary scope qualifiers and adverse results. Prioritize substitutions because all non-appendix pages already use the conservative 25-page budget.'),
dict(id='R13',status='new_descriptive_process_stratum_result',severity='IMPROVEMENT',location='Section 5.3 and Discussion',
    evidence='New frozen-output rescoring uses C cutpoints 500/1500/2500 m3. Both gases improve in the two middle strata but have small adverse macro changes below 500 and at/above 2500. For CO at C>=2500, optical/process RMSE is 6.598/6.370 on 3486 frames, with three of ten heats improving. Scoring-only tail omission leaves 5.355/5.261 on 3343 frames, with four of ten improving. The analogous CO2 macro disadvantage is small and not universal across heats.',
    impact='The whole-record advantage is not uniform along process progress. This suggests a more concrete future question than attributing losses to capped frames; the observed cap strata do not show a simple aggregate disadvantage for optical fusion.',
    proposal='Consider a concise conditional-error diagnostic in the appendix and a bounded discussion of high-progress CO errors. Any later progress-dependent weighting or cutoff selection must occur within source-only inner validation. The exploratory cutpoint is not a discovered physical phase boundary, and C>=2500 is not a verified endpoint label. A previously run early-flow support guard also improves point errors only through A5, with slightly worse whole-heat CO volume error; preserve this as an explicitly developmental candidate rather than a generally validated optimum.',
    evidence_files=['checks/optical_quality_stratification_contract.json','checks/phase_alternative_contract.json','checks/phase_paired_sensitivity_macro.csv']),
dict(id='R14',status='confirmed_antecedent_and_table_reference_ambiguities',severity='MINOR',location='Section 4.1 PDF page 12; Conclusions PDF page 24',
    evidence='"Its heat-averaged..." follows the linear-baseline sentence but the 3.545 m3 value belongs to the integrated model. "Their data-processing actions ... Table 10" follows 46 adopted repairs, whereas Table 10 lists the seven retained/vetoed proposals.',
    impact='The numbers and Table 10 are consistent; pronouns obscure which object the sentence describes.',
    proposal='Name the integrated model explicitly and say that Table 10 lists the seven veto decisions and retained records. These are local wording/cross-reference corrections, not new model or score defects.',
    evidence_files=['checks/english_argument_review.json'])
]
for row in additional: items[row['id']]=row
register.update(updated_utc=datetime.now(timezone.utc).isoformat(),
    findings_are_provisional_until_cross_checked=True,
    items=[items[k] for k in sorted(items)],
    withdrawn_hypotheses=[
        'Q3 is unanswered solely because offline centered reconstructions are not online features.',
        'No component or final-structure lead studies have ever been performed.',
        'Expert-average computational source is absent.',
        'Original XLSB parser or numerical prototype configuration is absent.',
        'A projected-gradient diagnostic alone proves oxygen solver failure.',
        'The current frozen outputs were overwritten.',
        'A single stale imported metadata title or unrelated DOI proves a manuscript reference is wrong.'
    ])
path.write_text(json.dumps(register,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(dict(status='UPDATED_REVIEW_ONLY',items=len(register['items']),path=str(path)),ensure_ascii=False))
