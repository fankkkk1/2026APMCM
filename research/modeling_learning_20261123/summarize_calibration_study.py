"""Compose the calibration learning note from saved numerical results."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def main():
    source=ROOT/"experiments/results/calibration_window_run1/results.json"
    r=json.loads(source.read_text(encoding="utf-8"))
    target=ROOT/"校准窗口与外推学习.md"
    if target.exists():raise FileExistsError(target)
    table=[]
    for key,label in [("short","0–0.1 s"),("long","0–5 s")]:
        v=r["windows"][key];p=v["best_converged_parameters"];interval=v["sampled_near_fit_prediction_at_10s_m_range"]
        table.append(f"| {label} | ({p['A_m']:.4g}, {p['k_per_s']:.4g}, {p['C_m']:.4g}) | {v['rmse_on_calibration_m']:.5f} | {v['dimensionless_jacobian_condition_at_best']:.4g} | {v['prediction_at_10s_m']:.5f} | [{interval[0]:.5f}, {interval[1]:.5f}] |")
    text="""# 校准窗口、参数解释与外推

本例是自编指数响应模型的合成设计实验，依据已有 SciPy `least_squares`、`lsq_linear` 接口与独立数学推导。它没有拟合实际赛题数据，也不复现任何领域论文的实验。

## 一、理想可识别与有限信息不同

设 `y(t)=A exp(−kt)+C`，t 的单位为秒，A、C、y 为米，k 为每秒。若 A>0、k>0，并能得到理想无噪连续轨迹及导数，则有

`k = −y''/y'`，`C = y+y'/k`，`A = (y−C)exp(kt)`。

因此非退化理想轨迹可唯一确定参数。A=0 或 k=0 等常值退化条件不能忽略。这段结论依赖精确导数，不能直接用于离散噪声数据：短窗口中很小的曲率可能被观测误差淹没。

在 kt 很小时，`y(t)≈(A+C)−Ak t`，短窗口主要约束截距组合与斜率组合，分别解释 A、k、C 需要更多信息。近似式说明机制，不把一阶展开当整个时间范围的精确模型。

## 二、先固定设计，再看结果

真值仅供模拟器生成数据与事后核对：A=2 m、k=0.8/s、C=1 m。两种观察设计各30点，时间分别覆盖0–0.1 s与0–5 s，噪声标准差0.02 m。两个设计使用同一噪声向量和24个相同初值，是配对设计，不是独立重复。

拟合函数只接收各自可观察的时间与响应、给定误差尺度、统一边界和预先声明的数值尺度，没有把真值作为拟合初值或调参结果。边界为 A,C∈[0,10] m、k∈[0.01,10]/s，参考尺度为(3 m,1/s,3 m)。较长窗口需要更多观察时间；若真实决策只能等到0.1 s，不能使用后来5 s的数据。这是观察设计比较，不是免费增加信息的算法竞赛。

每个窗口做24次有界非线性最小二乘，记录全部终止状态，再在121个固定k上求解关于A、C的有界线性最小二乘。选取有限次运行中的最好结果；多初值一致和有限网格不构成一般全局最优证明。

## 三、实际保存结果

| 观察窗口 | 最佳收敛参数 A(m), k(s⁻¹), C(m) | 窗口内RMSE / m | 归一化Jacobian条件数 | t=10 s预测 / m | 已检查近拟合候选的t=10范围 / m |
| --- | --- | ---: | ---: | ---: | --- |
"""+"\n".join(table)+f"""

两个窗口的24次初值运行均报告收敛。短窗口的C贴近其下界，不能把它写成已证实物理平台值为零。生成器在t=10 s的无噪真值为 **{r['windows']['short']['true_response_at_10s_m_simulator_only']:.6f} m**；较短窗口内的拟合残差与给定噪声量级相近，却产生偏离真值的长期外推。

最后一列只覆盖已检查的参数网格及最好拟合点，筛选规则预先固定为 `RSS≤已观察最好RSS+Nσ²`。该容差是教学用描述阈值，受参数边界和网格影响，**不是置信区间、预测区间、后验区间或所有可能曲线的完整包络**。

## 四、数值尺度也要解释

条件数来自以给定误差标准差缩放残差、以明确参考尺度缩放参数后的Jacobian。它依赖参考尺度，不是脱离参数单位的固有常数。程序把秒改为分钟，同时把速率与其参考尺度乘60，归一化灵敏度矩阵保持数值一致。

两个最佳点的Jacobian数值秩均为3。满秩提供局部信息，但不自动代表参数稳定、有限噪声下精度充分或模型在现实中正确。理想轨迹的解析可识别性、局部数值条件、参数不确定性和实际外推能力应分别解释。

## 五、写作与建模迁移

先说明参数需要被单独解释，还是只需要可靠预测或组合参数。根据目标检查观测窗口、初值、尺度、约束是否贴边、条件损失形状与外推风险；不足时考虑补充有辨别力的观测、合理重参数化或缩小解释范围，不靠润色将不稳定数值写成精确机理。

该例只覆盖一个正态噪声、固定边界与单次噪声实现。没有评价一般区间覆盖率、所有非线性问题或改变数据生成机制后的稳健性。

代码及原始结果在 `experiments/calibration_window_study.py`、`experiments/results/calibration_window_run1/`；真实命令从项目根使用项目解释器，参数为新输出目录。结果JSON SHA-256：`{hashlib.sha256(source.read_bytes()).hexdigest()}`。输入、逐初值状态、全部条件曲线、单位换算检查与版本均已保存，独立复核见后续qa记录。
"""
    target.write_text(text,encoding="utf-8")
    print(json.dumps({"report":str(target),"source_sha256":hashlib.sha256(source.read_bytes()).hexdigest()},ensure_ascii=False))


if __name__=="__main__":main()
