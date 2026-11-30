"""Assemble the refined analysis from frozen real-data result tables.

This is a Chinese development report, not a contest submission manuscript.
Run only after the named experiments have finished; no models are refitted.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
R=ROOT/'competition/logs/repro/b_refinement_20261126_1011'


def table(headers,rows):
    names={'oxygen':'累计氧','process':'过程16','process2':'过程2','optical':'光谱54',
        'fusion':'融合70','optical93':'光谱93','fusion93_process2':'融合95','fusion93_process16':'融合109',
        'pooled_rows150':'行合并150','pooled_heats150':'炉合并150','experts_mean150':'专家8×150','experts_mean19':'专家8×19',
        'full':'全行','quality_masked':'屏蔽','rows':'行等权','heats':'炉等权',
        'linear':'线性','log_rank8':'对数秩8','positive_integrated':'非负积分','GCV_spline':'GCV样条',
        'GCV_nonnegative':'非负GCV','zero_clock':'零时钟','selected_clock':'所选时钟'}
    fmt=lambda value:names.get(str(value),str(value))
    return '\n'.join(['| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|']+
                     ['| '+' | '.join(map(fmt,r))+' |' for r in rows])


def read(run,name='macro_metrics.csv'):
    return pd.read_csv(R/run/name)


def build():
    spec=read('spectral_blocks_v2');counter=read('counter_nested_v1');gas=read('gas_offline_v1')
    main=read('causal_coarse_v1');bank=read('featurebank93_v1');horizon=read('common_horizon_v1')
    clock=read('clock_expanded_v2');fusion=read('fusion_fixed_v1')
    onset=read('onset_local_v1','onset_macro.csv');blind=read('blind_candidates_v1','prediction_summary.csv')
    blind_oxygen=read('blind_oxygen_v1','prediction_summary.csv')
    sat_budget=read('saturation_budget_v1','budget_metrics.csv')
    runtime=json.loads((R/'runtime_optical93_v1/run.json').read_text(encoding='utf8'))
    saturation=json.loads((R/'spectral_blocks_v2/fit_diagnostics.json').read_text(encoding='utf8'))
    q1rows=[]
    for axis,lab in [('time','时间块'),('wavelength','波长块')]:
        for method in ['linear','PCHIP','log_rank8']:
            row=spec[(spec.protocol=='original_protocol')&(spec.axis==axis)&(spec.method==method)&(spec.scored=='all_observed')].iloc[0]
            q1rows.append([lab,method,f'{row.relative_l2:.6f}',f'{row.rmse:.2f}'])
    counterrows=[[r.model,f'{r.rmse_m3:.4f}',f'{r.mae_m3:.4f}'] for r in counter.itertuples()]
    gasrows=[[r.gas,r.model,f'{r.rmse:.5f}',f'{r.mae:.5f}'] for r in gas.itertuples()]
    onsetrows=[]
    for threshold in [.5,1,2,3,5]:
        part=onset[(onset.origin_s==10)&(onset.threshold_m3_s==threshold)].set_index('model')
        onsetrows.append([threshold]+[f'{part.loc[m,"mae_s"]:.3f}' for m in ['constant','progress','offset_progress']])
    clockrows=[]
    for model in ['zero_clock','selected_clock']:
        part=clock[(clock.model==model)&(clock.evaluation=='full')].set_index('gas')
        clockrows.append([model,f'{part.loc["CO2","rmse"]:.4f}',f'{part.loc["CO","rmse"]:.4f}'])
    mainrows=[]
    for family,budget in [('HGB','oxygen'),('HGB','process'),('HGB','optical'),('HGB','fusion'),('PLS','optical'),('PLS','fusion')]:
        d=main[(main.study=='main_full_support')&(main.family==family)&(main.budget==budget)&(main.horizon_s==0)&(main.evaluation=='full')].set_index('gas')
        mainrows.append([family,budget,f'{d.loc["CO2","rmse"]:.4f}',f'{d.loc["CO","rmse"]:.4f}',f'{d.loc["CO2","r2"]:.3f}',f'{d.loc["CO","r2"]:.3f}'])
    bankrows=[]
    for budget in ['process2','optical93','fusion93_process2','fusion93_process16']:
        d=bank[(bank.study=='fixed_featurebank93')&(bank.budget==budget)&(bank.evaluation=='full')].set_index('gas')
        bankrows.append([budget,f'{d.loc["CO2","rmse"]:.4f}',f'{d.loc["CO","rmse"]:.4f}',f'{100*d.loc["CO2","absolute_relative_volume_error"]:.2f}%',f'{100*d.loc["CO","absolute_relative_volume_error"]:.2f}%'])
    maskrows=[]
    for study,trainlabel in [('fixed_featurebank93','全行训练'),('fixed_featurebank93_masked_training','屏蔽训练')]:
        for budget in ['process2','fusion93_process2']:
            for setting,evalname in [('full','全区间'),('quality_masked','屏蔽区间')]:
                d=bank[(bank.study==study)&(bank.budget==budget)&(bank.evaluation==setting)].set_index('gas')
                maskrows.append([trainlabel,evalname,budget,f'{d.loc["CO2","rmse"]:.4f}',f'{d.loc["CO","rmse"]:.4f}'])
    hrows=[]
    for H in [0,10,20,30,40,60]:
        vals=[]
        for budget in ['optical','process','fusion']:
            d=horizon[(horizon.horizon_s==H)&(horizon.budget==budget)&(horizon.evaluation=='full')].set_index('gas')
            vals.extend([f'{d.loc["CO2","rmse"]:.3f}',f'{d.loc["CO","rmse"]:.3f}'])
        hrows.append([H]+vals)
    fusionrows=[]
    for budget in ['oxygen','process2','optical93','fusion93_process2']:
        for strategy in ['pooled_rows150','pooled_heats150','experts_mean150','experts_mean19']:
            d=fusion[(fusion.budget==budget)&(fusion.strategy==strategy)&(fusion.evaluation=='full')].set_index('gas')
            fusionrows.append([budget,strategy,f'{d.loc["CO2","rmse"]:.4f}',f'{d.loc["CO","rmse"]:.4f}',f'{100*d.loc["CO2","absolute_relative_volume_error"]:.2f}%',f'{100*d.loc["CO","absolute_relative_volume_error"]:.2f}%'])
    blindrows=[[r.budget,r.training_policy,int(r.training_rows),f'{r.co2_window_pred_volume_m3:.1f}',f'{r.co_window_pred_volume_m3:.1f}'] for r in blind.itertuples()]
    oxygenrows=[[r.weighting,r.training_policy,int(r.training_rows),f'{r.co2_window_pred_volume_m3:.1f}',f'{r.co_window_pred_volume_m3:.1f}'] for r in blind_oxygen.itertuples()]
    satrows=[]
    for (heat,case),part in sat_budget.groupby(['heat','case'],sort=False):
        part=part.set_index('budget');kind='自然平台' if case=='natural' else '人工上限'+case.split('_')[1]
        satrows.append([heat,kind]+[f'{part.loc[b,"max_to_cap"]:.2f}' for b in [20,100,300]]+
            ['未知' if case=='natural' else '/'.join(f'{part.loc[b,"clipped_only_relative_l2"]:.3f}' for b in [20,100,300])])
    text=r'''# 2026 APMCM B 题：逐问深化分析与验证报告

2026-11-26，北京时间。本报告整合用户转交的 Claude 分析、原题重读、独立代码检查及本项目真实数据实验，回答模型如何定义、怎样实现、什么结果成立、什么问题尚未解决。它是分析与开发证据，不是最终英文参赛论文，也未宣称完成全部正式图件和提交材料。当前两小时工作窗为 13:11:22—15:11:22；实际结束状态以本轮会话记录为准。

## 1. 三问的任务与当前判断

三问应以“保留测量结构的连续重建—区分过程进度与传感器时延—新炉次实时软测量”组织。Q1 的离线曲面适合积分、可视化和测量分析；Q3 必须重新构造只使用当前及过去信息的在线表示。两者共享单位、波长和质量规则，不能直接共享使用未来数据的时间平滑结果。

| 子问题 | 要交付的答案 | 本轮实质进展 | 当前方法取舍 |
|---|---|---|---|
| Q1 | 去异常、连续函数、十炉三维光谱 | 相同时间块/波长块下比较三种重建；补充人工削顶与收敛诊断 | 线性为保守默认；PCHIP 为保形对照；低秩仅保留有明确边界的候选 |
| Q2 | 六类连续曲线、四项供氧关系、流量相关时延 | 嵌套遮块供氧重建；烟气非负函数与精确积分；固定起点事件预测；局部动力学和扩展时钟 | 非负流率及积分保证供氧一致性；起始进度规律有预测证据，纯输运时延仍未唯一识别 |
| Q3 | 实时烟气预测、跨炉整合、附件1应用 | 两套因果特征、九次整炉留出、同目标提前期扫描、明确预算融合、十个盲炉候选 | 累计供氧是强基线；必须保留纯光谱答题版本；融合收益按指标和炉次报告 |

本轮没有找到足以支持“光谱无用”“非线性必不可少”“约23 s就是物理输运时延”或“低秩全面优于局部插值”的证据。每个否定都有具体适用范围：这里只比较九个有标签炉次、所列特征、两个模型族和固定开发协议。

## 2. 先固定数据事实

### 2.1 题面定义与训练划分

已逐页重读用户提供的四页英文题面。题面把名为 concentration 的两列明确定义为瞬时体积流量，单位为 $\mathrm{m^3/s}$；累计供氧为 $\mathrm{m^3}$。因此以下气体积分单位为 $\mathrm{m^3}$。不能先猜成百分比，再将时间积分写成体积。当前缺少完整温压条件、其他气流及氧源，尚不能据数量级完成闭合物料衡算。

十炉共有 13,589 行，每行2047个光谱通道。附件1、6B03205有1479行，观测时间0—739 s；用户已明确确认它是待预测炉次，全零烟气列是占位标签。其余九炉共12,110行用于监督研究。附件1可参与无标签光谱重建，不能用于监督训练、参数选择或真实准确率评分。题面没有单独指定这一盲炉用途，来源须归于用户补充信息。

序号与时钟统一为 $t_i=0.5(i-1)$ s，首条记录为0 s。短炉的记录窗口不是采样率改变的证据；未知的最终时长、最终供氧及未来峰值不作为实时特征。

### 2.2 波长与饱和

附件1—4的波长范围为340.535—1027.963 nm，附件5—10为339.390—1023.303 nm。约0.3360/0.3343 nm是平均间距，实际坐标并非严格等间隔。Q1保留各炉原轴；跨炉特征按实际波长定义共同波段或波段积分，不按列号拼接，也不在没有观测的波段外推。

两组候选谱峰位置有偏移，值得作仪器校准检查，但不能仅凭形状将它们当作已知无偏的原子谱线标尺。完整测试炉的事后峰位若用于在线校准，会改变实际可得信息，须另定义可提前取得的标定流程。

65535平台按疑似量程截尾单列；在量程截尾假设下，真值至少不低于记录上限。不能将其当孤立异常删除，也不能把不可观测峰高称为精确恢复。附件5/6/9/10的65535点数分别为4168/5805/2110/2273；764—772 nm内只有245/736/268/185，约占6%—13%。因而“饱和主要集中于钾双线”的概括与完整数据不符，应改为逐波段审计。

进一步按“至少10%通道达到上限”作纯描述性的宽带平台统计，附件5/6/9/10分别只有6/11/4/4帧，却容纳其全部上限点的90.4%/88.3%/84.4%/92.0%；单帧最多988/650/686/706个通道达到上限。上限点很大程度集中于少数宽带高帧，不能仅靠窄线峰模型处理。10%只是此审计的描述口径，不新增删除规则，也不将这些帧全部判为仪器故障。

### 2.3 阶梯保持与两处骤降

供氧和烟气存在重复保持。均匀采样行等权拟合近似按持续时间计损失；仅取更新点等权拟合则重视更新事件。两者目标不同，重复数值不自动说明没有新测量，也不构成独立实验重复。若用更新节点，应保留实际时间、持续时间权重及跳变区间。

附件5零基索引752，即Sequence753、376.0 s；附件7零基索引1435，即Sequence1436、717.5 s，出现烟气骤降和累计供氧大跳。原因未确认，不能直接宣布仪器失效或吹炼结束。本轮主口径保留全部12,110个标签；质量敏感性分别屏蔽从上述位置起的23和120行，保留11,967行。区分“全行训练/全区间评分”“全行训练/屏蔽评分”“屏蔽训练/屏蔽评分”。提前期为正时，掩码作用于目标接收时刻，输入历史和物理时间不压缩。

Claude与本项目十炉NPZ的光谱、波长、供氧及两气体五类数值已逐元素比较，最大绝对差全部为0。后续分数差应首先解释为预处理、支持区间、预算或指标差异，不能归因于输入文件不同。

## 3. Q1：异常识别与连续光谱

### 3.1 异常、宽带瞬态与截尾分开

宽带同时抬升可能包含真实火焰变化，也可能包含仪器增益变化；当前数据不能独立分开。少改动规则先保护这种跨波长一致变化，避免时间Hampel把真实瞬态批量删除。

Claude新版的候选规则值得保留：在对数域用31帧时间中位数估计每帧整体偏移，排除饱和点；扣除整体偏移后，仅当7通道波长邻域和5帧时间邻域的稳健标准化残差都超过6时，才列为孤立异常候选。该处理用于离线Q1，不作为在线Q3的双侧滤波器。其注入召回率只能衡量所设污染机制，不能冒称真实异常检出率；本轮未将外部程序的所有注入数字作为独立复现实测。

正式清洗记录至少包含炉号、Sequence、时间、实际波长、原值、候选理由、替换值及质量规则版本。替换只作用于确认的局部位置，饱和掩码单列；边界窗口不足、整段缺失或不能辨别的瞬态保留标记。应在论文说明异常标签并无独立仪器真值。

### 3.2 默认连续函数

在质量处理后的观测节点上，默认采用先波长后时间的分段线性函数。记单元内权重为 $a=(t-t_i)/(t_{i+1}-t_i)$、$b=(\lambda-\lambda_j)/(\lambda_{j+1}-\lambda_j)$，则

$$
F(t,\lambda)=(1-a)(1-b)\widetilde I_{ij}
+a(1-b)\widetilde I_{i+1,j}
+(1-a)b\widetilde I_{i,j+1}
+ab\widetilde I_{i+1,j+1}.
$$

该函数连续、节点值可追溯、非负输入下不产生负强度；一阶导数可不连续。若题意只要求连续，不能把“更光滑”自动等同于“更准确”。需要指定单轴上一阶连续时可给PCHIP对照，按实际坐标且禁止范围外外推；先波长后时间的顺序PCHIP不据此保证二维全局一阶连续。加密曲面只用于显示和计算，不增加0.5 s采样本来没有的闪烁信息。

### 3.3 低秩候选的精确定义

本轮独立定义对数秩8原型，未声称逐行复现Claude的其他秩数或原强度算法。令 $Y=\log(1+I/I_{\mathrm{ref}})$，$I_{\mathrm{ref}}$ 为一个原始强度记录单位。只用保留且非饱和的观测估计逐帧亮度 $b_i$ 与列中心 $\mu_j$，残差近似为

$$Y_{ij}-b_i-\mu_j\simeq(A V)_{ij},\qquad \operatorname{rank}(AV)\le8.$$

饱和节点在迭代中使用下界约束，最多20次、相对填充值变化阈值 $10^{-5}$。最后在仍可见的饱和节点投影到至少65535；因此称为“秩8重建加约束修正”，不声称最终整矩阵仍严格秩8。若某保留列完全饱和而无可识别的中心，明确返回不可识别，不填造列中心。

时间块隐藏时先删除整行，再估亮度、中心和低秩因子，对亮度与时间系数按真实时间线性插值；波长块隐藏时先删除整列，对列中心和载荷按实际波长插值。隐藏块及其饱和标记均不进入拟合、中心化或最终投影。只重建两侧有保留节点的内部缺口。

### 3.4 同协议遮块结果与取舍

原协议每炉设置九个时间缺口：长度2/4/10点、中心约20%/50%/80%；另在约403/600/800 nm附近各遮10个连续通道。相同隐藏点分别由三种方法预测。各案例先算误差，炉内平均后再对十炉等权平均；表中的相对L2和RMSE使用同一案例协议，量纲不同。

@@Q1@@

低秩在时间块平均相对L2上的差别很小，在波长块上有所降低，但两类RMSE均高于线性。不能只选其中一个指标宣布全面胜出。时间块难度显著高于窄波长块，说明已观测谱形的局部补全与缺失闪烁时间细节是不同问题。正式比较应另报告未饱和隐藏值，饱和记录本身并非其未知峰高真值。

本轮原协议加外部索引协议共150次低秩拟合，其中91次达到20次预算仍未满足停止阈值。所有最终可见饱和下界均满足，但这只是约束检查，不是数值收敛或峰高正确性的证明。该预算候选不宜作为精确饱和峰主结果。

人工削顶在附件1、3原可见数据上，以各自最大值35%/50%为人为上限。该原型在被削顶点上的相对L2为0.101—0.202，直接保留人为上限为0.167—0.313；四例均改善，但四例也均未在20次内收敛。它支持进一步研究截尾约束，不支持将附件5外推到约 $1.2\times10^5$ 的峰高当成已测值。以上指标与另一实现的误差定义不同，不能把数字直接混排。

为区分模型问题与20次预算不足，固定上述四人工案例及附件5、6自然平台，沿同一模型轨迹记录20/100/300次。20次输出与原批准实现逐元素完全一致；到300次六例仍未达停止阈值，最终下界违反数均为0。下表中间三列为“最大推断值/该例量程”，末列为人工削顶点在三个预算下的相对L2，按20/100/300次排列。

@@SATBUDGET@@

附件6的最大推断值从约 $1.48\times10^5$ 增至 $2.58\times10^6$，为原量程约39.4倍；非饱和观测拟合误差并没有同步大幅变化。人工案例有的改善、有的恶化，说明仅靠下界和低秩的这套补全迭代未稳定确定峰高。不能将算法峰高漂移当真实火焰强度变化，也不能只延长迭代后宣称恢复成功。当前关闭该原型的峰高点估计解释；若后续引入额外正则或校准，需说明依据并重新验证，不能据此否定所有低秩方法。

![Q1相同遮块协议](competition/figures/b_refinement_20261126/B_REF_Q1.png){width=180mm}

图Q1：各炉相同隐藏块下的相对L2；同一附件内轻微水平错位只用于区分方法。主图保留所有原始隐藏记录，包括上限观测。低秩为固定预算原型，完整收敛与RMSE信息见正文。图不含无依据的置信区间。

### 3.5 Q1正式交付细节

十炉三维图应由同一已定义的连续函数在各自原始波长范围求值，保留原始单位、统一视角和可读坐标；各炉时间轴按自己的真实记录窗口。饱和区域加标记，主图不将推断峰高与可见观测混成同一种证据。另给局部异常前后对照和原值—修复审计表。当前本轮完成了方法比较图，尚未完成十炉最终三维图和全量清洗审计；这两项仍是Q1正式答题必需输出。

## 4. Q2：六类函数、四项关系与时延

### 4.1 供氧采用非负流率及其积分

记累计供氧为 $C_h$，氧枪流量为 $q_h$。采用非负B样条系数

$$q_h(t)=\sum_r a_{hr}B_r(t),\quad a_{hr}\ge0,\qquad
\widehat C_h(t)=C_h(0)+\sum_r a_{hr}\int_0^t B_r(s)\,\mathrm ds.$$

从构造上保证 $q_h\ge0$、累计量非减及 $\mathrm d\widehat C_h/\mathrm dt=q_h$。首个累计读数作为起始值，不将窗口前供氧量强制归零。对保留观测的归一化残差用Huber损失，并对归一化系数的二阶差分加惩罚。尺度只是数值缩放，不解释为已知测量噪声。

具体取仅由保留观测线性补足的安全计数，计算正增量中位数并设 $s_C\ge0.01\ \mathrm{m^3}$，$s_q=s_C/(0.5\ \mathrm s)$，归一化系数 $\xi_r=a_r/s_q$。记积分设计 $(\mathsf M_C)_{ir}=(s_q/s_C)\int_0^{t_i}B_r(s)\,\mathrm ds$、响应 $y_i=(C_i-C_0)/s_C$，实际目标为

$$\min_{\boldsymbol\xi\ge0}\ \frac1n\sum_{i\in\mathcal O}\rho_{1.345}\bigl((\mathsf M_C\boldsymbol\xi)_i-y_i\bigr)
+\frac{\eta}{2m_D}\lVert D_2\boldsymbol\xi\rVert_2^2.$$

$\mathcal O$为保留观测集合、$n=|\mathcal O|$、$D_2$为系数二阶差分、$m_D$为其行数；节点数不足时分母至少取1。Huber阈值1.345与归一化残差对应。IRLS最多30次，相对目标变化阈值 $10^{-7}$；有界最小二乘容差 $10^{-8}$、最多300次。求解失败或IRLS达上限时不接受该流率解释。

算法为IRLS与非负有界最小二乘；求解器返回并检查状态、目标、迭代数和约束。当前匹配遮块实验保存了内层选择、外层误差和采样流量下界，未逐次持久化全部IRLS轨迹；完整诊断应在正式复现输出补齐。内层选择节点间距5/10/20 s与惩罚 $10^{-5}/10^{-3}/10^{-1}$，误差距最小值2%内优先粗节点及强惩罚。外层每炉四个20点缺口、中心20%/40%/60%/80%，内层另在32%/68%设置缺口，先删外层再选参数；隐藏累计值不参与缩放。

@@COUNTER@@

这是十炉、每炉四缺口、先炉内后炉间的平均累计体积插补误差，单位为 $\mathrm{m^3}$。非负积分方法较线性的宏平均RMSE只改善约2%，而附件2、5、6、9等炉不一定更好；主要价值是导数—积分一致性和非负约束。缺口累计量准确不能证明瞬时流量准确，本题没有独立氧枪瞬时流量真值。

### 4.2 烟气非负连续函数与累计体积

完整稳健非负B样条仍是可实施的同族方案；本轮已真实完成的基线是线性、PCHIP与 $g(t)=\max\{0,s(t)\}$，其中 $s$ 为保留观测的GCV平滑样条。下表使用原始0.5 s网格相同的四个20点缺口，不给附件5、7的不同方法不同评分区间。

@@GAS@@

误差单位为 $\mathrm{m^3/s}$。GCV的CO2宏平均误差略低，CO则线性略低；没有支持“一种重建方式同时最好”的结果。不能把这个数值基线写成稳健非负B样条已全部实现。Hampel零标记也不证明数据无异常，需同时检查稳健尺度的精确定义及实际邻域。

对完整观测拟合后，按样条各段实根、结点和原函数分开积分正值区间，定义

$$G_{h,j}(t)=\int_0^t g_{h,j}(s)\,\mathrm ds,\qquad j\in\{2,1\}.$$

已保存分段系数、结点和积分结果，另以0.05 s梯形网格核对；九炉两气体最大体积差约 $7.73\times10^{-4}\ \mathrm{m^3}$。这是同一拟合函数的数值积分一致性，不是实际排放误差。与已检查的离线供氧曲线连接后，六类量 $q,C,g_2,g_1,G_2,G_1$ 可从保存表中绘制。附件1的气体函数只能标为Q3预测，不拟合零占位。

### 4.3 四项供氧关系怎样分析

首先在接收端原时间轴保留四条参数关系 $(C,g_2)$、$(C,g_1)$、$(C,G_2)$、$(C,G_1)$；本节数值表的 $C$ 采用与离线 $q$严格配对的 $\widehat C$，与§4.6在线计数时钟分开。累计供氧有平台时，参数曲线可以保留多值，不强求 $C^{-1}$。同钟且 $q>0$ 的区间才有

$$\frac{\mathrm dG_j}{\mathrm dC}=\frac{g_j}{q}.$$

它解释的是气体窗口积分相对供氧进度的局部斜率；不等于闭合化学计量或氧原子守恒率。

完整口径下，九炉Pearson相关范围为：CO2流量−0.199—0.249，CO流量0.537—0.930，累计CO2体积0.992—0.999，累计CO体积0.958—0.985。质量屏蔽后CO2为−0.020—0.249、CO为0.796—0.930。此前约0.8以上的CO相关范围对应尾段屏蔽，不能冒称完整数据结果。

累计量同为随进度上升，相关很高不独立证明供氧造成排放的线性机制。主阶段斜率分别在600—2800、800—2400、1000—2200 $\mathrm{m^3}$报告，避免只取最有利区间。附件5的较低气体/氧进度斜率与高流量有关联，但除以流量并不保证跨炉严格反比；原始窗口、反应阶段与未知总气流也会影响结果。

### 4.4 起始进度规律：改成真正的固定起点预测

Claude事件法提出“供氧进度比固定时间更稳定”，这是本轮最值得检验的线索。但其代码以 $\bar q=C(t_{\mathrm{on}})/t_{\mathrm{on}}$ 构造平均流量后，再拟合 $t_{\mathrm{on}}$ 对 $1/\bar q$，两边共享待解释的起始时刻。这样的反比斜率不能单独作为独立物理证据。利用留出炉整条供氧曲线事后查阈值，可以用于进度触发识别，不能冒充在固定早期时刻提前报出未来到达时间。

本轮改为：在固定起点10 s，只用0—10 s原始累计供氧的带截距OLS斜率估 $q_{\mathrm{early}}$；用其余八炉拟合等炉平方时间残差，预测留出炉

$$\widehat t_{\mathrm{on}}=k_{\mathrm{on}}/q_{\mathrm{early}},\qquad
\widehat t_{\mathrm{on}}=\tau_{\mathrm{on}}+k_{\mathrm{on}}/q_{\mathrm{early}},\quad
\tau_{\mathrm{on}},k_{\mathrm{on}}\ge0.$$

固定时间基线为训练炉起始时刻均值。起始定义是原始CO2首次达到或超过阈值，保留0.5 s离散定义。九次整炉留出MAE如下，单位s。

@@ONSET@@

阈值1时，纯进度规则约2.93 s，固定时间约7.69 s；高流量附件5被留出时，纯进度误差约−1.78 s，固定时间约+31.38 s。增加自由常数项反而不稳定：该折常数加反比模型误差约+17.35 s。不能由较简单模型更稳就断言真实物理常数项恰为0。

5 s与15 s起点、多个阈值的全表均保留。$k_{\mathrm{on}}$是所定阈值下的经验起始进度参数，与下节时钟的 $k$ 不强制相等。阈值不同、反应起始和管道输运混合，不能把109—133 $\mathrm{m^3}$直接称物理输运体积置信区间。只有一个高流量炉，跨炉外推仍需单列。

### 4.5 局部一阶动力学为何尚未识别纯时延

为检查80—90 s附近的输入变化，使用已保存的离线非负供氧流率作事后诊断。候选驱动满足

$$\frac{\mathrm dr(v)}{\mathrm dv}=\frac{q(v-\tau_{\mathrm{loc}})-r(v)}{T_m},\quad T_m>0,$$

并用线性或二次基线趋势、驱动增益和初态指数项拟合气体。积分从80 s开始，固定 $r(80)=0$，自由指数系数承担初态差异；统一拟合100—220 s。$T_m=0$时直接采用移后输入，不再放指数项。候选 $\tau_{\mathrm{loc}}=0,5,\ldots,80$ s，$T_m=0,2,5,10,20,40,60$ s。全部候选在同一接收窗口求残差，完整保存秩与条件数。

不少拟合相对纯趋势基线有较大样本内残差下降，但延迟、增益符号和时间常数依赖趋势形式，$T_m$也常贴60 s上界。例如附件3的CO2延迟从线性趋势35 s变为二次趋势80 s，附件5从0 s变为70 s。输入台阶、反应阶段趋势和仪表低通目前不能稳定分离。该诊断有助于排除过强的物理主张，不能取最好看的局部网格最小值作为真实管路延迟。

![起始预测与局部时延敏感性](competition/figures/b_refinement_20261126/B_REF_Q2.png){width=180mm}

图Q2：左为固定10 s起点的九炉等权起始MAE；右为相同局部窗口在两种趋势下的最佳延迟，CO2与CO分别9点。贴边与模型依赖不能解释成统计置信区间。

### 4.6 累计供氧进度时钟：扩展搜索后仍贴边

这里单独记 $C_h^{\mathrm a}(t)$ 为原始非减供氧计数在已有记录之间的分段线性可用时钟；它区别于§4.1使用整炉观测拟合的离线 $\widehat C_h(t)$。在线候选时钟不用离线样条，区间平均流量也按此原始计数进度定义，不能与离线平滑流量混称。接收时刻为 $v$，源状态候选时刻为

$$u_h(v)=(C_h^{\mathrm a})^{-1}\!\bigl(C_h^{\mathrm a}(v-\tau_0)-k\bigr),\qquad
\boldsymbol g_h(v)\simeq m_\beta\bigl(\boldsymbol s_h(u_h(v))\bigr).$$

广义逆按首次达到累计体积取值；$k=0$时直接取 $u=v-\tau_0$，不让累计量平台额外引入假滞后。源历史不足就排除校准对，不能钳到首帧。校准接收时刻只利用该时刻及以前记录；非网格光谱括点不得晚于当前接收时刻。

恒定流量时得到 $v-u=\tau_0+k/q$；时变时按 $\bar q_h^{\mathrm a}=k/(v-\tau_0-u)$ 定义区间平均进度流量，$k=0$时不计算0/0。它不是任意当前瞬时流量。$k$是有效供氧进度体积，不自动等于真实烟道容积。光谱前向映射固定8成分PLS，不用长历史窗口任意吸收时移。

一个简化情形说明其识别困难：若恒定流量下 $g_h(t)=F(q_ht-k)$，而反应函数 $F$也未知，则令 $k'=k+d$、$F'(x)=F(x+d)$，观测完全不变。因此没有额外源时刻标尺时，进度平移可被未知反应曲线吸收。这是恒流简化模型的歧义构造，不冒称对本题全部变流量数据的不可识别性定理。

扩展网格为 $\tau_0=0,10,20,30$ s、$k=0,50,100,150,250,400$ $\mathrm{m^3}$，全部24候选共用9,617个接收标签并要求源历史至少10 s。每次外留一炉，仅由八训练炉的3组内层误差选参数。

@@CLOCK@@

表中为相同扩展支持上的宏平均RMSE，单位 $\mathrm{m^3/s}$。选时钟后CO2略改善，CO略变差；与前一小网格支持不同，不能跨表直接归因于搜索变好。九折中7折的 $k$ 仍达400上界，8折的 $\tau_0$ 达30 s上界，5%近优候选数为4—21。扩大网格并未得到唯一、稳定的物理解释，应停止把某组最小值当作真实时延点估计。

旧300次PLS上限曾产生收敛警告，原运行保留。数值预算独立审查后改为2000次、相同 $10^{-6}$ 容差并将收敛警告转成异常；完整重跑666次PLS，最大323次，全部成功。数值收敛已解决，但参数可识别性仍未解决；两者不能混为一谈。

时间对齐后的输出是“接收端流率尺度的源状态代理”。没有运输增益、参考温压及时间变换依据时，不能将重采样曲线直接按源时间积分冒称炉口守恒排放。Q2累计体积始终在原始接收时间轴积分。

## 5. Q3：新炉次可用的实时预测

### 5.1 任务定义与因果处理

统一写为

$$\widehat{\boldsymbol g}_h(t+H)=f_\theta(\boldsymbol\phi_h(t),\boldsymbol p_h(t)).$$

$\boldsymbol\phi$只由当前与过去光谱构造，$\boldsymbol p$为声明增加的过程输入；纯光谱版本去掉后者。$H=0$为当前接收读数软测量，$H>0$为固定提前期预测。无独立源气体真值时，不称它已经恢复真实炉内状态。

单侧指数平均使用

$$z_i=(1-\alpha)z_{i-1}+\alpha x_i,\quad
\alpha=1-\exp(-0.5/T_f),\quad z_0=x_0.$$

$T_f$为特征记忆常数，不等同于物理时延，不能据它识别输运时间；$T_f=0$表示不滤波。每炉重置状态。所有特征通过未来扰动与截断前缀不变性检查，误差为0。Q1全炉SVD、双侧时间中值、未来峰值与最终总量均不进入在线特征。

### 5.2 两套特征的定义和用途

**54维主协议。** 共同区间341—1023 nm划为43个约16 nm箱，按原坐标分段线性强度精确积分后除以箱宽。箱对数、亮度和两个带对比按候选 $T_f=0/5/15/60$ s滤波。特征包括43维去亮度谱形、行均值/标准差、滤波亮度、764—772与586—592 nm的对数带强度比、宽带颜色、原始亮度、60 s亮度、相对历史最大亮度回落及当前三个饱和比例。带比是光强指标，不能称元素浓度比。

**93维外部结构对照。** 41个350—1006 nm的16 nm箱，原生通道均值先做含当前及过去4帧的因果中位数；谱形和三种线带—连续带对数对比各作4/20 s指数平均，再加4/20/60 s亮度、历史亮度回落和4 s饱和数摘要。共93维，参数固定，不依外层成绩再挑滤波。它是对Claude新版特征结构的独立实现，保留其原生箱均值定义，不将其与54维积分特征的差额全部解释成某一个模块作用。

过程16维包含当前相对时间、累计供氧、过去4/10 s单侧平均流量，以及0/2/5/10 s历史摘要；过程2维只有当前累计供氧和过去10 s平均流量。另设仅累计供氧的1维基线。起始不足10 s使用已有跨度，首条斜率为0，不读取未来供氧。

### 5.3 模型、选参与评分

只保留PLS与HGB两个模型族。PLS为多输出回归，成分4/8/12；HGB按两个气体分别建模，固定150轮、学习率0.05、最多7叶、每叶至少50行、L2正则1、关闭early stopping、种子20261126。54维协议在外层每个八炉训练集内，以3组内层验证选择滤波；PLS同时选成分。内层每气体MAE除相应内层训练标准差后平均，各验证炉等权。93维协议仅比较固定特征和信息预算，不再次调参。

外层九次整炉留出，完整原始标签为主。原始预测保留，统一取 $\max(0,\widehat g)$ 后评分；不对某模型单独使用起始门控。逐炉报告MAE、RMSE、R²、负原始预测比例和窗口体积误差，再等炉宏平均。R²随目标支持区间变化，不能用不同区间的R²差直接推断方法收益。体积误差先按各炉同一接收窗口计算相对误差，再等炉平均，不与合并体积的比值混用。

### 5.4 完整区间的主要结果

下表为 $H=0$、九炉全12,110行、逐炉指标等权平均。RMSE单位为 $\mathrm{m^3/s}$；两个R²列也是逐炉R²均值。

@@MAIN@@

在当前54维协议中，仅累计供氧强于所测光谱、过程16维和融合版本。增加输入不保证有限样本下泛化更好；该结果不能写成光谱必定提升稳健性。PLS表现较差也不能推出所有线性模型或所有线性特征都不可用。

93维固定特征对照如下。窗口误差为逐炉绝对相对体积误差的均值。

@@BANK@@

93维纯光谱优于54维纯光谱，但与过程2维相比仍弱；两个融合版本没有同时改善点态误差和体积误差。因此“最终统一采用光谱+供氧HGB并称最优”尚无证据。直接回答光谱预测要求时应给93维纯光谱版本及其真实局限；以工程预测准确性为目标时，另报供氧基线和融合敏感性，明确增加了输入。

逐炉配对显示，完整口径下融合95维相对仅累计供氧，在CO2的2/9炉、CO的4/9炉降低RMSE；宏平均差仍分别为+0.422/+0.855 $\mathrm{m^3/s}$。固定已有外留预测、每次只从评分汇总中删一炉，八炉平均差的范围分别为+0.269—+0.551、+0.548—+1.130，方向均未反转。该分析不重新拟合模型，只是既有预测的描述性影响检查，不是置信区间、独立测试或删炉后的新泛化评估；完整九炉结果始终为主。

### 5.5 尾段质量情景必须配对呈现

@@MASK@@

表为两气体RMSE。屏蔽困难标签后分数降低，不等于清洗确认正确；屏蔽训练也可能改变未屏蔽区间性能。过程2维与融合在屏蔽训练/屏蔽评分下CO2均约1.91，CO仍以过程2维略低。原始全区间结论与质量情景应同时保留，不能选择更有利的口径混成一张“最佳准确率”表。

### 5.6 相同目标下的提前期曲线

每炉统一使用接收时刻 $v\ge60$ s，所有 $H=0/10/20/30/40/60$ s使用同一11,030个原始目标；仅输入时刻改为 $v-H$。滤波常数由H=0训练组选择后冻结，不在各提前期重新挑滤波。重新拟合各H的回归映射；训练均值基线严格相同，核对其曲线完全水平。

@@HORIZON@@

六个数值列依次为每种输入的CO2/CO宏平均RMSE。纯光谱误差总体随H下降，尚无20 s独立最优点；它同时受特征低通相位、反应阶段及任务难度影响，不能用曲线最低点直接估计管道输运延迟。过程/融合的CO总体随提前期变差。共同目标曲线与完整区间主表属于不同评价目标，不能混排R²。

![共同接收目标提前期比较](competition/figures/b_refinement_20261126/B_REF_Q3.png){width=180mm}

图Q3：九炉宏平均RMSE，全部提前期使用相同目标；曲线对应54维光谱、16维过程、二者融合及训练均值。仅累计供氧更强的完整区间基线已在主表明确列出，不能以过程16维曲线替代它宣称击败所有过程基线。

### 5.7 多炉整合：数据、容量和预算写清

全九次外层整炉留出都使用相同八个训练炉和全部原始行。比较合并行等权150轮、合并炉等权150轮、八个单炉专家各150轮后等权平均、八专家各19轮后等权平均。炉等权时，每行权重为 $n/(8n_h)$，每炉总权重相同且全体权重和仍为 $n$，避免正则尺度随归一化任意变化。

150轮专家平均每气体共1200轮，19轮专家共152轮；总轮数接近不等于同算力、同容量或同优化难度。两种预算都保留，不以不同训练下采样造成的分数差宣称整合方案普适优越。全部先平均原始专家预测，再统一非负映射。

@@FUSION@@

上表为全区间宏平均RMSE及窗口绝对相对体积误差；成本和逐炉分数另存。相同 `pooled_rows150` 与此前93维固定特征实验的预测已逐元素核对，差为0。对纯光谱93维，合并行训练的CO2/CO RMSE为3.4834/11.5249，八专家各150轮平均为5.1562/15.4550；对融合2维，合并为2.5257/6.4501，专家为4.2557/8.8718。增加专家总轮数没有消除差距，支持在这些输入下保留合并模型。

仅累计供氧时，合并行训练、合并炉等权、150轮专家平均分别为2.1034/5.5951、2.0261/5.3895、2.1842/6.0598。炉等权在本轮该输入预算下改善了两个气体，但这仍是开发比较。过程2维的专家在CO2上略优于行合并、CO上略差，说明不能把某个输入的融合结论泛化成所有输入。仅一个高流量炉次被外留时属于工况外推，不能通过后验分组或挑折掩盖。

### 5.8 计算耗时与实时性的边界

固定93维纯光谱、九炉12,110行训练的既有HGB模型，在本机按附件1的1479个时间前缀逐条构造特征并预测两个气体。使用保守的前缀重算，尚未缓存5帧中位数和EMA状态。每个前缀特征与既有整炉因果表示的差均为0，预测与已保存盲炉原始输出的最大差为 $7.11\times10^{-15}$。

@@RUNTIME@@

本机为Windows 11、Python 3.12.16、固定4线程，CPU标识和逐帧原始计时均保存。1479次中没有超过0.5 s采样周期的计算，最大值约占周期8.95%。计时包含前缀特征计算与两个模型推理，排除训练、传感器采集、网络/仪器I/O、调度和执行器。它支持本机所给观测长度内的计算可行性，不代表整个工业系统达到硬实时，也不改善已经观察到的预测误差。

## 6. 附件1：候选预测与覆盖诊断

固定93维特征与已有HGB预算，对纯光谱、过程2维、融合2维分别作全行及既定质量掩码训练。没有用附件1零标签或与其他6B炉曲线相似程度选模型，没有硬起始门控。输出包括原始与非负预测、原始接收时钟、模型信息预算及窗口累计体积。

@@BLIND@@

积分窗口为0—739 s，数值单位 $\mathrm{m^3}$，它们是预测窗口体积而非实测总排放。六候选的差异属于方法敏感性，不能当作已校准的预测区间。模型无真值，不能报准确率，也不能因为其他三炉范围不同就判定盲炉预测错误。

边际覆盖诊断采用历史训练各特征0.5%—99.5%分位数，统计当前帧超出边际范围的特征份额；早期另用历史 $t<60$ s参考。盲炉前60 s份额中位数在全历史范围约0.505，按同阶段参考约0.699；60 s以后的全历史中位数为0。附件5同阶段早期约0.645，表明工况阶段覆盖本来就不均匀。该比例不代表错误概率、置信度或联合分布距离，0也不证明不存在分布偏移。

纯光谱候选的预测窗口CO2体积约6510—6863，过程约10488—10489，融合约9501—9545。CO约18376—21575。应将输入预算、开发表现和覆盖边界一起呈现，保留多候选供后续冻结，而非凭未知真值挑一条看起来合理的曲线。

由于历史开发中“仅累计供氧”强于过程2维，本轮另外补齐一维强基线的四候选，避免盲炉表遗漏强基线。HGB参数不变，历史九炉按行/炉等权，各列全行/屏蔽训练。该补充不依赖盲标签或预测形状选择。

@@BLINDOXYGEN@@

上表同为0—739 s预测窗口体积，单位 $\mathrm{m^3}$；它是额外信息预算对照，不替代纯光谱答题版本。十个总候选均无真实准确率。四个供氧基线的CO2约10275—10351、CO约21077—21090；供氧与纯光谱之间的体积差远大于供氧四候选的内部差，提示最终部署结论需要新增炉次或盲炉真值验证。

## 7. 如何吸收Claude分析及收紧结论

| 分析线索 | 本轮判断与处理 |
|---|---|
| 保护宽带闪烁，双方向识别孤立异常 | 保留；仪器增益与火焰变化仍未独立分开，不能把候选数当真实噪点数 |
| 饱和点按截尾，不直接删除 | 保留；修正“全是钾线饱和”，检查最终下界与迭代收敛 |
| 原始光谱单侧特征 | 保留；新版已因果化，不能继续用旧离线重构泄漏批评新版 |
| 非负流率加积分重建累计氧 | 保留；同缺口嵌套验证显示误差优势较小，主要保证结构一致性 |
| 起始时间随供氧流量约成反比 | 固定10 s起点后仍有预测证据；由起始时刻反算平均流量的代数耦合须剔除 |
| 117立方米对应唯一输运体积 | 不采纳；反应起始与输运混合，阈值和工况覆盖限制仍在 |
| 台阶能分离纯延迟与混合时间 | 已作局部剖面，趋势敏感与边界命中未解除，暂不声称识别成功 |
| 累计氧是主要预测量 | 在本轮协议中得到支持；仍须提供直接回答光谱任务的版本 |
| 光谱必定提升最差炉稳健性 | 当前不同特征/质量情景并不一致，改为逐炉报告，不作普遍保证 |
| 光谱融合全局优于专家平均 | 按相同数据、明确轮数和实际成本重测，结论限制于对应输入预算 |
| 烟气更像百分比 | 不采用；题面已明确体积流量，不因数量级另改单位 |

新的主线应是“测量机制约束下的连续函数和可迁移软测量”，把可以验证的经验进度预测与尚不能分开的物理时延明确区分。负面结果直接解释模型边界，不以更复杂算法填补不存在的物理真值。

## 8. 正式实施与论文细化顺序

1. 冻结数据合同、输入哈希、原始全区间及质量敏感性两套口径；保留附件1无标签隔离。
2. 冻结少改动异常规则，补齐十炉审计表和原轴连续函数；完成十张MATLAB三维图、局部保峰图及饱和区标记。
3. 将已验证的供氧非负积分函数、九炉烟气函数和四类供氧关系统一输出，补齐按供氧体积分箱、阶段斜率及六类MATLAB曲线。气体重建默认选择须按实际任务和误差取舍声明，不能写“全都最好”。
4. 时延结论以固定起点进度预测为实证核心；局部动力学和时钟剖面保留为识别边界。继续扩大网格只有在新增激励、标定或先验有依据时才有意义，不再机械追逐边界。
5. Q3保留纯光谱与强供氧基线，融合按实际结果报告；冻结结构后，不再用同九炉反复选“最终测试最好”的配置。若获得新炉次或盲炉真值，再做真正追加验证。
6. 附件1候选输出已完成；最终提交采用的预测口径需与正文模型一致。额外零起始门控、批次校准或不确定区间若以后新增，须先给可得信息和训练内规则，不能事后按盲炉形状修饰。
7. 把图件嵌入正式英文稿后再按最终纸面尺寸复核。当前三幅方法比较图已有MATLAB源码和输入；完整十炉图、完整正式论文、P2及最终提交检查仍未完成。

## 9. 证据、复现与解释边界

本轮结果根目录记为R：`competition/logs/repro/b_refinement_20261126_1011/`；前轮已验证基础记为P：`competition/logs/repro/b_preparation_20261126/`。表格均由保存CSV读取生成，未手工补造结果。

| 内容 | 主要证据目录/文件 | 计算入口 |
|---|---|---|
| 题面单位、数据合同 | P/reading_notes.md、data_audit.json | 原题逐页读取、逐文件审计 |
| 相同数据确认 | R/external_input_comparison.json | 五字段逐元素及哈希比较 |
| 上限时空分布及插值结构反例 | R/saturation_locations.json、qa | refinement_measurement_audit.py |
| Q1同协议比较与截尾 | R/spectral_blocks_v2 | refinement_spectra.py |
| 六案例饱和预算检查 | R/saturation_budget_v1 | refinement_saturation_budget.py |
| 供氧嵌套遮块 | R/counter_nested_v1 | refinement_counter.py |
| 烟气连续函数、积分与关系 | R/gas_offline_v1 | refinement_gas.py |
| 起始事件与局部动力学 | R/onset_local_v1 | refinement_dynamics.py |
| 扩展进度时钟 | R/clock_expanded_v2 | refinement_clock.py |
| 因果54维及共同目标提前期 | R/causal_coarse_v1、common_horizon_v1 | refinement_prediction.py |
| 固定93维特征 | R/featurebank93_v1 | refinement_featurebank.py |
| 明确预算多炉整合 | R/fusion_fixed_v1 | refinement_fusion.py |
| 配对炉次描述性影响 | R/paired_heat_influence | refinement_influence.py |
| 保守前缀推理耗时 | R/runtime_optical93_v1 | refinement_runtime.py |
| 盲炉候选与强基线 | R/blind_candidates_v1、blind_oxygen_v1 | refinement_blind.py、refinement_blind_oxygen.py |
| 独立数值回放 | R/refinement_output_audit.json及qa | refinement_audit.py等 |
| 三幅MATLAB比较图 | competition/figures/b_refinement_20261126 | plot_refinement_evidence.m |

全部Python入口使用项目 `.venv/Scripts/python.exe`；没有新增软件或安装依赖。绘图在MATLAB R2026b执行，输入CSV、`.m`、SVG/PNG/PDF、灰度图和逐图记录均保留。数值表的独立回放不等于再拟合全部模型，也不等于正式论文图件已完成嵌入验收。

方法来源：原题及用户补充信息；用户转交Claude文本和本机只读脚本；前轮已保存的SciPy PCHIP/GCV、scikit-learn PLS/分组验证/数据泄漏官方文档，访问及哈希见P/sources。Wold等2001年PLS论文只核对了书目信息，不冒称全文审读。外部代码未作为shell授权执行，其方案经独立实现与固定协议核对。

九个有标签炉被反复用于开发，嵌套分组仅控制各固定实验内调参，不能消除跨实验结构选择偏差。没有独立炉口气体真值、没有无噪光谱或瞬时氧枪真值、只有一个高流量炉。结论严格限于这些可观测对象和验证目标；未做的校准、真实不确定性覆盖或正式图件不写成已完成研究。
'''
    replacements={
      '@@Q1@@':table(['缺口','方法','宏平均相对L2','宏平均RMSE'],q1rows),
      '@@SATBUDGET@@':table(['炉号','案例','20次峰比','100次峰比','300次峰比','人工相对L2三预算'],satrows),
      '@@RUNTIME@@':table(['单帧计算统计','耗时/ms'],[[label,f'{1000*runtime[key]:.3f}'] for label,key in [('首次','first_frame_seconds'),('中位数','median_seconds'),('P95','p95_seconds'),('最大值','maximum_seconds')]]),
      '@@COUNTER@@':table(['方法','累计量RMSE','累计量MAE'],counterrows),
      '@@GAS@@':table(['气体','方法','RMSE','MAE'],gasrows),
      '@@ONSET@@':table(['阈值/(m³/s)','固定时间','纯进度/流量','常数+进度/流量'],onsetrows),
      '@@CLOCK@@':table(['时钟','CO2 RMSE','CO RMSE'],clockrows),
      '@@MAIN@@':table(['模型','输入','CO2 RMSE','CO RMSE','CO2 R²','CO R²'],mainrows),
      '@@BANK@@':table(['固定输入','CO2 RMSE','CO RMSE','CO2体积误差','CO体积误差'],bankrows),
      '@@MASK@@':table(['训练','评分','输入','CO2 RMSE','CO RMSE'],maskrows),
      '@@HORIZON@@':table(['H/s','光谱CO2','光谱CO','过程CO2','过程CO','融合CO2','融合CO'],hrows),
      '@@FUSION@@':table(['输入','策略','CO2 RMSE','CO RMSE','CO2体积误差','CO体积误差'],fusionrows),
      '@@BLIND@@':table(['输入','训练口径','训练行数','预测CO2体积','预测CO体积'],blindrows),
      '@@BLINDOXYGEN@@':table(['权重','训练口径','训练行数','预测CO2体积','预测CO体积'],oxygenrows)}
    for key,value in replacements.items():text=text.replace(key,value)
    if '@@' in text:raise AssertionError('Unresolved report placeholder')
    (ROOT/'题目分析报告.md').write_text(text,encoding='utf8',newline='\n')
    source_files=sorted({*R.glob('*/macro_metrics.csv'),*R.glob('blind*/prediction_summary.csv'),
        R/'saturation_budget_v1/budget_metrics.csv',R/'spectral_blocks_v2/artificial_clipping.json',
        R/'spectral_blocks_v2/fit_diagnostics.json',R/'onset_local_v1/onset_macro.csv',
        R/'onset_local_v1/onset_predictions.csv',R/'onset_local_v1/local_profile_summary.csv',
        R/'gas_offline_v1/integration_checks.csv',R/'gas_offline_v1/oxygen_relations.csv',
        R/'gas_offline_v1/stage_slopes.csv',R/'paired_heat_influence/summary.json',
        R/'saturation_locations.json',R/'external_input_comparison.json',
        R/'clock_expanded_v2/run.json',R/'clock_expanded_v2/choices.json',R/'runtime_optical93_v1/run.json'})
    manifest=dict(report='题目分析报告.md',sha256=hashlib.sha256(text.encode()).hexdigest(),
        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        inputs=[dict(path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in source_files])
    (R/'report_inputs.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'status':'assembled','characters':len(text),'sha256':manifest['sha256']},ensure_ascii=False))


if __name__=='__main__':build()
