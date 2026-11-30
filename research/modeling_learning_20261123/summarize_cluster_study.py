"""Build a learning report from saved simulation output, never from copied numbers."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/"experiments/results/cluster_main_run1/results.json"
TARGET=ROOT/"覆盖率模拟结果.md"


def main():
    if TARGET.exists(): raise FileExistsError(TARGET)
    result=json.loads(SOURCE.read_text(encoding="utf-8"))
    if result["status"]!="completed" or len(result["cases"])!=9: raise ValueError("Incomplete study")
    rows=[]
    for case in result["cases"]:
        if case["completed_repetitions"]!=2000: raise ValueError("Design changed")
        m=case["methods"]
        paired=case["paired_cluster_minus_row_coverage"]
        rows.append(f"| {case['groups']} | {case['rho']:g} | {m['iid_row_percentile']['empirical_coverage']:.4f} | {m['cluster_percentile']['empirical_coverage']:.4f} | {m['group_mean_t']['empirical_coverage']:.4f} | {m['known_variance_normal']['empirical_coverage']:.4f} | {paired['difference']:.4f} ± {paired['mcse']:.4f} |")
    case=next(c for c in result["cases"] if c["case_id"]=="G10_rho0.9")
    t=case["methods"]["group_mean_t"]
    oracle=case["methods"]["known_variance_normal"]
    text=f"""# 分组重抽样覆盖率模拟结果

这是已保存的**合成正态随机截距模型**下的教学计算，不是本届比赛数据、真实应用验证或方法普遍排名。设计见 [运行前设计](experiments/覆盖率模拟设计.md)。

## 执行与计算口径

主运行状态 `{result['status']}`，九条件各完成 2000 次独立模拟；每次两种 bootstrap 各 1999 个重抽样，批量大小 {result['bootstrap_batch']}，实际计算约 {result['elapsed_seconds']:.2f} 秒，退出码 0。试运行不与主结果相加，也不算独立复制研究。每组固定 20 行。

表中覆盖率是所构造区间包含已知总体均值 0 的比例。最后一列是同一模拟数据集上的“组 bootstrap 覆盖指示减逐行 bootstrap 覆盖指示”的均值 ± Monte Carlo 标准误，不是单次均值估计的标准误，也不是效果量的正式总体置信区间。没有将九种不同条件混成一个总体覆盖率。

| 独立组数 G | 组内相关 ρ | 逐行 percentile | 组 percentile | 组均值 t | 已知真实方差正态参考 | 组减逐行：差值 ± MCSE |
| --- | --- | --- | --- | --- | --- | --- |
"""+"\n".join(rows)+f"""

## 读法及不能省略的结果

- 在本构造的相关条件下，忽略组的逐行重抽样产生严重欠覆盖。正确处理独立单位是必要的，但不自动保证所选区间在有限样本下达到名义 0.95。
- 只有 10 个组时，组级 percentile 的观察覆盖率也低于名义值；ρ=0 时逐行数据实际独立，逐行方法保留了更多独立信息。这些结果不支持“分组法永远更有效”的泛化。
- 在这个正态、独立且等组大小的模型里，组均值 t 区间有解析依据；若实际数据偏态、组大小不等或存在更高层相关，不能直接搬用这一结论。
- 有限模拟仍有波动，必须保留：G=10、ρ=0.9 时，t 区间观察覆盖率 {t['empirical_coverage']:.4f}、MCSE {t['coverage_mcse']:.4f}，其有限模拟 Wilson 区间为 [{t['coverage_wilson_95_interval'][0]:.4f}, {t['coverage_wilson_95_interval'][1]:.4f}]；已知方差正态参考也为 {oracle['empirical_coverage']:.4f}。没有因其不接近 0.95 删除这个条件，也没有追加试验直到获得想要的数值。一次有限模拟不替代解析性质，解析依据也不允许改写已观察结果。

本轮关注“独立单位”和“区间构造”两项职责；没有验证其他 bootstrap 类型、任意重尾/异方差情形、时序块长度、实测总体或区间在分布变化下的覆盖。

## 复现与证据

- 原始汇总：[results.json](experiments/results/cluster_main_run1/results.json)，SHA-256 `{hashlib.sha256(SOURCE.read_bytes()).hexdigest()}`。
- 每次覆盖指示、宽度、均值与标准误保存在同目录每条件的 `metrics.npz`；首个实际数据集也已保存。完整生成与重抽样可按固定种子、版本和条件/重复编号重建。
- 代码哈希 `{result['script_sha256']}`；实际参数见同目录 `design.json`。进度日志位于其父目录 [cluster_main_run1.console.log](experiments/results/cluster_main_run1.console.log)，日志不包含完整执行命令；入口为 `experiments/cluster_coverage_study.py`，从项目根使用项目解释器运行。
- 各方法的宽度、宽度 MCSE、覆盖率 Wilson 区间及理论/经验均值方差均保留在 JSON；不能只选择最有利一列报告。
- 此报告由 `summarize_cluster_study.py` 从保存结果生成。独立质检已另行从 NPZ 重算相关指标，最终回执见 `qa/`。
"""
    TARGET.write_text(text,encoding="utf-8")
    print(json.dumps({"written":str(TARGET),"source_sha256":hashlib.sha256(SOURCE.read_bytes()).hexdigest()},ensure_ascii=False))


if __name__=="__main__": main()
