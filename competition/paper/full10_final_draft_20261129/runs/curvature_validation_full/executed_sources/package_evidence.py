"""Bind the final research addendum and MATLAB figures without touching V1.

This packages saved evidence. It does not fit a model or confer acceptance.
Review states come from independently written receipts, never inferred from
file existence or an automated figure precheck.
"""
import argparse
import copy
import csv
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


def variable_contract(path, identity):
    if path.suffix==".md":return dict(variables="Methodological contract, no numerical data array")
    if path.suffix==".mat":
        from scipy.io import whosmat
        return dict(array_shapes={name:list(shape) for name,shape,_ in whosmat(path)},
            units={"flare_w,na_w,k_w":"nm", "flare_relative_t":"s",
                "flare_event,flare_reference":"Recorded uncalibrated intensity",
                "flare_uv,flare_nir":"Band intensity divided by its local-window median",
                "na_B,na_C,k_B,k_C,na_profiles,k_profiles":"Normalized profile ratios"},
            ordering="Variable names and explicit shape retained; wavelength is the profile axis; profile columns follow the ten-heat input ordering")
    with path.open(encoding="utf-8-sig",newline="") as stream:columns=next(csv.reader(stream))
    units={}
    raw_intensity=identity.startswith(("process_q1","result_q1"))
    for name in columns:
        if name in ["rmse","mae","worst_rmse","rmse_recovery","rmse_unprocessed"]:
            unit="Recorded intensity" if raw_intensity else "m3/s, problem-defined gas units"
        elif name.endswith("_rmse") or name in ["baseline_rmse","residual_rmse","delta_rmse","aligned_rmse","zero_rmse"]:
            unit="m3/s, problem-defined gas units"
        elif name in ["q_min","q_max","q_p99","q_fit","q_m3_s","q_total_variation",
                      "co2_m3_s","co_m3_s","co2_raw","co_raw","co2_fit","co_fit"]:
            unit="m3/s"
        elif name in ["C_raw","C_fit"] or name.endswith("_m3"):
            unit="m3"
        elif name.endswith("_s") or name in ["spacing_s","time_s"]:unit="s"
        elif name=="delta_nm":unit="nm"
        elif name in ["rmse_nominal"]:unit="m3/s, problem-defined gas units"
        elif name in ["r2","relative_l2","volume_error","volume_error_nominal","relative_rmse_change",
            "repair_recall","incremental_recall","raw_threshold_recall","recovery_rmse_ratio",
            "loss","relative_excess_loss","eta","roughness_dimensionless","projected_gradient_max",
            "cap_fraction","spacing_factor","penalty_factor"]:
            unit="Dimensionless under the saved formula/scaling"
        elif name in ["quality_keep","maximum_grid_boundary"]:unit="Boolean flag"
        elif name in ["kept_frames","excluded_capped_frames"]:unit="Frame count; not independent-heat replicates"
        elif name in ["heat","gas","model","method","protocol","evaluation","axis","scoring","case","study","kind","variant","status","band","normalization"]:
            unit="Categorical identifier; not a numerical covariate by itself"
        elif name in ["n","heats","near_optimal_count","off_injection_new_repairs","iterations"]:unit="Count"
        elif name=="size":unit="Frames for time gaps, channels for wavelength gaps; see axis column"
        elif name=="brightness":unit="Mean recorded intensity over the source-defined band"
        else:unit="Metadata, key, count or explicitly scaled quantity; exact definition retained in preparation/plotting source"
        units[name]=unit
    return dict(column_order=columns,units=units,ordering="CSV row order preserved; MATLAB explicitly groups/sorts as recorded in its bound source")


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
            variables_and_units=variable_contract(p,identity))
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
        if identity=="result_q2_clock_profiles":
            terminal_receipt=STAGE/"logs/repro/matlab_clock_execution.json"
            record["plotting"]["console_log"]=binding(log)
            record["plotting"]["run_record"]=binding(terminal_receipt)
            record["transformations"][-1]["run_record"]=binding(terminal_receipt)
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
        def passed(field):
            return any(str(row["review"].get(field,"")).startswith("PASS") for row in matched)
        export_receipt=STAGE/"logs/repro/export_warning_resolution.json"
        export_result=json.loads(export_receipt.read_text(encoding="utf8"))
        if export_result["status"]!="PASS_EXPORT_CHECKS":raise AssertionError("Export checks incomplete")
        record["reviews"] = dict(
            data_consistency="PASS_COMPONENT" if passed("data_consistency") else "pending_independent_receipt",
            automated_precheck="PASS_EXPORT_CHECKS; separate from scientific/visual acceptance",
            automated_precheck_record=binding(export_receipt),
            final_size_visual="PASS_COMPONENT" if all(passed(f) for f in ["standalone_color","standalone_grayscale","final_width_pdf150_review"]) else "pending_independent_receipt",
            schematic_semantics="PASS_COMPONENT; independently reviewed parallel method branches" if identity=="flow_overall_model" and passed("data_consistency") else "not_applicable" if identity!="flow_overall_model" else "pending_independent_receipt",
            manuscript_embedding=("PASS_RESEARCH_REPORT" if passed("manuscript_embedding") else "pending_independent_receipt") if emb else "NOT_EMBEDDED_BY_DESIGN",
            caption_claim_alignment="PASS_RESEARCH_REPORT" if passed("final_caption_claim_alignment") else "candidate_contract_only" if not emb else "pending_independent_receipt",
            records=matched)
        record["scope_exclusions"]=["Future submission-manuscript embedding is outside the research addendum acceptance"]
        record["unresolved_issues"]=[k for k,v in record["reviews"].items() if v=="pending_independent_receipt"]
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
    # Bind current QA receipts/logs as well as author artifacts. A later audit
    # writes a new timestamped QA directory, without mutating this freeze.
    for p in sorted(STAGE.rglob("*")):
        if p.is_file() and p!=path and "__pycache__" not in p.parts:
            b=binding(p)
            b["path"]=str(p.relative_to(STAGE))
            artifacts.append(b)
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


