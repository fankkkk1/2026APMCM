"""Keep both fixed-seed studies visible; no pooling or result replacement."""
import csv
import hashlib
import json
from pathlib import Path
import math

ROOT=Path(__file__).resolve().parent


def main():
    a_path=ROOT/"experiments/results/cluster_main_run1/results.json"
    b_path=ROOT/"experiments/results/cluster_confirm_run1/results.json"
    a,b=[json.loads(p.read_text(encoding="utf-8")) for p in [a_path,b_path]]
    target=ROOT/"覆盖率独立确认结果.md"; csv_path=ROOT/"experiments/results/cluster_confirmation_comparison.csv"
    if target.exists() or csv_path.exists():raise FileExistsError("Keep prior comparisons")
    assert a["status"]==b["status"]=="completed" and b["seed"]==20261124
    by_a={c["case_id"]:c for c in a["cases"]}
    table=[]
    with csv_path.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["groups","rho","method","first_R","first_coverage","first_MCSE","confirm_R","confirm_coverage","confirm_MCSE","confirm_minus_first","difference_MCSE_independent_runs"])
        for c in b["cases"]:
            first=by_a[c["case_id"]]
            assert c["completed_repetitions"]==12000 and first["completed_repetitions"]==2000
            m=c["methods"]
            table.append(f"| {c['groups']} | {c['rho']:g} | "+" | ".join(f"{m[key]['empirical_coverage']:.4f}" for key in b["methods"])+" |")
            for method in b["methods"]:
                x,y=first["methods"][method],m[method]
                w.writerow([c["groups"],c["rho"],method,2000,x["empirical_coverage"],x["coverage_mcse"],12000,y["empirical_coverage"],y["coverage_mcse"],y["empirical_coverage"]-x["empirical_coverage"],math.hypot(x["coverage_mcse"],y["coverage_mcse"])])
    text=f"""# 覆盖率独立种子确认结果

后续设计见 [运行前固定的确认方案](experiments/覆盖率独立确认设计.md)。它是在首轮结果之后提出的问题，不是首轮事先登记的一部分，也不是外部真实数据验证。

确认轮种子 **{b['seed']}**，九条件各 **12000 次**、bootstrap每次1999个，状态 `{b['status']}`，退出码0，实际约 **{b['elapsed_seconds']:.2f}秒**。既定软预算未触发；没有更换区间公式、筛选条件或反复运行到指定数值。

| 独立组数G | ρ | 逐行percentile | 组percentile | 组均值t | 已知方差正态参考 |
| --- | --- | --- | --- | --- | --- |
"""+"\n".join(table)+f"""

该表只展示确认轮；[首轮报告](覆盖率模拟结果.md) 保留九条件各2000次的全部原始数值。逐条件、逐方法的两轮覆盖率、各自MCSE、差值和独立运行差值MCSE均保存于 [完整比较CSV](experiments/results/cluster_confirmation_comparison.csv)，没有把两轮均值简单平均，也没有混合不同数据生成条件。

例如G=10、ρ=0.9时，首轮t/正态参考为0.9355/0.9375，确认轮为0.9500/0.9517。后者不覆盖前者；两轮用于展示有限模拟波动及同一构造下的重复性，不能表述为发现了新的真实总体或修复了原始数据。

组内相关条件下逐行重抽样欠覆盖、很少组时组percentile也可能欠覆盖的主要观察在确认轮仍出现。这个判断限于已指定的正态随机截距和区间实现。正确独立单位、区间构造、有限重复误差和现实适用性不能合并成一项“验证通过”。

覆盖率接近0.95时，12000次的MCSE约0.0020；接近0.5时约0.0046，不宣称全部方法精度均为0.0020。bootstrap本身每次只用1999个重抽样，其随机性也是所评估实现的一部分；增加外层重复不等于把每个单次bootstrap变成无限重抽样的理想方法。

## 复核与源码

独立代理从确认轮所有NPZ重算统计量，重构全部t/已知方差区间，并仅重新生成各条件首个数据集及其bootstrap以核对随机流；没有再跑整套确认。回执及审计代码保存在 `experiments/results/qa_confirm_figure_run1/`。

确认JSON SHA-256：`{hashlib.sha256(b_path.read_bytes()).hexdigest()}`；确认源码哈希：`{b['script_sha256']}`。首轮源码按字节保存于 `experiments/snapshots/cluster_coverage_study_v1.py`，不能以当前源码哈希假冒早期执行版本。

学习图L001仍绘制首轮2000次输入，图注与来源哈希保持对应，没有为了使图更接近名义值而换成确认轮。
"""
    target.write_text(text,encoding="utf-8")
    print(json.dumps({"report":str(target),"comparison_csv":str(csv_path),"comparison_rows":36},ensure_ascii=False))


if __name__=="__main__":main()
