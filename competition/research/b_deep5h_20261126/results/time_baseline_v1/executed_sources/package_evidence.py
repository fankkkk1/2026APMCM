"""Bind the final research addendum and MATLAB figures without touching V1.

This packages saved evidence. It does not fit a model or confer acceptance.
Review states come from independently written receipts, never inferred from
file existence or an automated figure precheck.
"""
import argparse
import copy
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
import pymupdf as fitz
from PIL import Image
from common import ROOT, STAGE, SEED, HGB, digest, save


FIG_INPUTS = {
    "raw_q1_coherent_change": ["phase1_raw_spectra.mat"],
    "raw_q3_band_boundaries": ["phase1_raw_spectra.mat", "peak_profile_counts.csv"],
    "result_q1_gap_scale": ["gap_errors.csv"],
    "raw_q2_tail_events": ["tail_windows.csv"],
    "process_q2_regularization": ["oxygen_parameter_curves.csv", "frozen_continuous_signals.csv"],
    "process_q3_residual_change": ["residual_pairwise.csv"],
    "result_q3_information_blocks": ["ablation_macro.csv"],
    "result_q3_cross_domain": ["domain_macro.csv"],
    "process_q1_gain_stress": ["phase2_gain.csv"],
    "result_q1_lowrank_blocks": ["phase2_lowrank.csv"],
    "result_q2_curvature_limits": ["phase2_curvature.csv"],
    "process_q3_representation_controls": ["phase2_representations.csv"],
    "result_q3_axis_jitter": ["phase2_jitter.csv"],
    "flow_overall_model": [],
    "result_q2_clock_profiles": ["phase2_clock_profiles.csv", "phase2_clock_choices.csv", "phase2_clock_paired.csv"],
}

FIG_SUPPORT = {
    "raw_q1_coherent_change": "One recorded event in heat 6B03270 at 691 s and its saved local time/spectral context; not independent replicates",
    "raw_q3_band_boundaries": "Ten within-heat median profiles, excluding capped frames in the displayed band; group medians over four 6B and six 6C heats; exact frame counts saved",
    "result_q1_gap_scale": "Forty recorded windows and 720 matched outer blocks; windows/locations first averaged within heat, then ten heats equally",
    "raw_q2_tail_events": "Two observed tail transitions, at 376 and 717.5 s; time samples are dependent",
    "process_q2_regularization": "Two displayed heats, nine fixed regularization configurations per heat; deterministic envelope",
    "process_q3_residual_change": "Ten paired heat-level RMSE changes on 12389 common H0 receiver targets",
    "result_q3_information_blocks": "Ten equally weighted heat-level errors on 13589 full H0 receiver targets; each gas normalized to its own oxygen baseline",
    "result_q3_cross_domain": "Four-to-six and six-to-four source/target heats; unequal directions are distinct scenarios, not independent balanced repetitions",
    "process_q1_gain_stress": "Forty recorded windows; six displayed perturbation cases; ratio computed per window before heat/macro averaging; original records are not clean truth",
    "result_q1_lowrank_blocks": "Forty windows and 720 matched outer blocks; fixed and inner-selected ranks retained; ten heat means displayed, no confidence interval",
    "result_q2_curvature_limits": "Two displayed heats each with 24 settings; full experiment has 240 fits over ten heats; q peaks measured on native 0.5 s evaluation grid",
    "process_q3_representation_controls": "Ten-heat macro errors on 12389 common H0 receiver targets; left optical and right oxygen denominators differ explicitly",
    "result_q3_axis_jitter": "Ten outer heats, five hypothetical held-axis shifts per fixed model; training at nominal shift; not a calibration or confidence interval",
    "flow_overall_model": "Actual method and validation branches; no statistical sample or causal physical arrow implied",
    "result_q2_clock_profiles": "Ten outer heats, 24 candidates and three inner training-group folds; 10785 common receiver targets; near-optimum set is descriptive sensitivity",
}


