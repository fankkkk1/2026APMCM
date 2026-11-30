"""Prepare traceable chart inputs; MATLAB performs every drawing/export step."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path): return path.relative_to(PROJECT).as_posix()


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output-dir",type=Path,required=True)
    args=p.parse_args()
    folder=args.output_dir.resolve()
    if folder.exists(): raise FileExistsError(folder)
    folder.mkdir(parents=True)
    source=ROOT/"experiments/results/cluster_main_run1/results.json"
    result=json.loads(source.read_text(encoding="utf-8"))
    if result["status"]!="completed": raise ValueError("Source incomplete")
    datafile=folder/"coverage_input.csv"
    methods=result["methods"]
    with datafile.open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f)
        writer.writerow(["groups","rho","method","coverage","mc_low","mc_high","repetitions"])
        for case in result["cases"]:
            for method in methods:
                m=case["methods"][method]
                writer.writerow([case["groups"],case["rho"],method,m["empirical_coverage"],*m["coverage_wilson_95_interval"],case["completed_repetitions"]])
    template=PROJECT/"competition/logs/repro/figure.template.json"
    record=json.loads(template.read_text(encoding="utf-8"))
    caption=("图 L001 合成正态随机截距模型下的区间覆盖率。每组固定20行，独立组数为10、30、100；"
             "(a)ρ=0为独立行对照，(b)ρ=0.5与(c)ρ=0.9分别检查中等和较强组内依赖。每条件独立模拟2000次，"
             "两种percentile bootstrap每次均取1999个重抽样。点为包含总体均值0的比例，竖线为该覆盖率有限模拟估计的95% Wilson区间，"
             "不表示单次数据的抽样标准差或bootstrap区间；灰色虚线为名义0.95。横轴为对数刻度；连线只引导读取已测试组数，不推断中间取值。"
             "保留所有九条件及已知真实方差的理想正态参照，包括有限模拟偏离名义值的结果。数据纯属学习用合成构造，不是比赛成果。")
    plotting=ROOT/"experiments/plot_cluster_coverage.m"
    record.update(record_type="figure_record",figure_id="L001_cluster_coverage",learning_only=True,not_competition_evidence=True,
                  question_ids=["learning_independent_unit_and_finite_groups"],figure_kind="synthetic_simulation_comparison",
                  research_question="在给定正态构造下，忽略组内依赖及组数很少分别怎样影响区间覆盖？",
                  supported_claim="独立单位与有限样本区间构造有不同职责；结论限定于本构造。",
                  panels=[{"panel_id":chr(97+i),"evidence_role":role,"evidence_description":f"rho={rho}; all G and methods", "source_ids":["cluster_main_run1"],"transformation_ids":["saved_results_to_csv"]} for i,(rho,role) in enumerate([(0,"无相关性的对照及仅10组的有限样本边界"),(.5,"中等相关时逐行与组级区间的区别"),(.9,"强相关条件下同一判断的适用边界")])])
    record["sources"]=[{"source_id":"cluster_main_run1","path":rel(source),"sha256":sha(source),"source_reference":"Self-authored, pre-specified synthetic study; not real competition data", "variables_and_units":{"groups":"count","rho":"correlation","coverage":"fraction","mc_low_high":"95% Wilson interval for Monte Carlo coverage"}}]
    record["transformations"]=[{"step_id":"saved_results_to_csv","inputs":[rel(source)],"script":rel(Path(__file__)),"script_sha256":sha(Path(__file__)),"run_record":"prepared by this script; exact CLI recorded in task tool call","parameters":{"methods":methods,"rows":36},"random_seed":None,"exclusions_and_counts":"No exclusions; 9 conditions x 4 methods = 36 rows", "output_path":rel(datafile),"output_sha256":sha(datafile)}]
    record["plotting"].update(script=rel(plotting),script_sha256=sha(plotting),inputs=[{"path":rel(datafile),"sha256":sha(datafile)}],run_record=rel(folder/"plot_run.json"),target_width_mm=180,target_height_mm=88,font_names=[],minimum_font_size_pt=8.5)
    record["caption"]={"text":caption,"uncertainty_definition":"95% Wilson intervals for finite Monte Carlo estimates of interval coverage","sample_size_and_replication_unit":"R=2000 independent simulated datasets per condition; G independent groups of 20 rows within each dataset","statistical_method":"No significance tests; binomial Wilson uncertainty for coverage proportion"}
    record["manuscript_claims"]=[{"document":"research/modeling_learning_20261123/覆盖率模拟结果.md","kind":"learning_report_only","claim":"Methods differ under the specified cluster design; not a contest scientific conclusion."}]
    record["conditions_and_limitations"]=["Normal independent random intercepts; equal cluster size; target marginal mean=0","First simulation run retained completely; subsequent independent-seed confirmation is separate","No formal manuscript embedding in this task"]
    record["exports"]=[]
    record["reviews"]["manuscript_embedding"]="not_applicable_learning_report_no_formal_manuscript"
    (folder/"L001.figure_record.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (folder/"caption.md").write_text(caption+"\n",encoding="utf-8")
    print(json.dumps({"folder":str(folder),"rows":36,"drawing_backend":"MATLAB","visual_status":"not_checked"},ensure_ascii=False))


if __name__=="__main__": main()
