"""Generate evidence-bound bilingual passages for a later manuscript revision."""
import argparse
import json
from datetime import datetime,timezone
import pandas as pd
from common import ROOT,STAGE,save,digest


def main(summary):
    folder=STAGE/"results"/summary;state=json.loads((folder/"run.json").read_text(encoding="utf8"))
    if state["study_status"].get("clock_hgb_full_v1")!="complete":raise ValueError("Complete ten-heat clock required")
    bound={};parts=[]

    def read(path):
        path=path if hasattr(path,"read_bytes") else STAGE/path
        bound[str(path.relative_to(ROOT))]=digest(path);return pd.read_csv(path)

    def pair(frame,field="rmse"):
        return " and ".join(f"{frame.loc[frame.gas==gas,field].iloc[0]:.3f}" for gas in ["CO2","CO"])

    def section(title,chinese,english,sources):
        parts.extend(["## "+title,chinese,english,"数值与条件来源："+"；".join(sources)+"。"])

    gain=read(folder/"gain_macro.csv");nat=read(folder/"natural_gain_totals.csv")
    g=lambda method,case:gain.loc[(gain.method==method)&(gain['case']==case),'repair_recall'].iloc[0]
    natural=nat[nat.method=="M3_gain_T31_W7"].iloc[0]
    low=read(folder/"lowrank_macro_metrics.csv")
    full=read("results/ablation_v1/macro_metrics.csv");full=full[(full.protocol=="full_H0")&(full.evaluation=="full")]
    elapsed=read("results/time_baseline_v1/macro_metrics.csv");elapsed=elapsed[(elapsed.protocol=="full_H0")&(elapsed.evaluation=="full")]
    residual=read("results/residual_v1/macro_metrics.csv");residual=residual[(residual.horizon_s==0)&(residual.evaluation=="full")]
    reps=read(folder/"representation_macro.csv");reps=reps[(reps.horizon_s==0)&(reps.evaluation=="full")]
    domains=read("results/domains_v1/macro_metrics.csv");domains=domains[(domains.horizon_s==0)&(domains.evaluation=="full")]
    onset=read("results/inherited_context_v1/replayed_onset_macro.csv")
    clk=read(folder/"clock_responder_comparison.csv");clkm=read(folder/"clock_macro_metrics.csv");clkm=clkm[clkm.evaluation=="full"]
    parts.extend(["# 论文修订建议与英文结果段落（研究草稿）",
        "以下段落针对当前真实结果，可在队伍核对术语、引文及全文论证后用于修订。它们不表示旧冻结论文已修改，也不表示完成正式提交验收。全文数值按CO₂、CO顺序，RMSE单位按题面m³/s；体积误差为窗口相对误差。",
        "优先修正：附件1现已补标，样本为十炉13589帧；波长轴非均匀；广带封顶占多数封顶节点，不能都称钾窄峰；单位依题面，不擅改百分比；新增方法是十炉开发研究，历史一炉冻结后揭标签另列。"])
    section("1. Q1：增益分离与局部修补",
        "可以写部分持续窄通道扰动更容易修补，并清楚给出漏检和无真值边界；不要写真实噪点准确率。",
        f"A gain-normalized local rule was evaluated on the same 40 recorded-spectrum windows as the original temporal rule. On matched interior perturbations, the repair recall for a five-frame, fourfold narrow-channel disturbance increased from {g('M0_raw_T9','L5_M4p0'):.4f} to {g('M3_gain_T31_W7','L5_M4p0'):.4f} when a 31-frame temporal test was combined with a seven-channel wavelength test. The new rule altered {int(natural.repairs):,} of {int(natural.nodes):,} natural recorded nodes and retained all censoring-ceiling observations. These are perturbation-reference and alteration statistics, rather than noise-detection accuracy against clean spectra; moderate disturbances remained difficult.",
        ["phase2 gain_macro.csv","natural_gain_totals.csv","gain_compare_v1 matched masks"])
    q=lambda axis,size,method:low[(low.axis==axis)&(low['size']==size)&(low.method==method)&(low.scoring=="all")].iloc[0]
    p1,l1,s1=[q("time",1,m) for m in ["PCHIP","linear","SVD_nested_linear"]]
    section("2. Q1：同支持重构比较与饱和峰",
        "低秩只能作为投影/插值对照；不同缺口和指标不存在统一赢家。封顶节点主图保留下界。",
        f"For one-frame time gaps, the equal-heat mean relative L2 errors were {p1.relative_l2:.4f} for PCHIP, {l1.relative_l2:.4f} for linear interpolation, and {s1.relative_l2:.4f} for nested-rank SVD projection followed by linear factor interpolation. The SVD method did not dominate both relative and absolute errors across gap types. Its dimension parameter describes the prediction subspace, not the rank of the completed matrix, because retained observations were unchanged. Under a censored-observation model, a recorded value of 65535 supplies a lower bound at that node; continuity alone does not identify a finite latent peak height. Extrapolated natural saturated peaks were therefore excluded from quantitative peak claims.",
        ["lowrank_blocks_v1 block_metrics.csv/choices.json","structural_v1 cap examples","机理与评价口径澄清.md"])
    curv=read(folder/"physical_curvature_heat_envelope.csv");a=curv[curv.heat=="6C02057"].iloc[0]
    section("3. Q2：流率与累计量的验证层次",
        "累计拟合、积分一致性和真实瞬时流量准确性分开；峰值说明原生网格。",
        f"Nonnegative flow was represented by a spline, and its integral was fitted to the cumulative oxygen counter. This construction preserves nonnegative flow and a nondecreasing cumulative signal. A dimensionless physical-curvature penalty was examined over four knot spacings and six penalty levels. For heat 6C02057, the estimated peak on the native 0.5-s grid ranged from {a.qmax_min:.3f} to {a.qmax_max:.3f} m³/s across these settings. This range describes regularization sensitivity, not a confidence interval or the range of true instantaneous flow. Validation on hidden cumulative-volume blocks assesses cumulative reconstruction only, because independent lance-flow measurements were unavailable.",
        ["physical_curvature_v1 metrics.csv","physical_gaps_v1 gap_metrics.csv","P2_phase2_numeric.json"])
    o=onset[(onset.origin_s==10)&(onset.threshold_m3_s==1)]
    progress=o.loc[o.model=="progress","mae_s"].iloc[0];constant=o.loc[o.model=="constant","mae_s"].iloc[0]
    section("4. Q2：起始事件与纯输运延迟",
        "正面结果保留固定信息起点，称表观起始等待时间；不以事件终点反推输入流量。高流量端仍只由附件5支撑。",
        f"At a fixed 10-s prediction origin, the early oxygen flow was estimated using only the cumulative counter available up to that origin. For the first CO₂ threshold crossing at 1 m³/s, the inverse-flow onset model achieved a leave-one-heat-out mean absolute error of {progress:.3f} s, compared with {constant:.3f} s for a constant-onset baseline. Its performance depended on the early-flow estimation window and detection threshold. The inferred waiting time combines reaction onset, transport, mixing and analyzer response, and was not interpreted as an independently measured pure pipeline delay.",
        ["inherited_context_v1 replayed_onset_predictions.csv","early_flow_origin_sensitivity.csv"])
    near=int(clk.HGB_near_count.max());same=int(clk.same_candidate.sum())
    clocks=clk[["HGB_tau0_s","HGB_k_m3"]].drop_duplicates()
    clock_consistency=(f"The HGB model selected the same internal grid point, tau0={clocks.iloc[0].HGB_tau0_s:.0f} s and k={clocks.iloc[0].HGB_k_m3:.0f} m³, in all ten folds. " if len(clocks)==1 else "The HGB selections varied across outer folds. ")
    section("5. Q2：响应器对clock推断的影响",
        "同一状态、共同目标、候选范围及训练组损失不变，响应器的不同仍会改变选择；近优集不是置信区域。",
        f"The progress-clock diagnostic held the 686-dimensional instantaneous optical state, 24 clock candidates and 10,785 receiving-time targets fixed while replacing the PLS response map with shallow gradient boosting. {clock_consistency}The selected candidate agreed between the two response maps in {same} of ten outer folds. For gradient boosting, up to {near} candidates lay within 5% of a fold's minimum inner loss. The aligned gradient-boosting model yielded equal-heat mean RMSEs of {pair(clkm[clkm.model=='state686'])} m³/s for CO₂ and CO, respectively. The corresponding zero-clock errors were {pair(clkm[clkm.model=='zero_state686'])} m³/s. These results describe response-specific predictive alignment; the loss sets are not physical confidence regions. The counter used for alignment is an additional oxygen input even when it is not a direct regressor.",
        ["clock_hgb_full_v1 predictions.csv/choices.json","clock_responder_comparison.csv"])
    section("6. Q3：完整H=0的强对照",
        "光谱输出仍保留，但不能为了融合叙事省略累计氧强基线。",
        f"On all 13,589 receiving-time observations, leave-one-heat-out macro-RMSEs were {pair(full[full.model=='oxygen'])} m³/s for the oxygen-counter baseline, {pair(full[full.model=='optical93'])} m³/s for the 93-dimensional optical model, and {pair(full[full.model=='fusion95'])} m³/s for their 95-dimensional fusion, in CO₂/CO order. Under this feature definition and model budget, fusion did not improve the overall mean errors over the oxygen baseline. This comparison does not establish that spectra contain no useful information outside the available heats, operating conditions or model class.",
        ["ablation_v1 macro_metrics.csv,protocol=full_H0,evaluation=full"])
    section("6a. Q3：已过去时间基线",
        "同预算时间单变量弱于累计氧；C加时间也未自动改善迁移。比较预测表征，不把它升级为供氧因果效应。",
        f"An additional fixed control used elapsed blowing time measured from the first observation, without normalization by a future heat endpoint. On the full H=0 support, elapsed time alone gave CO₂/CO macro-RMSEs of {pair(elapsed[elapsed.model=='elapsed_time'])} m³/s, compared with {pair(elapsed[elapsed.model=='oxygen'])} m³/s for cumulative oxygen. Adding time to oxygen yielded {pair(elapsed[elapsed.model=='oxygen_elapsed_time'])} m³/s and did not improve both mean errors. Thus, the oxygen model's advantage was not fully reproduced by the tested time-only regression under the same budget; this is a predictive comparison, not identification of a causal oxygen effect. The control was introduced during development, and all declared candidates and unfavorable heats were retained.",
        ["时间基线补充合同.md","time_baseline_v1 predictions.csv/macro_metrics.csv/oxygen_replay.json"])
    base=residual[residual.model=="optical93_matched_base"];fix=residual[residual.model=="optical93_nested"]
    section("7. Q3：光谱残差收缩的有限增量",
        "共同接收目标与完整H=0分母分开；报告CO₂改善和CO退步。",
        f"Residual correction was trained on baseline residuals generated by heat-level cross-fitting, with shrinkage selected inside each outer training set. On the common 12,389 receiving targets used for the horizon comparison, optical residual correction changed CO₂/CO macro-RMSEs from {pair(base)} to {pair(fix)} m³/s. The small average CO₂ improvement was accompanied by worse CO prediction. The possibility of selecting zero correction was retained, and held-out results were not used to construct an additional per-target winner and label its score unbiased.",
        ["residual_v1 macro_metrics.csv/choices.json/fit_ledger_H0.json"])
    rb=reps[(reps.kind=="fixed")&(reps.model=="oxygen")];rs=reps[(reps.kind=="nested")&(reps.model=="fusion")]
    section("8. Q3：分箱与基线扣除控制",
        "分箱积分更物理不等于预测自动更准；UV扣除尚非标定暗谱。",
        f"Controlled variants changed numerical band integration, shifted interior band boundaries, or subtracted a frame-specific UV median before causal feature extraction. None provided a stable replacement across both targets. A training-only nested selector over the fusion budget, including an oxygen-only fallback, obtained CO₂/CO macro-RMSEs of {pair(rs)} m³/s, versus {pair(rb)} m³/s for the same-support oxygen baseline. UV-median subtraction was treated as an uncalibrated sensitivity assumption, rather than a validated dark-spectrum correction.",
        ["representation_v1 macro_metrics.csv/choices.json","q3_representation.py"])
    a=domains[(domains.protocol=="6C_to_6B")&(domains.model=="optical93")]
    b=domains[(domains.protocol=="6C_to_6B")&(domains.model=="oxygen")]
    section("9. Q3：跨域推广",
        "炉号前缀/网格定义域，不据此确定硬件原因。训练与目标数量非对称。",
        f"Whole-domain transfer was tested separately from pooled leave-one-heat-out validation. Training on the six 6C heats and testing on the four 6B heats gave optical-model CO₂/CO macro-RMSEs of {pair(a)} m³/s, compared with {pair(b)} m³/s for the oxygen baseline in that direction. The opposite direction was also retained. These domain definitions combine supplied wavelength grids, heat prefixes, operating conditions and unequal source/target sample sizes; the observed transfer loss was not assigned uniquely to instrument identity or wavelength calibration.",
        ["domains_v1 macro_metrics.csv/fit_ledger.json"])
    blind=read("results/inherited_context_v1/prelabel_all_scores_inherited.csv")
    section("10. 历史冻结检验与当前开发结果",
        "保留历史一炉后揭示评分的价值；不将当前新方法重复称盲测。",
        f"A separate historical label-reveal check used predictions saved for heat 6B03205 before its replacement gas labels were accessed. Without refitting, the fixed fusion candidate had CO₂ and CO RMSEs of {pair(blind[blind.candidate_id=='fusion93_process2__full__rows'])} m³/s, respectively. The corresponding oxygen-only errors were {pair(blind[blind.candidate_id=='oxygen__full__rows'])} m³/s on the same 1,479 observations. All ten saved candidates and twenty gas-specific scores were retained. This is evidence from one previously unlabeled heat, not an external test of the newly developed methods. The present ten heats have been reused for development, and the new results remain developmental.",
        ["prelabel_all_scores_inherited.csv","P2_phase2_numeric.json chronological evidence"])
    parts.extend(["## 11. 必须随修订保留的边界",
        "Q1隐藏记录误差不等于干净潜在光谱误差；自然饱和峰没有独立真值。Q2接收端气体与原始累计时钟、离线拟合流量不得混用；单位依题面，未完成完整物料平衡。Q3整炉留出检验新炉次迁移，不自动等同按真实生产时间训练部署，附件未给绝对采集与标签发布时间。因果前缀与已部署的实时处理延迟也不是同一项验证。",
        "逐项数值、源码及绘图输入的证据索引保存在同名data_bindings文件。人类作者仍需结合全文核对术语、引用、主张范围与最终稿，这里不生成或确认作者声明、签名或提交状态。"])
    text="\n\n".join(parts)+"\n";target=STAGE/"论文修订建议_中英对照.md";target.write_text(text,encoding="utf8")
    save(STAGE/"logs/论文修订建议_中英对照_data_bindings.json",dict(created_utc=datetime.now(timezone.utc).isoformat(),
        source_sha256=digest(__file__),output_sha256=digest(target),summary=summary,
        evidence=[dict(path=k,sha256=v) for k,v in bound.items()],human_verification="Not recorded; revision draft"))
    print(dict(output=str(target),characters=len(text),sections=sum(p.startswith("## ") for p in parts)),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--summary",required=True);a=p.parse_args();main(a.summary)