def binding(path):
    path = Path(path)
    return dict(path=str(path.relative_to(ROOT)), sha256=digest(path), bytes=path.stat().st_size)


def figure_records():
    template_path = ROOT / "competition/logs/repro/figure.template.json"
    template = json.loads(template_path.read_text(encoding="utf8"))
    report = STAGE / "logs/五小时深化研究报告_data_bindings.json"
    r = json.loads(report.read_text(encoding="utf8"))
    embedded = {item["id"]: item for item in r["figures"]}
    contracts = {}
    contract_files = [STAGE / "logs/figure_contracts_phase1.json", STAGE / "logs/figure_contracts_phase2_clock.json"]
    for p in contract_files:
        d = json.loads(p.read_text(encoding="utf8"))
        for f in d["figures"]:
            contracts[f["id"]] = (f, p, d)
    receipts = []
    for p in sorted((STAGE / "qa").glob("P2*.json")):
        d = json.loads(p.read_text(encoding="utf8"))
        if d.get("status") in ["PASS", "PASS_COMPONENT"]:
            receipts.append((p, d))
    dest = STAGE / "logs/repro/figures"
    dest.mkdir(parents=True, exist_ok=True)
    records = []
    for identity, names in FIG_INPUTS.items():
        contract, cp, complete_contract = contracts[identity]
        phase1 = cp.name == "figure_contracts_phase1.json"
        script = STAGE / "src" / ("plot_phase1.m" if phase1 else "plot_phase2.m")
        prep = STAGE / "src" / ("prepare_phase1_figures.py" if phase1 else "prepare_phase2_figures.py")
        plot_inputs = [STAGE / "figure_inputs" / name for name in names]
        if not names:
            plot_inputs = [STAGE / "题目分析报告.md", STAGE / "第二批研究合同.md", STAGE / "时钟响应器增量合同.md"]
        record = copy.deepcopy(template)
        record.update(record_type="figure_record", figure_id=identity,
                      question_ids=contract["q"].lower().split(","),
                      figure_kind=contract.get("kind", identity.split("_")[0]),
                      research_question=contract["question"], supported_claim=contract["claim"])
        record["panels"] = [dict(panel_id=chr(97+i), evidence_role=text,
            evidence_description=text, source_ids=[f"input_{j+1}" for j in range(len(plot_inputs))],
            transformation_ids=["saved_data_preparation", "MATLAB_plot"])
            for i, text in enumerate(contract["panels"])]
        record["sources"] = [dict(source_id=f"input_{i+1}", **binding(p),
            source_reference="Saved study input; upstream provenance is bound in the preparation contract and study design/run files",
            variables_and_units={"definition": contract.get("statistical_definition", "Recorded intensity, wavelength nm, time s; exact columns retained in input files and plotting source")})
            for i, p in enumerate(plot_inputs)]
        record["upstream_preparation_contract"] = binding(cp)
        record["upstream_original_sources"] = complete_contract.get("sources", [])
        record["transformations"] = [dict(step_id="saved_data_preparation", script=str(prep.relative_to(ROOT)),
            script_sha256=digest(prep), inputs=names, parameters={"summary": "phase2_summary_v3" if not phase1 else "phase1_summary_v1"},
            random_seed=SEED, run_record=str(cp.relative_to(ROOT)),
            exclusions_and_counts=contract.get("statistical_definition", "See source table, preparation contract and caption")),
            dict(step_id="MATLAB_plot", script=str(script.relative_to(ROOT)), script_sha256=digest(script),
                 inputs=[str(p.relative_to(ROOT)) for p in plot_inputs],
                 parameters={"width_mm": 160, "height_mm": contract["height_mm"], "dpi": 300},
                 random_seed=None, exclusions_and_counts="No additional exclusion beyond the retained plotting code")]
        if identity == "result_q2_clock_profiles":
            log = STAGE / "logs/matlab_clock_final_v1.log"
        elif phase1:
            log = STAGE / "logs/matlab_phase1_final_legendfix.log"
        elif identity == "flow_overall_model":
            log = STAGE / "logs/matlab_phase2_final_controls.log"
        else:
            log = STAGE / "logs/matlab_phase2_final_controls.log"
        record["plotting"] = dict(backend="MATLAB", matlab_version="R2026b", script=str(script.relative_to(ROOT)),
            script_sha256=digest(script), inputs=[binding(p) for p in plot_inputs],
            run_record=binding(log), target_width_mm=160, target_height_mm=contract["height_mm"],
            font_names=["Arial"], planned_font_size_pt=8)
        exports = []
        for suffix in ["svg", "png", "pdf", "fig"]:
            p = STAGE / "figures" / (identity + "." + suffix)
            e = dict(format=suffix, **binding(p))
            if suffix == "png":
                with Image.open(p) as im:
                    e.update(pixels=list(im.size), actual_dpi=list(im.info.get("dpi", ())),
                        target_width_mm=160, target_height_mm=contract["height_mm"])
            if suffix == "pdf":
                with fitz.open(p) as doc:
                    page = doc[0]
                    sizes = [float(s["size"]) for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]]
                    e.update(width_mm=page.rect.width*25.4/72, height_mm=page.rect.height*25.4/72,
                             actual_font_sizes_pt=sorted(set(sizes)))
                    record["plotting"]["minimum_font_size_pt"] = min(sizes) if sizes else None
            exports.append(e)
        gray = STAGE / "figures/_qa" / (identity + "_grayscale.png")
        record["exports"] = exports + [dict(format="grayscale_png", **binding(gray))]
        emb = embedded.get(identity)
        record["caption"] = dict(text=emb["caption"] if emb else contract["claim"],
            uncertainty_definition="No inferential interval claimed; sensitivity/points retain their descriptive definitions",
            sample_size_and_replication_unit=FIG_SUPPORT[identity],
            statistical_method="Defined by saved inputs and MATLAB source; no significance annotation")
        record["manuscript_claims"] = [dict(path="五小时深化研究报告.md", figure_number=emb["number"],
            claim=contract["claim"])] if emb else []
        record["conditions_and_limitations"] = [contract["claim"],
            "Research addendum only; a later competition manuscript must recheck its own embedding and captions."]
        matched = []
        for p, receipt in receipts:
            for check in receipt.get("figure_reviews", []):
                if check.get("figure_id") == identity:
                    matched.append(dict(receipt=binding(p), review=check))
        record["reviews"] = dict(data_consistency="See independently bound receipts",
            automated_precheck="Actual MATLAB exporter precheck; insufficient by itself for scientific acceptance",
            final_size_visual="See independently bound receipts",
            schematic_semantics="See independent overall-flow review" if identity == "flow_overall_model" else "Not applicable",
            manuscript_embedding="See final report acceptance; not claimed for a future submission manuscript",
            records=matched)
        record["unresolved_issues"] = ["Actual submission-manuscript embedding remains outside this research deliverable"]
        target = dest / (identity + ".json")
        save(target, record)
        records.append(binding(target))
    save(STAGE / "logs/repro/figure_records_index.json", dict(record_type="figure_index", template=binding(template_path),
        figures=records, final_report_binding=binding(report),
        note="Status text never substitutes for the underlying actual independent receipt; future manuscript acceptance is separate"))
    print(dict(status="PACKAGED", figure_records=len(records)), flush=True)