def clock_execution_receipt():
    """Record the actual observed session48599 completion; never rerun MATLAB."""
    template=ROOT/"competition/logs/repro/run.template.json"
    result=json.loads(template.read_text(encoding="utf8"))
    root=str(ROOT).replace("\\","/")
    stage=str(STAGE).replace("\\","/")
    code=f"addpath('{stage}/src');plot_phase2('{root}','{stage}','clock');"
    command=f'''& 'E:/Program Files/MATLAB/R2026b/bin/matlab.exe' -batch "{code}" -logfile 'competition/research/b_deep5h_20261126/logs/matlab_clock_final_v1.log' '''.strip()
    inputs=[STAGE/"src/plot_phase2.m",ROOT/"utils/apply_publication_style.m",ROOT/"utils/export_publication_figure.m"]
    inputs += [STAGE/"figure_inputs"/name for name in FIG_INPUTS["result_q2_clock_profiles"]]
    outputs=[STAGE/"figures"/("result_q2_clock_profiles."+s) for s in ["png","svg","pdf","fig"]]
    outputs += [STAGE/"figures/_qa/result_q2_clock_profiles_grayscale.png"]
    logs=[STAGE/"logs/matlab_clock_final_v1.log",STAGE/"logs/matlab_clock_launch_v1.log"]
    result.update(record_type="actual_observed_MATLAB_execution_receipt",run_id="b_deep5h_clock_plot_20261126",
        command=command,seed="Not applicable to deterministic plotting",parameters=dict(mode="clock",width_mm=160,height_mm=155,dpi=300),
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in inputs},
        outputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in outputs},
        observed_terminal_completion=dict(session_id=48599,exit_code=0,
            evidence="Actual terminal tools.write_stdin completion returned exit_code0; this receipt records that observed result without rerunning the export"),
        console_logs=[dict(**binding(p),empty=(p.stat().st_size==0)) for p in logs],
        started_at="Exact process start timestamp was not separately measured",
        elapsed_seconds="Not measured; completion-poll wall time is not substituted for process duration",
        matlab_version="R2026b",execution_environment=binding(ROOT/"setup_validation/environment_paths.json"),
        validation_and_limitations="Actual export command completed successfully; empty logs contain no printed text and are not the exit evidence. Data/color/grayscale/native-PDF and report acceptance are independently bound in QA receipts.",
        recorded_at_utc=datetime.now(timezone.utc).isoformat(),template=binding(template),source_sha256=digest(__file__))
    result.pop("python",None)
    save(STAGE/"logs/repro/matlab_clock_execution.json",result)
    print(dict(status="RECORDED_ACTUAL_COMPLETION",session_id=48599,exit_code=0,new_export_performed=False),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["records", "runtime", "clock-run", "manifest"])
    args = parser.parse_args()
    {"records":figure_records,"runtime":runtime_manifest,"clock-run":clock_execution_receipt,"manifest":manifest}[args.mode]()
