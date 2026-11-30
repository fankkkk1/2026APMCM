# B 题术语与符号表

2026-11-26。与《题目分析报告.md》配套。符号一符一义；公式中的求和哑指标不另作全局变量。烟气“浓度”按题面定义为瞬时体积流量。

| 中文术语 | English | 符号 | 定义 | 单位 | 首次位置 | 禁止混用 |
|---|---|---|---|---|---|---|
| 炉次 | heat | $h$ | 一次转炉冶炼的独立分组标识 | 无量纲 | 报告 §2 | 不能把采样行当独立炉次 |
| 炉内相对时间 | within-heat elapsed time | $t$ | 首条记录为 0，按 0.5 s 递增 | s | §2 | 不是绝对开炉时刻，不是未来总时长归一化 |
| 观测窗口终点 | observation-window endpoint | $T$ | 当前离线文件最后一个记录时刻 | s | §3.2 | 不能在线使用未知的最终 $T$ |
| 波长 | wavelength | $\lambda$ | 各附件表头的实际波长坐标 | nm | §3.1 | 不是光谱列号 |
| 光谱观测强度 | observed spectral intensity | $I_h$ | 时间—波长网格上的原始记录 | W/cm²（按题面） | §3.1 | 未独立核验辐射定标，不直接换称温度 |
| 清洗后光谱 | cleaned spectral observations | $\widetilde I_h$ | 保存掩码与理由后的修复观测 | 同 $I_h$ | §3.1 | 不是已知无噪真值 |
| 连续光谱函数 | continuous spectral reconstruction | $F_h$ | 按真实时间与波长构造的连续函数 | 同 $I_h$ | §3.1 | 加密求值不增加真实分辨率 |
| 保形分段三次插值算子 | shape-preserving piecewise cubic Hermite interpolation | $\mathcal P$ | 指定一个坐标方向上的 PCHIP | 依输入而定 | §3.1 | 插值不等于平滑、去噪或外推 |
| 累计供氧体积 | cumulative oxygen volume | $C_h$ | 题面累计供氧字段的连续重建 | m³ | §3.2 | 不等于氧枪瞬时流量 |
| 氧枪瞬时流量 | oxygen-lance volumetric flow rate | $q_h$ | 累计供氧体积对时间的导数 | m³/s | §3.2 | 不将阶梯原始差分尖峰直接当真 |
| B 样条基 | B-spline basis | $B_r$ | 支撑非负流量的时间基函数 | 无量纲 | §3.2 | 与实测光谱波段区分 |
| 非负流量系数 | nonnegative flow coefficient | $a_{hr}$ | 满足非负约束的供氧流率展开系数 | m³/s | §3.2 | 不是自由负流率 |
| $\mathrm{CO}_2$ 瞬时体积流量 | carbon-dioxide volumetric flow rate | $g_{h,2}$ | 原表 $\mathrm{CO}_2$ concentration，按题面为流量 | m³/s | §3.2 | 不称百分比或体积分数 |
| CO 瞬时体积流量 | carbon-monoxide volumetric flow rate | $g_{h,1}$ | 原表 CO concentration，按题面为流量 | m³/s | §3.2 | 不称百分比或体积分数 |
| 观测窗口累计气体体积 | accumulated gas volume over observed window | $G_{h,j}$ | 从首个观测时刻积分气体流量 | m³ | §3.2 | 不自动等于炉口全周期真实总排放 |
| 表观有效时延 | apparent effective delay | $\tau$ | 含过程、输运与仪表影响的有效滞后 | s | §3.2 | 不等于已单独识别的纯管路输运时间 |
| 烟气记录时刻 | gas-receipt clock | $v$ | 当前烟气记录所对应的接收端相对时刻 | s | §3.2 | 不直接等同于该气体的源状态时刻 |
| 推定源状态时刻 | inferred source-state time | $u_h$ | 由候选累计供氧进度时钟得到的源时刻 | s | §3.2 | 由假设与参数推定，不是独立测得真值 |
| 输运区间平均供氧流量 | transit-interval mean oxygen flow | $\bar q_h$ | 有效供氧进度体积除以源至接收前延迟区间时长 | m³/s | §3.2 | 不等于任意时变工况下的当前瞬时流量，零进度不算0/0 |
| 瞬时光谱表示 | instantaneous optical representation | $\boldsymbol s_h$ | 当前光谱的谱形与亮度，不含长历史窗口 | 按各分量注明 | §3.2 | 与包含过去信息的因果特征向量区分 |
| 前向标定映射 | forward calibration map | $m_\beta$ | 从源光谱表示预测接收流率尺度的输出 | 输出为 m³/s | §3.2 | 不与固定提前期预测器或守恒炉口流率混用 |
| 时延常数项 | delay offset | $\tau_0$ | 反比流量候选函数的非负常数 | s | §3.2 | 无数据时不声称精确物理含义 |
| 反比流量系数/有效供氧进度体积 | inverse-flow coefficient / effective oxygen-progress volume | $k$ | $\tau(q)=\tau_0+k/q$ 的非负系数及其累计进度扩展 | m³ | §3.2 | 不自动等于真实管路体积，不称反应速率 |
| 预测提前期 | forecast horizon | $H$ | 从当前输入时刻到目标传感器时刻的间隔 | s | §3.3 | 不能用未来真实供氧决定在线提前期 |
| 特征滤波时间常数 | feature-filter time constant | $T_f$ | 因果指数平均的记忆尺度；0 表示不过滤 | s | §3.3 | 不等于物理气体延迟 $\tau$ |
| 指数平均更新权重 | exponential-average update weight | $\alpha$ | $1-\exp(-0.5/T_f)$，$T_f>0$ | 无量纲 | §3.3 | 不是待任意调大的物理增益 |
| 对数变换参照强度 | reference intensity for log transform | $I_{\mathrm{ref}}$ | 固定为 1 个原记录强度单位的数值参照 | 同 $I_h$ | §3.3 | 不等于已测噪声或独立辐射定标 |
| 即时对数光谱与滤波状态 | log-spectrum and filtered state | $\boldsymbol x_i,\boldsymbol z_i$ | 前者为当前 $\log(1+I/I_{\mathrm{ref}})$，后者只累计当前及过去 | 无量纲 | §3.3 | 不使用全炉未来平滑结果 |
| 因果光谱特征 | causal spectral feature vector | $\boldsymbol\phi_h$ | 只含当前及过去光谱构造的特征 | 按特征逐项注明 | §3.3 | 不含全炉未来统计量 |
| 预测映射及参数 | prediction map and fitted parameters | $f_\theta$ | 在相应训练炉拟合的共享预测关系 | 输出为 m³/s | §3.3 | 不能在留出炉上重新拟合 |
| 双气体输出向量 | two-gas output vector | $\boldsymbol g_h$ | 按 $\mathrm{CO}_2$、CO 顺序组成的目标 | m³/s | §3.3 | 不交换输出列序 |
| 预测气体流量 | predicted gas flow | $\widehat{\boldsymbol g}_h$ | 模型给出的两个气体流量 | m³/s | §3.3 | 不与实测曲线或盲炉零占位混用 |
| 待预测炉次 | blind prediction heat | — | 用户确认的附件 1、6B03205 | 不适用 | §2 | 无标签就不能计算真实预测误差 |
| 逐炉留出 | leave-one-heat-out evaluation | — | 九炉中每次整炉留出，其余炉训练 | 不适用 | §3.3 | 不等于随机拆行 |
| 偏最小二乘回归 | partial least squares regression, PLS | — | 针对相关高维光谱的潜变量回归 | 不适用 | §3.3 | 不等于 PCA 的最大解释方差目标 |
| 中位绝对偏差 | median absolute deviation, MAD | — | 局部稳健尺度估计 | 与原变量相同 | §3.1 | 不等于均值绝对误差 |
| 平均绝对误差 | mean absolute error, MAE | — | 目标与预测绝对差的平均 | m³/s | §3.3 | 不等于累计体积误差 |
| 均方根误差 | root mean squared error, RMSE | — | 平方误差平均后开方 | m³/s | §3.3 | 不等于 R² |
| 宏平均 | macro-average across heats | — | 每炉指标等权平均 | 与指标相同 | §3.3 | 与按采样行加权汇总区分 |
| 描述性近优范围 | descriptive near-optimal parameter range | — | 指定已检查损失容差内的候选参数集合 | 按参数而定 | §3.2 | 不自动称置信区间或预测区间 |

符号正文采用 Markdown 数学格式；正式论文将转为原生数学排版。符号渲染检查与独立 M1 状态另存实际记录，不以本表源码存在代替验收。
