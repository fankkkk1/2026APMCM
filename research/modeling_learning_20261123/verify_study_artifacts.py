"""Bounded end-of-study integrity checks; not scientific or competition certification."""
from __future__ import annotations
import argparse
import ast
import datetime as dt
import difflib
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    def reject(value):raise ValueError("Nonstandard numeric JSON constant: "+value)
    return json.loads(path.read_text(encoding="utf-8-sig"),parse_constant=reject)


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--complete-session",action="store_true");args=parser.parse_args()
    now=dt.datetime.now(dt.timezone.utc)
    session=load(ROOT/"session.json");deadline=dt.datetime.fromisoformat(session["not_before_finish_utc"])
    if args.complete_session and now<deadline:
        raise RuntimeError("Requested study time has not reached the user deadline")
    checks={};errors=[]
    before=load(ROOT/"project_before.json")
    preserved={}
    for rel in ["AGENTS.md","README.md","competition/写作规定.md"]:
        current=(PROJECT/rel).read_text(encoding="utf-8")
        okay=current.startswith(before[rel]["text"])
        preserved[rel]={"original_text_is_complete_prefix":okay,"current_sha256":sha(PROJECT/rel)}
        if not okay:errors.append("Original prefix changed: "+rel)
    for rel in ["competition/绘图规定.md","competition/logs/repro/run.template.json"]:
        okay=sha(PROJECT/rel)==before[rel]["sha256"]
        preserved[rel]={"byte_identical_to_before":okay,"sha256":sha(PROJECT/rel)}
        if not okay:errors.append("Protected file changed: "+rel)
    checks["preservation"]=preserved

    corpus=load(ROOT/"all_sources_index.json")
    source_checks=[]
    for r in corpus["sources"]:
        if r["status"]=="fetched":
            p=ROOT/r["local_path"]
            okay=p.is_file() and sha(p)==r["sha256"] and p.stat().st_size==r["bytes"]
            source_checks.append({"id":r["id"],"matches_saved_bytes_and_sha256":okay})
            if not okay:errors.append("Source drift: "+r["id"])
        if r["reading_note"] and r["reading_status"]!="reviewed_with_explicit_scope":errors.append("Reading status mismatch: "+r["id"])
    if len([r for r in corpus["sources"] if r["reading_note"]])!=corpus["counts"]["scoped_reading_records"]:errors.append("Scope count mismatch")
    checks["sources"]={"counts":corpus["counts"],"raw_files":source_checks,"scope":"Identity and scope records only; not truth or full-text reading certification"}

    json_errors=[];json_count=0
    for p in ROOT.rglob("*.json"):
        if p.name in ["verification.json","deliverable_manifest.json"]:continue
        json_count+=1
        try:load(p)
        except Exception as e:json_errors.append({"path":p.relative_to(ROOT).as_posix(),"error":str(e)})
    if json_errors:errors.append("Strict JSON errors")
    checks["strict_json"]={"files_checked":json_count,"errors":json_errors}
    py_errors=[];py_count=0
    for p in ROOT.rglob("*.py"):
        py_count+=1
        try:ast.parse(p.read_text(encoding="utf-8-sig"),filename=str(p))
        except Exception as e:py_errors.append({"path":p.relative_to(ROOT).as_posix(),"error":str(e)})
    if py_errors:errors.append("Python syntax errors")
    checks["python_syntax"]={"files_checked":py_count,"errors":py_errors,"scope":"Parsing only, not behavior"}

    markdown=list(ROOT.glob("*.md"))+list((ROOT/"qa").glob("*.md"))+[PROJECT/x for x in ["AGENTS.md","README.md","competition/建模规定.md","competition/代码与复现规定.md","competition/写作规定.md"]]
    bad_links=[];replacement=[];link_count=0
    for p in markdown:
        text=p.read_text(encoding="utf-8")
        if "\ufffd" in text or "\x00" in text:replacement.append(p.as_posix())
        for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)",text):
            target=match.group(1).strip().strip("<>")
            if target.startswith(("http://","https://","mailto:","#")):continue
            target=unquote(target.split("#",1)[0])
            if not target:continue
            link_count+=1
            path=Path(target)
            if not path.is_absolute():path=p.parent/path
            if not path.exists():bad_links.append({"document":p.as_posix(),"target":target})
    if bad_links:errors.append("Broken local Markdown links")
    if replacement:errors.append("Replacement/NUL in deliverable prose")
    checks["prose_and_links"]={"markdown_files":len(markdown),"local_links_checked":link_count,"broken":bad_links,"replacement_character_files":replacement}

    specs=[
      ("minimal_run1/results.json","source_sha256","experiments/core_checks.py"),
      ("model_run2/results.json","source_sha256","experiments/model_checks.py"),
      ("decision_run1/results.json","source_sha256","experiments/decision_checks.py"),
      ("decision_boundary_run2/results.json","script_sha256","experiments/decision_boundary_checks.py"),
      ("pareto_geometry_run1/results.json","script_sha256","experiments/pareto_geometry_checks.py"),
      ("assessment_boundary_run1/results.json","script_sha256","experiments/assessment_boundary_checks.py"),
      ("temporal_contract_run1/results.json","script_sha256","experiments/temporal_contract_checks.py"),
      ("interchange_run1/python_verification.json","source_sha256","experiments/interchange_checks.py"),
      ("distance_benchmark_run1/results.json","script_sha256","experiments/distance_benchmark.py"),
      ("cluster_main_run1/results.json","script_sha256","experiments/snapshots/cluster_coverage_study_v1.py"),
      ("cluster_confirm_run1/results.json","script_sha256","experiments/cluster_coverage_study.py"),
      ("calibration_window_run1/results.json","design.script_sha256","experiments/calibration_window_study.py"),
      ("estimand_language_run1/results.json","script_sha256","experiments/estimand_language_checks.py"),
      ("ode_events_run1/python_results.json","script_sha256","experiments/ode_event_checks.py"),
      ("robust_budget_run1/results.json","script_sha256","experiments/robust_budget_checks.py"),
    ]
    bound=[]
    for result_rel,key,code_rel in specs:
        p=ROOT/"experiments/results"/result_rel;r=load(p);expected=r
        for part in key.split("."):expected=expected[part]
        okay=sha(ROOT/code_rel)==expected
        bound.append({"result":result_rel,"result_sha256":sha(p),"source":code_rel,"source_matches_executed_sha256":okay,"reported_status":r.get("status","not_provided_in_original_result")})
        if not okay:errors.append("Selected-run source mismatch: "+result_rel)
    for name in ["cluster_main_run1","cluster_confirm_run1"]:
        r=load(ROOT/"experiments/results"/name/"results.json")
        for c in r["cases"]:
            if sha(ROOT/"experiments/results"/name/c["metrics_file"])!=c["metrics_sha256"]:errors.append("Metric file drift: "+name+"/"+c["case_id"])
    checks["selected_run_bindings"]={"runs":bound,"historical_scope":"Selected current runs only. Earlier nonfinal outputs are retained; not every historical source revision is claimed replayed."}
    native_expected={"run_matlab_checks.m":"90dd1e778de5a5e871e45f76f7fa23cfb92ae6b51970ec6e1cb735cf3de54cab",
                     "run_interchange_checks.m":"5b90ad5dc3b7f723c4ced16c11fb195815f53557ce7bc866281912105833fe0a",
                     "plot_cluster_coverage.m":"1620fc888a7b5b60907740640475185c95124f5bdb581830de4a775f196e4d13",
                     "run_ode_event_checks.m":"349282b56d17e2ffd997fbfe6e76e4f6fb1b28a7f5eb248a5e6c620182d4e11a"}
    native={k:{"current_sha256":sha(ROOT/"experiments"/k),"matches_independent_review_snapshot":sha(ROOT/"experiments"/k)==v} for k,v in native_expected.items()}
    if not all(v["matches_independent_review_snapshot"] for v in native.values()):errors.append("Native code drift since review")
    checks["native_review_snapshot_bindings"]=native

    fig=load(ROOT/"figures/coverage_v2/L001.figure_record.json");fig_checks=[]
    for e in fig["exports"]:
        p=PROJECT/e["path"];okay=p.is_file() and sha(p)==e["sha256"]
        fig_checks.append({"format":e["format"],"sha256_matches":okay})
        if not okay:errors.append("Figure export drift: "+e["format"])
    if len(fig_checks)!=4 or fig["iteration_status"]!="accepted_for_learning_report_with_stated_limitations":errors.append("Figure record incomplete")
    if any(v=="not_checked" for k,v in fig["reviews"].items() if k!="records"):errors.append("Current figure review state incomplete")
    checks["figure_record"]={"exports":fig_checks,"status":fig["iteration_status"],"limitations":fig["conditions_and_limitations"],"formal_manuscript_embedding":fig["reviews"]["manuscript_embedding"]}

    versions={}
    for name in ["numpy","scipy","pandas","scikit-learn","SALib","pulp","pytest","pymoo","psutil"]:
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]="not_installed"
    checks["environment_observed_versions"]=versions
    checks["software_actions"]={"installation_upgrade_or_skill_install_commands_executed_by_task":[],"scope":"Observed task actions; no claim of a full machine-wide package inventory baseline"}

    changes=[]
    for rel in ["AGENTS.md","README.md","competition/写作规定.md","competition/建模规定.md","competition/代码与复现规定.md"]:
        old=before.get(rel,{}).get("text","");new=(PROJECT/rel).read_text(encoding="utf-8")
        changes.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="before/"+rel,tofile="after/"+rel))
    (ROOT/"project_changes.diff").write_text("".join(changes),encoding="utf-8")

    if args.complete_session and errors:raise RuntimeError("Do not complete a failed verification: "+str(errors))
    completion=None
    if args.complete_session:
        finished=dt.datetime.now(dt.timezone.utc)
        start=dt.datetime.fromisoformat(session["started_at_utc"])
        elapsed=(finished-start).total_seconds();local=finished.astimezone(dt.timezone(dt.timedelta(hours=8)))
        completion={"finished_at_utc":finished.isoformat(),"finished_at_local":local.isoformat(),"elapsed_seconds":elapsed,"requested_deadline_reached":True}
        report=ROOT/"学习报告.md";text=report.read_text(encoding="utf-8")
        paragraphs=text.splitlines()
        index=next(i for i,line in enumerate(paragraphs) if line.startswith("任务日期："))
        paragraphs[index]=f"任务日期：2026-11-23。实际工作时段：19:48:11–{local:%H:%M:%S}（Asia/Shanghai），共{int(elapsed)//3600}小时{int(elapsed)%3600//60}分{int(elapsed)%60}秒。用户先要求约一小时，随后明确延长到当日22:48；实际结束已达到该时刻。起止、阶段与完成记录见session.json，阅读/计算/复核范围按下文说明，不把墙钟时段称为模型权重训练。"
        report.write_text("\n".join(paragraphs)+"\n",encoding="utf-8")
        session.update(completion,status="completed",
                       technical_material_status="named-scope integrity checks and recorded independent reviews completed; not competition certification",
                       last_checkpoint_at_utc=finished.isoformat())
        (ROOT/"session.json").write_text(json.dumps(session,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        with (ROOT/"activity_log.jsonl").open("a",encoding="utf-8") as f:f.write(json.dumps({"at_utc":finished.isoformat(),"phase":"completion","status":"completed","elapsed_seconds":elapsed,"scope":"Source reading,synthetic computations,reporting and review; not a real contest solution"},ensure_ascii=False)+"\n")

    result={"checked_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"not_formal_competition_certification":True,
            "status":"PASS_completed" if completion else "technical_checks_pass_time_pending" if not errors else "FAIL",
            "time_requirement":{"deadline_utc":deadline.isoformat(),"at_check_utc":now.isoformat(),"reached":now>=deadline,"completion":completion},
            "errors":errors,"checks":checks,
            "limits":["Integrity checks do not establish model validity or contest-rule compliance","Original official rule and dependency files were not task edit targets; only named snapshots have byte baselines","Historical nonfinal source revisions are not all certified replayable","No formal paper pagination or embedding was performed"]}
    (ROOT/"verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    files=[p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name not in ["deliverable_manifest.json","verification.json","activity_log.jsonl"]]
    manifest={"created_at_utc":result["checked_at_utc"],"excludes":["self","verification.json","activity_log.jsonl","__pycache__"],
              "files":[{"path":p.relative_to(ROOT).as_posix(),"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(files)]}
    (ROOT/"deliverable_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":result["status"],"errors":errors,"json_files":json_count,"python_files":py_count,"local_links":link_count,"source_payloads":len(source_checks),"selected_runs_bound":len(bound),"manifest_files":len(files),"time_reached":now>=deadline},ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=="__main__":main()
