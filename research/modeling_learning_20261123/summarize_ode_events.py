"""Report only the saved Python and MATLAB event experiment outputs."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def main():
    target=ROOT/"积分输出与事件定位学习.md"
    if target.exists():raise FileExistsError(target)
    folder=ROOT/"experiments/results/ode_events_run1"
    py=json.loads((folder/"python_results.json").read_text(encoding="utf-8"))
    ma=json.loads((folder/"matlab_results.json").read_text(encoding="utf-8"))
    names={"coarse":"大步长","coarse_tight_tolerance":"大步长、紧容差","coarse_dense_output":"大步长、1001个输出点","step_limited":"步长上限0.1 s"}
    rows=[]
    for a,b in zip(py["cases"],ma["cases"]):
        assert a["case"]==b["case_name"]
        rows.append(f"| {names[a['case']]} | {a['event_count']} | {b['event_count']} | {a['returned_output_count']} / {b['returned_points']} | {a['max_trajectory_error_m']:.2e} / {b['max_trajectory_error_m']:.2e} |")
    text="""# 积分输出、误差控制与事件定位

本例选读SciPy `solve_ivp` 的 `t_eval`、`events` 和成功状态说明（M11），并用Python与现有MATLAB R2026b分别计算。没有图件或真实比赛数据。

## 一、构造与解析答案

速度为1 m/s，初始时刻0.1 s、位置0.1 m，故选定单位下位置数值y(t)=t。事件函数为 `sin(2πy/(1 m))`，在区间[0.1,3.1] s内应有6个零点：0.5、1、1.5、2、2.5、3 s。事件不终止积分，方向为双向。

先设初始步长和上限为3 s；另检查只收紧误差容差、只增加输出时间点，以及把步长上限限制为0.1 s的情况。SciPy使用RK45，MATLAB使用ode45和Refine=1；实现与返回信息不能混称同一个API。

## 二、实际输出

| 设置 | Python事件数 | MATLAB事件数 | 输出点数(Python/MATLAB) | 轨迹最大绝对误差m(Python/MATLAB) |
| --- | ---: | ---: | ---: | --- |
"""+"\n".join(rows)+"""

所有Python计算的success为真，MATLAB计算均正常返回；两个程序的轨迹误差都很小。大步长的两个端点事件函数同号，而一步内有多个零点，事件检查漏掉全部6个。这个例子中，紧容差与1001个输出点均未修复漏检；限制步长后两端均找到解析给定的6个事件。

## 三、迁移时检查什么

- `t_eval`或更密的输出列表主要规定返回/插值位置，不等于强制求解器在每个输出点作内部步进。
- 轨迹误差、事件数量/时刻、守恒、终止状态和实际所求量各有职责。题目要首次越阈、峰值或触发时刻时，需要相应独立检查。
- 当事件函数可能在一步内反复过零，结合已知变化尺度选择步长、事件方向及定义。本例0.1 s针对已知周期，不是所有ODE的默认值或任意事件完整性的证明。
- 若事件函数不连续、切触不改符号、存在高频变化或状态错误，单纯改输出点数、容差或照搬本例仍不足以保证正确。先检查模型和事件数学定义。

## 四、证据范围

`experiments/ode_event_checks.py` 与 `run_ode_event_checks.m` 保存源码；`experiments/results/ode_events_run1/` 保存两端实际结果，均退出0。此例说明成功积分和完整事件定位并非同一性质，不评价一般积分算法优劣，也未将两种语言同种子生成随机输入等未执行事项写成通过。
"""
    target.write_text(text,encoding="utf-8")
    print(json.dumps({"report":str(target)},ensure_ascii=False))


if __name__=="__main__":main()
