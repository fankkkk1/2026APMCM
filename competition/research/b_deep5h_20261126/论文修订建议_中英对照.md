# 论文修订建议与英文结果段落（研究草稿）

以下段落针对当前真实结果，可在队伍核对术语、引文及全文论证后用于修订。它们不表示旧冻结论文已修改，也不表示完成正式提交验收。全文数值按CO₂、CO顺序，RMSE单位按题面m³/s；体积误差为窗口相对误差。

优先修正：附件1现已补标，样本为十炉13589帧；波长轴非均匀；广带封顶占多数封顶节点，不能都称钾窄峰；单位依题面，不擅改百分比；新增方法是十炉开发研究，历史一炉冻结后揭标签另列。

## 1. Q1：增益分离与局部修补

可以写部分持续窄通道扰动更容易修补，并清楚给出漏检和无真值边界；不要写真实噪点准确率。

A gain-normalized local rule was evaluated on the same 40 recorded-spectrum windows as the original temporal rule. On matched interior perturbations, the repair recall for a five-frame, fourfold narrow-channel disturbance increased from 0.0065 to 0.5384 when a 31-frame temporal test was combined with a seven-channel wavelength test. The new rule altered 53 of 27,816,683 natural recorded nodes and retained all censoring-ceiling observations. These are perturbation-reference and alteration statistics, rather than noise-detection accuracy against clean spectra; moderate disturbances remained difficult.

数值与条件来源：phase2 gain_macro.csv；natural_gain_totals.csv；gain_compare_v1 matched masks。

## 2. Q1：同支持重构比较与饱和峰

低秩只能作为投影/插值对照；不同缺口和指标不存在统一赢家。封顶节点主图保留下界。

For one-frame time gaps, the equal-heat mean relative L2 errors were 0.2881 for PCHIP, 0.3153 for linear interpolation, and 0.3274 for nested-rank SVD projection followed by linear factor interpolation. The SVD method did not dominate both relative and absolute errors across gap types. Its dimension parameter describes the prediction subspace, not the rank of the completed matrix, because retained observations were unchanged. Under a censored-observation model, a recorded value of 65535 supplies a lower bound at that node; continuity alone does not identify a finite latent peak height. Extrapolated natural saturated peaks were therefore excluded from quantitative peak claims.

数值与条件来源：lowrank_blocks_v1 block_metrics.csv/choices.json；structural_v1 cap examples；机理与评价口径澄清.md。

## 3. Q2：流率与累计量的验证层次

累计拟合、积分一致性和真实瞬时流量准确性分开；峰值说明原生网格。

Nonnegative flow was represented by a spline, and its integral was fitted to the cumulative oxygen counter. This construction preserves nonnegative flow and a nondecreasing cumulative signal. A dimensionless physical-curvature penalty was examined over four knot spacings and six penalty levels. For heat 6C02057, the estimated peak on the native 0.5-s grid ranged from 12.674 to 25.312 m³/s across these settings. This range describes regularization sensitivity, not a confidence interval or the range of true instantaneous flow. Validation on hidden cumulative-volume blocks assesses cumulative reconstruction only, because independent lance-flow measurements were unavailable.

数值与条件来源：physical_curvature_v1 metrics.csv；physical_gaps_v1 gap_metrics.csv；P2_phase2_numeric.json。

## 4. Q2：起始事件与纯输运延迟

正面结果保留固定信息起点，称表观起始等待时间；不以事件终点反推输入流量。高流量端仍只由附件5支撑。

At a fixed 10-s prediction origin, the early oxygen flow was estimated using only the cumulative counter available up to that origin. For the first CO₂ threshold crossing at 1 m³/s, the inverse-flow onset model achieved a leave-one-heat-out mean absolute error of 3.214 s, compared with 7.067 s for a constant-onset baseline. Its performance depended on the early-flow estimation window and detection threshold. The inferred waiting time combines reaction onset, transport, mixing and analyzer response, and was not interpreted as an independently measured pure pipeline delay.

数值与条件来源：inherited_context_v1 replayed_onset_predictions.csv；early_flow_origin_sensitivity.csv。

## 5. Q2：响应器对clock推断的影响

同一状态、共同目标、候选范围及训练组损失不变，响应器的不同仍会改变选择；近优集不是置信区域。

The progress-clock diagnostic held the 686-dimensional instantaneous optical state, 24 clock candidates and 10,785 receiving-time targets fixed while replacing the PLS response map with shallow gradient boosting. The HGB model selected the same internal grid point, tau0=20 s and k=250 m³, in all ten folds. The selected candidate agreed between the two response maps in 0 of ten outer folds. For gradient boosting, up to 11 candidates lay within 5% of a fold's minimum inner loss. The aligned gradient-boosting model yielded equal-heat mean RMSEs of 3.034 and 10.704 m³/s for CO₂ and CO, respectively. The corresponding zero-clock errors were 3.448 and 12.662 m³/s. These results describe response-specific predictive alignment; the loss sets are not physical confidence regions. The counter used for alignment is an additional oxygen input even when it is not a direct regressor.

数值与条件来源：clock_hgb_full_v1 predictions.csv/choices.json；clock_responder_comparison.csv。

## 6. Q3：完整H=0的强对照