def manifest():
    path = STAGE / "research_manifest.json"
    if path.exists():
        raise FileExistsError("Preserve the existing research freeze rather than overwriting it")
    artifacts = []
    for folder in ["src", "results", "figure_inputs", "figures", "sources", "logs/repro"]:
        for p in sorted((STAGE / folder).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                b = binding(p)
                b["path"] = str(p.relative_to(STAGE))
                artifacts.append(b)
    for p in sorted(STAGE.glob("*.md")):
        artifacts.append(dict(path=str(p.relative_to(STAGE)), sha256=digest(p), bytes=p.stat().st_size))
    save(path, dict(schema_version=1, record_type="research_artifact_freeze", created_utc=datetime.now(timezone.utc).isoformat(),
        frozen_previous_manifest=binding(ROOT / "competition/results/b_full10_20261126/delivery_manifest.json"),
        scope="Research artifacts only; old delivery remains authoritative and unchanged; QA receipts bind separate acceptance scopes",
        artifacts=artifacts, artifact_count=len(artifacts), runtime=dict(python=sys.version, platform=platform.platform()),
        verification_command=r'.venv\Scripts\python.exe -B -X utf8 competition/research/b_deep5h_20261126/src/reproduce_research.py',
        full_refit_command=r'.venv\Scripts\python.exe -B -X utf8 competition/research/b_deep5h_20261126/src/reproduce_research.py --refit --with-figures',
        refit_note="Full refit is hours of additional computation in a fresh sibling directory; current audit recomputes saved-prediction metrics, not all estimators."))
    print(dict(status="RESEARCH_FROZEN", artifacts=len(artifacts), manifest_sha256=digest(path)), flush=True)


def runtime_manifest():
    """Invoke the installed skill's actual manifest command, preserving its output."""
    source = Path(r"C:\Users\DELL\.codex\skills\math-modeling\references\roles\编程手\scripts\repro_manifest.py")
    from common import load_heats
    inputs = [ROOT/h["path"] for h in load_heats()]
    inputs += [ROOT/"competition/results/b_full10_20261126/delivery_manifest.json",
               STAGE/"题目分析报告.md", STAGE/"第二批研究合同.md", STAGE/"时钟响应器增量合同.md",
               STAGE/"低秩缺口对照增量合同.md", STAGE/"时间基线补充合同.md"]
    command = (r'.venv\Scripts\python.exe -B -X utf8 '
               r'competition/research/b_deep5h_20261126/src/reproduce_research.py --refit --with-figures')
    params = dict(scope="Ten-heat developmental addendum; frozen prior artifacts preserved",
        main_seed=SEED, fixed_HGB=HGB, full_refit_command=command,
        saved_metric_audit_command=command.replace(" --refit --with-figures", ""),
        refit_scope="Numerical jobs and actual MATLAB figure drawing; new sibling directory; no new independent acceptance implied",
        no_untouched_final_test=True, no_software_installed=True,
        raw_units="Gas m3/s and oxygen m3 as defined in the problem; recorded spectral intensity uncalibrated",
        important_supports=[13589,12389,10785],
        study_designs="Per-study design.json and run.json preserve actual parameters and execution source snapshots",
        calibration_limit="No independent true instantaneous flow, latent saturated peaks or pure-transport ground truth")
    args = [sys.executable, "-B", "-X", "utf8", str(source), "--project-root", str(STAGE),
            "--seed", str(SEED), "--parameters", json.dumps(params, ensure_ascii=False),
            "--command", command]
    for p in inputs:
        args.extend(["--input",str(p)])
    for package in ["numpy","scipy","pandas","scikit-learn","threadpoolctl","PyMuPDF","Pillow"]:
        args.extend(["--package",package])
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf8")
    save(STAGE/"logs/repro/runtime_manifest_execution.json",dict(command=args,returncode=result.returncode,
        stdout=result.stdout,stderr=result.stderr,skill_script=binding(source) if source.is_relative_to(ROOT) else
        dict(path=str(source),sha256=digest(source)),
        limits="Manifest generation only; full refit command is available but this call does not rerun models"))
    if result.returncode:
        raise RuntimeError(result.stdout+result.stderr)
    print(result.stdout,flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["records", "runtime", "manifest"])
    args = parser.parse_args()
    {"records":figure_records,"runtime":runtime_manifest,"manifest":manifest}[args.mode]()
