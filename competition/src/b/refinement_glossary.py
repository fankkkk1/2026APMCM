"""Write the integrated, stable notation table for the refinement report."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]

TEXT=r'''# B题术语、符号与评价口径

2026-11-26。与《题目分析报告》本轮整合版配套。符号一符一义；源状态和时延属于模型推定，不能当作独立测量。原表整合前版本已保存在本轮证据目录的snapshots。

## 1. 数据与光谱重建

| 中文术语 / English | 符号 | 定义与单位 | 使用边界 |
|---|---|---|---|
| 炉次 / heat | $h$ | 一次转炉过程的独立分组 | 采样行不是独立炉次 |
| 相对时间 / elapsed time | $t$ | 首条记录0 s、步长0.5 s | 绝对开炉时刻未知 |
| 窗口终点 / window endpoint | $T$ | 文件最后记录时刻，s | 在线不能使用未知最终时长 |
| 原序号 / Sequence | $i$ | 从1开始，$t_i=0.5(i-1)$ s | 零基索引比Sequence小1 |
| 波长 / wavelength | $\lambda$ | 附件实际坐标，nm | 两批非均匀网格不能按列拼接 |
| 观测光强 / observed spectral intensity | $I_h$ | 题面单位 $\mathrm{W/cm^2}$ | 未独立辐射定标，不换称温度 |
| 质量处理光谱 / quality-processed spectrum | $\widetilde I_h$ | 保留规则及审计的修复节点，单位同 $I$ | 不是已知无噪真值 |
| 连续光谱函数 / continuous spectral reconstruction | $F_h(t,\lambda)$ | 各炉原轴连续函数，单位同 $I$ | 加密显示不增加真实分辨率 |
| 对数参照 / log-transform reference | $I_{\mathrm{ref}}$ | 固定一个原始强度单位 | 数值参照，不是已知噪声 |
| 对数强度 / log intensity | $Y_{ij}$ | $\log(1+I_{ij}/I_{\mathrm{ref}})$ | 无量纲 |
| 逐帧亮度中心 / frame brightness center | $b_i$ | 保留非饱和观测的对数中心 | 留出值及其掩码不参与估计 |
| 波长列中心 / spectral column center | $\mu_j$ | 去亮度后的非饱和列中心 | 整列饱和可能不可识别 |
| 低秩系数与载荷 / low-rank factors | $A,V$ | $Y-b-\mu\simeq AV$，固定秩8 | 约束修正后不声称全矩阵仍秩8 |
| 疑似量程截尾 / suspected censoring | — | 65535上限平台单列掩码 | 不删除为噪点，不宣称峰高精确恢复 |
| 孤立异常候选 / isolated-outlier candidate | — | 双方向邻域规则标出的局部点 | 规则输出不是仪器真值标签 |
| 中位绝对偏差 / median absolute deviation | MAD | 局部中位绝对偏差，单位同输入 | 不是平均绝对误差MAE |
| 保形三次插值 / PCHIP | $\mathcal P$ | 指定轴上的分段三次Hermite插值 | 插值、平滑、外推含义不同 |
| 块遮盖 / block masking | — | 删除连续时间或波长块后评分 | 原观测不是无噪真值 |

## 2. 供氧、气体与时间对应

| 中文术语 / English | 符号 | 定义与单位 | 使用边界 |
|---|---|---|---|
| 累计供氧 / cumulative oxygen volume | $C_h(t)$ | 累计供氧体积符号及原始节点记录，$\mathrm{m^3}$ | 具体连续表示按 $\widehat C$ 或 $C^{\mathrm a}$注明 |
| 可用进度时钟 / available progress clock | $C_h^{\mathrm a}(t)$ | 原始非减计数的已有节点分段线性函数，$\mathrm{m^3}$ | 不用整炉离线样条替代 |
| 离线拟合累计量 / offline fitted cumulative volume | $\widehat C_h(t)$ | 非负B样条流率的积分，$\mathrm{m^3}$ | 与在线可用计数时钟分开 |
| 氧枪流量 / oxygen-lance flow | $q_h(t)$ | 累计供氧导数，$\mathrm{m^3/s}$ | 不把阶梯差分尖峰当真值 |
| B样条基 / B-spline basis | $B_r(t)$ | 非负流率时间基，无量纲 | 与光谱波段区分 |
| 非负流率系数 / nonnegative flow coefficient | $a_{hr}$ | $q_h=\sum_r a_{hr}B_r$，$\mathrm{m^3/s}$ | 必须满足非负约束 |
| 数值体积、流量尺度 / numerical scales | $s_C,s_q$ | 前者为安全计数正增量中位数且不低于0.01 m³，后者为 $s_C/(0.5\,\mathrm s)$ | 不是测量噪声标准差或真实瞬时流量 |
| 归一化流率系数 / scaled flow coefficient | $\boldsymbol\xi$ | $\xi_r=a_r/s_q$，无量纲 | 与预测映射参数 $\theta$分开 |
| 积分拟合设计 / integrated fitting design | $\mathsf M_C$ | 供氧积分基按 $s_q/s_C$缩放的矩阵 | 与光谱低秩系数 $A$分开 |
| 二阶差分及惩罚 / second difference and penalty | $D_2,\eta$ | 系数二阶差分算子与归一化惩罚系数 | 惩罚参数取值依目标归一化定义 |
| 保留观测集合 / retained observation set | $\mathcal O,n$ | 当前拟合保留行集合及行数 $n=\lvert\mathcal O\rvert$ | 不把行数当独立炉数 |
| CO2体积流量 / carbon-dioxide flow | $g_{h,2}$ | 原表CO2 concentration，按题面 $\mathrm{m^3/s}$ | 不称百分比或体积分数 |
| CO体积流量 / carbon-monoxide flow | $g_{h,1}$ | 原表CO concentration，按题面 $\mathrm{m^3/s}$ | 不称百分比或体积分数 |
| 窗口累计体积 / accumulated window volume | $G_{h,j}$ | $\int_0^t g_{h,j}(s)\,\mathrm ds$，$\mathrm{m^3}$ | 不自动等于炉口全周期排放 |
| 接收时刻 / receiver time | $v$ | 气体记录对应传感器时间，s | 不直接等于源状态时刻 |
| 候选源时刻 / candidate source time | $u_h(v)$ | 累计进度时钟推定时间，s | 不属于独立观测真值 |
| 表观时延 / apparent effective delay | $\tau$ | 含反应、输运、仪表影响的有效滞后，s | 不等于分离后的纯管道输运时间 |
| 时钟常数项 / clock-delay offset | $\tau_0$ | 进度时钟的非负时间常数项，s | 与起始预测常数项区分 |
| 有效供氧进度体积 / effective progress volume | $k$ | $C(v-\tau_0)-C(u)=k$，$\mathrm{m^3}$ | 不自动等于烟道容积 |
| 时钟区间平均流量 / clock interval-mean flow | $\bar q_h^{\mathrm a}$ | $k/(v-\tau_0-u)$，$\mathrm{m^3/s}$ | 由原始可用计数进度定义；$k=0$不算0/0 |
| 即时光谱状态 / instantaneous optical state | $\boldsymbol s_h$ | 当前谱形与亮度 | 时钟校准不用长历史吸收时移 |
| 前向标定 / forward calibration | $m_\beta$ | 源光谱到接收流率尺度输出 | 不自动给出守恒炉口流量 |
| 起始时刻 / gas onset time | $t_{\mathrm{on}}$ | 原始CO2首次达到或超过阈值的采样时刻，s | 不是真实纯输运时延 |
| 早期流量 / early oxygen flow | $q_{\mathrm{early}}$ | 固定0—10 s原始累计供氧OLS斜率，$\mathrm{m^3/s}$ | 不用起始时刻反算平均流量 |
| 起始进度参数 / onset-progress parameter | $k_{\mathrm{on}}$ | 起始反比模型非负参数，$\mathrm{m^3}$ | 不强制等于时钟 $k$ |
| 起始常数项 / onset-model intercept | $\tau_{\mathrm{on}}$ | 起始模型非负常数项，s | 不等于时钟 $\tau_0$ |
| 局部诊断延迟 / local diagnostic delay | $\tau_{\mathrm{loc}}$ | 局部动力学候选移时，s | 对趋势敏感，不作物理真值 |
| 响应时间常数 / response time constant | $T_m$ | 局部一阶惯性常数，s | 与延迟、特征记忆分开 |
| 局部驱动响应 / filtered local input | $r(v)$ | 延迟供氧经一阶惯性的输出，$\mathrm{m^3/s}$ | 不是气体实测值 |
| 局部增益 / local response gain | $K$ | 供氧到气体的局部增益，无量纲 | 可正可负，不作全工况化学常数 |
| 描述性近优范围 / near-optimal candidate set | — | 指定损失比例内的候选集合 | 不是统计置信区间 |

## 3. 预测、融合与评价

| 中文术语 / English | 符号 | 定义与单位 | 使用边界 |
|---|---|---|---|
| 提前期 / forecast horizon | $H$ | 当前输入到目标接收时刻的间隔，s | 不靠未来真实供氧事后决定 |
| 特征滤波常数 / feature-filter time constant | $T_f$ | 单侧指数平均记忆，s；0为不过滤 | 不等于物理输运延迟 |
| 指数平均权重 / EMA weight | $\alpha$ | $1-\exp(-0.5/T_f)$，无量纲 | 每炉只用首条已有状态初始化 |
| 当前分量、滤波状态 / feature and EMA state | $x_i,z_i$ | 当前与过去递推值 | 不使用整炉未来平滑 |
| 因果光谱特征 / causal optical features | $\boldsymbol\phi_h$ | 54维或固定93维，按方案注明 | 候选带比不等于元素浓度比 |
| 过程输入 / process inputs | $\boldsymbol p_h$ | 累计供氧、过程2维或16维 | 明确额外输入预算 |
| 预测映射 / prediction mapping | $f_\theta$ | 在相应训练炉学习的共享映射 | 外留炉不重新拟合 |
| 双气体目标 / two-gas target | $\boldsymbol g_h$ | 列序CO2、CO，$\mathrm{m^3/s}$ | 输出次序不能互换 |
| 预测流量 / predicted gas flow | $\widehat{\boldsymbol g}_h$ | 保存原始输出、统一非负后评分 | 不混称实测或盲炉占位零 |
| 待预测炉 / blind prediction heat | — | 用户确认的附件1、6B03205 | 无真值不能报真实准确率 |
| 整炉留出 / leave-one-heat-out | — | 九炉每次整炉留一，其他八炉训练 | 随机拆相邻行不能替代 |
| 偏最小二乘 / PLS regression | — | 多输出潜变量回归 | 较差结果不证明所有线性模型无效 |
| 直方图梯度提升 / HGB | — | 固定预算、逐气体建模 | 固定参数不等于最优调参 |
| 合并行等权 / pooled equal-row | — | 八个训练炉全部行等权 | 长记录炉贡献更多训练损失 |
| 合并炉等权 / pooled equal-heat | — | 每行权重 $n/(8n_h)$，总重仍为 $n$ | 权重不把行变成独立实验 |
| 专家平均 / equal-weight expert ensemble | — | 八个单炉模型原始预测均值后非负 | 8×150轮不同于合并150轮总预算 |
| 平均绝对误差 / mean absolute error | MAE | 原量纲绝对误差均值 | 不等于MAD或体积误差 |
| 均方根误差 / root mean squared error | RMSE | 平方误差均值开方 | 宏平均不同于合并后RMSE |
| 决定系数 / coefficient of determination | $R^2$ | 每炉 $1-\mathrm{SSE}/\mathrm{SST}$ | 不同目标区间不能直接混比 |
| 窗口体积相对误差 / relative volume error | — | 同窗口预测积分与标签积分绝对相对差 | 不等于点态误差或真实全周期误差 |
| 炉间宏平均 / heat macro-average | — | 各炉先算指标再等权平均 | 与行加权或合并总量比值区分 |
| 边际超范围份额 / marginal outside-range share | — | 超历史0.5%—99.5%边际范围的特征比例 | 非错误概率；0不证明联合分布一致 |
| 质量屏蔽情景 / quality-mask sensitivity | — | 两炉既定尾段的假设性训练/评分情景 | 原因未知，不能称确认失效 |

所有符号还需同公式、CSV列序和单位核对。数值收敛、物理可识别性、开发评分和盲炉真实验证是不同状态；正式论文的英文术语和嵌入版式另行检查。
'''

if __name__=='__main__':
    (ROOT/'术语表格.md').write_text(TEXT,encoding='utf8',newline='\n')