光谱输出仍保留，但不能为了融合叙事省略累计氧强基线。

On all 13,589 receiving-time observations, leave-one-heat-out macro-RMSEs were 2.243 and 6.152 m³/s for the oxygen-counter baseline, 3.762 and 11.265 m³/s for the 93-dimensional optical model, and 2.439 and 6.886 m³/s for their 95-dimensional fusion, in CO₂/CO order. Under this feature definition and model budget, fusion did not improve the overall mean errors over the oxygen baseline. This comparison does not establish that spectra contain no useful information outside the available heats, operating conditions or model class.

数值与条件来源：ablation_v1 macro_metrics.csv,protocol=full_H0,evaluation=full。

## 6a. Q3：已过去时间基线

同预算时间单变量弱于累计氧；C加时间也未自动改善迁移。比较预测表征，不把它升级为供氧因果效应。

An additional fixed control used elapsed blowing time measured from the first observation, without normalization by a future heat endpoint. On the full H=0 support, elapsed time alone gave CO₂/CO macro-RMSEs of 3.116 and 8.157 m³/s, compared with 2.243 and 6.152 m³/s for cumulative oxygen. Adding time to oxygen yielded 2.314 and 6.566 m³/s and did not improve both mean errors. Thus, the oxygen model's advantage was not fully reproduced by the tested time-only regression under the same budget; this is a predictive comparison, not identification of a causal oxygen effect. The control was introduced during development, and all declared candidates and unfavorable heats were retained.

数值与条件来源：时间基线补充合同.md；time_baseline_v1 predictions.csv/macro_metrics.csv/oxygen_replay.json。

## 7. Q3：光谱残差收缩的有限增量

共同接收目标与完整H=0分母分开；报告CO₂改善和CO退步。

Residual correction was trained on baseline residuals generated by heat-level cross-fitting, with shrinkage selected inside each outer training set. On the common 12,389 receiving targets used for the horizon comparison, optical residual correction changed CO₂/CO macro-RMSEs from 2.303 and 6.405 to 2.252 and 6.505 m³/s. The small average CO₂ improvement was accompanied by worse CO prediction. The possibility of selecting zero correction was retained, and held-out results were not used to construct an additional per-target winner and label its score unbiased.

数值与条件来源：residual_v1 macro_metrics.csv/choices.json/fit_ledger_H0.json。

## 8. Q3：分箱与基线扣除控制

分箱积分更物理不等于预测自动更准；UV扣除尚非标定暗谱。

Controlled variants changed numerical band integration, shifted interior band boundaries, or subtracted a frame-specific UV median before causal feature extraction. None provided a stable replacement across both targets. A training-only nested selector over the fusion budget, including an oxygen-only fallback, obtained CO₂/CO macro-RMSEs of 2.344 and 7.004 m³/s, versus 2.303 and 6.405 m³/s for the same-support oxygen baseline. UV-median subtraction was treated as an uncalibrated sensitivity assumption, rather than a validated dark-spectrum correction.

数值与条件来源：representation_v1 macro_metrics.csv/choices.json；q3_representation.py。

## 9. Q3：跨域推广

炉号前缀/网格定义域，不据此确定硬件原因。训练与目标数量非对称。

Whole-domain transfer was tested separately from pooled leave-one-heat-out validation. Training on the six 6C heats and testing on the four 6B heats gave optical-model CO₂/CO macro-RMSEs of 6.581 and 33.457 m³/s, compared with 2.487 and 8.140 m³/s for the oxygen baseline in that direction. The opposite direction was also retained. These domain definitions combine supplied wavelength grids, heat prefixes, operating conditions and unequal source/target sample sizes; the observed transfer loss was not assigned uniquely to instrument identity or wavelength calibration.

数值与条件来源：domains_v1 macro_metrics.csv/fit_ledger.json。

## 10. 历史冻结检验与当前开发结果

保留历史一炉后揭示评分的价值；不将当前新方法重复称盲测。

A separate historical label-reveal check used predictions saved for heat 6B03205 before its replacement gas labels were accessed. Without refitting, the fixed fusion candidate had CO₂ and CO RMSEs of 2.834 and 10.174 m³/s, respectively. The corresponding oxygen-only errors were 3.109 and 10.562 m³/s on the same 1,479 observations. All ten saved candidates and twenty gas-specific scores were retained. This is evidence from one previously unlabeled heat, not an external test of the newly developed methods. The present ten heats have been reused for development, and the new results remain developmental.

数值与条件来源：prelabel_all_scores_inherited.csv；P2_phase2_numeric.json chronological evidence。

## 11. 必须随修订保留的边界

Q1隐藏记录误差不等于干净潜在光谱误差；自然饱和峰没有独立真值。Q2接收端气体与原始累计时钟、离线拟合流量不得混用；单位依题面，未完成完整物料平衡。Q3整炉留出检验新炉次迁移，不自动等同按真实生产时间训练部署，附件未给绝对采集与标签发布时间。因果前缀与已部署的实时处理延迟也不是同一项验证。

逐项数值、源码及绘图输入的证据索引保存在同名data_bindings文件。人类作者仍需结合全文核对术语、引用、主张范围与最终稿，这里不生成或确认作者声明、签名或提交状态。
