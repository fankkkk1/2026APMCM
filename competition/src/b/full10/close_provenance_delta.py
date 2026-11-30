"""Close targeted, independently identified figure-provenance omissions.

Does not change data, numerical results, source figures, or rendered reports.
"""
import json
from refinement_common import ROOT, LOG, save, digest


def ref(path):
    p = ROOT / path
    if not p.is_file():
        raise FileNotFoundError(p)
    return {"path": path, "sha256": digest(p)}


def main():
    native = ref("competition/logs/repro/b_full10_20261126/qa/native_fig_text_check.json")
    semantic = ref("competition/logs/repro/b_full10_20261126/qa/P2_flow_semantics.json")
    receipt = json.loads((ROOT / semantic["path"]).read_text(encoding="utf8"))
    if not str(receipt.get("status", "")).startswith("PASS"):
        raise AssertionError("Independent flow semantic acceptance required")
    script = ref("competition/src/b/full10/plot_full10.m")
    contract = ref("competition/logs/repro/b_full10_20261126/model_contract.md")
    log = ref("competition/logs/repro/b_full10_20261126/matlab_final_v2.log")
    updated = []
    for q in (1, 2, 3):
        p = ROOT / f"competition/logs/repro/B10_flow_q{q}_model.json"
        r = json.loads(p.read_text(encoding="utf8"))
        r["transformations"] = [{
            "step_id": "native_drawing",
            "inputs": [contract],
            "script": script["path"],
            "script_sha256": script["sha256"],
            "run_record": log["path"],
            "run_record_sha256": log["sha256"],
            "parameters": {"phase": "final", "question": q, "nodes": 5,
                           "direction": "left to right", "width_mm": 160,
                           "height_mm": 55, "backend": "MATLAB annotations"},
            "random_seed": "Not applicable: deterministic method schematic",
            "exclusions_and_counts": "No observations aggregated or excluded; five method nodes and four sequencing arrows",
            "output_path": f"competition/figures/b_full10_20261126/flow_q{q}_model.fig",
            "output_sha256": digest(ROOT / f"competition/figures/b_full10_20261126/flow_q{q}_model.fig"),
        }]
        r["plotting"].update(font_names=["Arial"], minimum_font_size_pt=8,
                                inputs=[contract], run_record=log["path"],
                                run_record_sha256=log["sha256"])
        r["reviews"]["schematic_semantics"] = "PASS: independent node, sequencing-arrow, method and validation-chain review; see bound receipt. Arrows indicate workflow, not physical causation."
        if q in (1, 2):
            r["conditions_and_limitations"].append("Conceptual method/validation module chain. In gap evaluation held raw values are removed before preprocessing and refitting, as specified in report sections 3.3/4.2; this diagram does not authorize full-data cleaning before scoring hidden blocks.")
        r["reviews"]["records"].extend([
            dict(scope="Native editable annotations and observed font sizes", **native),
            dict(scope="Independent subquestion-flow semantic review", **semantic),
        ])
        save(p, r)
        updated.append(p)

    oldlog = ref("competition/paper/first_draft_20261126/matlab_figures_v3.log")
    inheritance = ref("competition/logs/repro/b_full10_20261126/inherited_gas_independent_artifacts.json")
    source = ref("competition/src/b/full10/prepare_figures.py")
    replay = ref("competition/logs/repro/b_full10_20261126/qa/base_preparation_replay.json")
    replay_script = ref("competition/src/b/full10/replay_figure_preparation.py")
    replay_result = json.loads((ROOT / replay["path"]).read_text(encoding="utf8"))
    if replay_result["status"] != "PASS":
        raise AssertionError("Current preparation replay must pass")
    comparisons = []
    for group in (1, 2):
        p = ROOT / f"competition/logs/repro/B10_result_q1_surfaces_{group}.json"
        r = json.loads(p.read_text(encoding="utf8"))
        copies = []
        for ext in ("png", "svg", "pdf", "fig"):
            prior = ref(f"competition/figures/first_draft_20261126/Q1_surfaces_{group}.{ext}")
            current = ref(f"competition/figures/b_full10_20261126/result_q1_surfaces_{group}.{ext}")
            if prior["sha256"] != current["sha256"]:
                raise AssertionError("Inherited surface changed")
            copies.append(dict(original=prior, inherited=current, equal=True))
        r["transformations"] = [{
            "step_id": "prepare", "operation": "inherit_verified_copy",
            "inputs": [inheritance, ref("competition/paper/first_draft_20261126/figure_inputs/surfaces.mat")],
            "script": source["path"], "script_sha256": source["sha256"],
            "source_revision_scope": "Current reproducible copy implementation; later unrelated final-horizon preparation edits mean this is not claimed as a byte-identical historical execution snapshot.",
            "run_record": inheritance["path"],
            "parameters": {"used_spectral_fields_equal": True, "gas_fields_used": False,
                           "original_matlab_run": oldlog, "copy_checks": copies},
        }]
        r["plotting"].update(run_record=oldlog["path"],
                                run_record_sha256=oldlog["sha256"],
                                inheritance_verification=inheritance)
        r["reviews"]["schematic_semantics"] = "Not applicable: spectral data surface, not a method schematic"
        save(p, r)
        updated.append(p)
        comparisons.extend(copies)

    for p in sorted((ROOT / "competition/logs/repro").glob("B10_*.json")):
        r = json.loads(p.read_text(encoding="utf8"))
        changed = False
        for step in r.get("transformations", []):
            if step.get("script_sha256") == replay_result["historical_execution_sha256"]:
                step.update(operation="posthoc_preparation_replay_validation",
                            historical_execution_sha256=step["script_sha256"],
                            historical_source_status=replay_result["historical_source_status"],
                            script=replay_script["path"], script_sha256=replay_script["sha256"],
                            preparation_source=source, run_record=replay["path"],
                            run_record_sha256=replay["sha256"],
                            binding_scope="Actual current-source isolated preparation replay, six saved MAT/CSV inputs exact by variables/columns. Does not claim historical source restoration or a new MATLAB rendering.")
                changed = True
        if changed:
            save(p, r)
            updated.append(p)

    bpath = LOG / "figure_bindings.json"
    b = json.loads(bpath.read_text(encoding="utf8"))
    for row in b["figures"]:
        row["record_sha256"] = digest(ROOT / row["record"])
    save(bpath, b)
    save(LOG / "provenance_delta_closure.json", dict(
        status="PASS", scope="Record omissions only; data and exports unchanged",
        script_sha256=digest(__file__), semantic_receipt=semantic, preparation_replay=replay,
        records=[dict(path=p.relative_to(ROOT).as_posix(), sha256=digest(p)) for p in updated],
        inherited_format_checks=comparisons,
    ))
    print({"status": "PASS", "updated_records": len(updated), "identical_surface_exports": len(comparisons)}, flush=True)


if __name__ == "__main__":
    main()
