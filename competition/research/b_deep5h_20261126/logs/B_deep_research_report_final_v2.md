# 2026 APMCM B题：深化研究报告（研究草稿）

2026年11月26日。本文针对当前解答的证据薄弱处补充研究，保留旧版完整十炉解答及其冻结文件。数值来自实际保存的实验；原始数据、继承证据、新增试验、条件推导和未执行内容分别说明。本文件供核对和论文修订使用，不替代正式英文论文。

## 1. 本轮研究支持的主要判断

第一问获得了更有针对性的异常处理候选：分离帧增益并使用31帧时间/7点波长双方向规则，可以改善部分连续窄通道扰动的修补，同时大幅减少自然数据改动。但中等幅度扰动仍可能漏检，自然标记没有干净真值。低秩投影没有在同一块遮盖、全部指标上统一优于插值，超量程峰高仍不宜作为定量答案。

第二问应保留非负流率与累计量的积分一致性，并把流率敏感性、原始尾段和表观时钟分别报告。累计量贴合、起始事件可预测和响应模型存在较优移位，分别对应不同层次的证据，不能合并成已经识别纯烟道输运时间。

第三问中，累计氧仍是强对照；光谱增量取决于气体、炉次、输入表示与汇总指标。残差修正给CO₂带来小幅平均改善，却未同步改善CO；分箱边界、积分定义和UV扣除未提供稳定提升，整域迁移也未显示可靠的纯光谱泛化。

历史上存在一炉在标签揭示前已经保存预测的有限检验，该证据保留。本轮新增方法已经反复使用十炉开发，不形成新的未触碰测试集。本文不依据某个有利外层分数追认独立验证。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/flow_overall_model.png}
\par\smallskip
\raggedright\small 图1：三问的研究证据路径。Q1为离线诊断与重构；Q3直接使用原始因果前缀，中心窗口修补不进入在线特征。气体观测作为历史训练标签及留出评分目标。
\end{minipage}
\end{center}

## 2. 数据事实与比较口径

新版附件1已有气体标签。十炉共13,589帧，每帧2047通道，共27,816,683个光谱节点。第一帧为t=0，相邻0.5 s；单炉观测跨度为0.5(n−1)，不能把n行误作n个0.5 s积分区间。题面将CO₂、CO定义为m³/s，累计供氧为m³，本研究依题面处理，不擅自改成百分比。完整工业碳氧平衡所需变量并未给齐。

### 2.1 两套供给坐标均为非均匀波长轴

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
网格组 & 范围/nm & 相邻间隔范围/nm & 平均间隔/nm \\
\midrule\noalign{}
1 & 340.535---1027.963 & 0.285---0.377 & 0.335986 \\
2 & 339.390---1023.303 & 0.285---0.374 & 0.334268 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

约0.336和0.334 nm只是平均间隔，不能当作恒定步长。Q1保留每炉提供的坐标，Q3按名义波长定义共同谱带；网格/炉号前缀分组不等于已经确认硬件身份。NIST线表可核对候选元素谱带，不能证明本厂仪器已经完成波长标定。[1,2]

### 2.2 封顶既有窄带情形，也有广带高亮帧

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
附件 & 65535节点 & 广带帧数 & 广带贡献/\% & K候选带节点 \\
\midrule\noalign{}
1 & 0 & 0 & --- & 0 \\
2 & 13 & 0 & 0.0 & 13 \\
3 & 0 & 0 & --- & 0 \\
4 & 10 & 0 & 0.0 & 10 \\
5 & 4168 & 6 & 90.4 & 270 \\
6 & 5805 & 11 & 88.3 & 775 \\
7 & 100 & 0 & 0.0 & 98 \\
8 & 326 & 0 & 0.0 & 113 \\
9 & 2110 & 4 & 84.4 & 288 \\
10 & 2273 & 4 & 92.0 & 198 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

广带帧预定义为至少10%的2047通道同时为65535；K候选带固定763—772 nm。附件5/6/9/10的多数封顶节点来自这样的广带帧，因此不能把全部封顶都解释成钾双线窄峰。65535作为疑似截尾上限处理；这些分布事实不完成仪器或辐射强度标定。

### 2.3 记录保持、独立单位及三个接收目标集

新附件1中，气体对发生数值变化的时刻与累计氧变化同帧的比例为48.3%；其他九炉为93.9%—100.0%。十炉在±0.5 s范围内均有累计氧变化。但数值不变可能是保持，也可能是相同的新读数，不能据此推定真正刷新时间或完成硬件时钟校准。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
协议 & 接收目标 & 全数据帧数 & 屏蔽情景帧数 \\
\midrule\noalign{}
完整H=0 & 每炉全部记录 & 13589 & 13446 \\
共同H=0/20/60 s & v≥60 s & 12389 & 12246 \\
时钟对照 & 全部24候选源历史≥10 s & 10785 & 10642 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

各协议的训练配对也相应限制，不能把它们当作同一模型预测的简单截取。macro先逐炉计算，再对相应目标炉等权平均；pooled则直接汇总节点。相邻行、重叠训练折和不同候选不作为独立重复，不用折间标准差除以根号10构造置信区间。按行训练可解释为时间加权损失，不声称每行是独立炉次。预测体积指标以同一接收窗口的原生网格梯形积分计算，与Q2重构函数的连续积分定义分开。

斜线成对数值始终按CO₂/CO排列。体积相对误差为$|\widehat G-G|/G$，先逐炉再汇总，0.079表示7.9%。光谱保留记录强度尺度；未获得独立辐射标定，不据此估计绝对辐射功率或温度。

## 3. 第一问：保护相干变化、检验修补与缺口重构

### 3.1 增益分离只用于局部判断，不删去整帧幅度

令$L_{i\lambda}=\log(1+I_{i\lambda})$。先排除当前观测封顶点，计算31帧时间中位数参考，再用跨波长中位估计帧增益$g_i$，在$R_{i\lambda}=L_{i\lambda}-g_i$上构造时间和波长MAD分数。尺度下限固定0.005，阈值6；相干邻域和同帧25%宽带保护仍保留。替换后加回$g_i$并回到原记录量程，未选中节点及封顶节点逐值不变。

比较原T9、增益T9、增益T5/W7和增益T31/W7四种规则。后两者同时要求时间和波长分数越阈。中心窗口可以用于Q1离线处理，不能放入Q3在线输入。相干只表示观测的共同变化，不单独证明变化来自火焰或仪器；短波与近红外的相对变化也可能不同。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/raw_q1_coherent_change.png}
\par\smallskip
\raggedright\small 图2：一个相干观测及其短波/近红外背景。该图说明单凭幅度或相干不能判定真实火焰与仪器来源，也不能简单假设所有波长只受同一倍率影响。
\end{minipage}
\end{center}

### 3.2 相同注入与完整上下文下的规则对照

使用原先保存的40个137帧窗口、17种扰动案例，四种规则共2720行案例指标。窄通道参考强度限定100—16000，倍率0.25/0.5/1.5/2.5/4，长度1/3/5帧；同一窗口/长度的各倍率位置相同。相干带/整帧另作保留检查。比较仅评分两侧各有30帧完整原始上下文的共同注入节点。注入参考是原始记录，不能解释为真实干净光谱。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llllll@{}}
\toprule\noalign{}
规则 & 1帧×0.25 & 1帧×4 & 5帧×4 & 自然修补点 & Na/K带修补 \\
\midrule\noalign{}
原T9 & 0.2702 & 0.6805 & 0.0065 & 26933 & 59 \\
增益T9 & 0.7301 & 0.7322 & 0.0003 & 29047 & 364 \\
增益T5/W7 & 0.6802 & 0.6837 & 0.0023 & 1268 & 3 \\
增益T31/W7 & 0.6947 & 0.6932 & 0.5384 & 53 & 1 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

增益T31/W7对5帧强扰动改善明显，但5帧×1.5的修补召回仍约0.065；不存在已验证的全面高检出率。四种方法都不改变自然封顶节点。53个自然标记说明新候选改动较少，不是53个已证实噪点，也不是测得的低误报率。注入域外新增修补和全部掩码保存，不能将它们改称真实假阳性率。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/process_q1_gain_stress.png}
\par\smallskip
\raggedright\small 图3：共同注入节点上的十炉等权平均。左为最终修补召回，右为每窗口恢复RMSE除以未处理RMSE后再按炉汇总；格内显示两位小数。相干案例单独核对，不把其刻意保留造成的参考差异当作修补失败。
\end{minipage}
\end{center}

### 3.3 同一连续块遮盖下，低秩没有统一替代插值

把缺失轴转到行方向，对仅含保留行的矩阵作直接SVD。将r维得分沿实际坐标线性插值，再投影回记录空间；$r\in\{2,4,8,16\}$，只在外缺口之外的两个同宽内缺口上，按平均相对L2误差选r，近并列优先较小r。隐藏值不参与SVD、尺度或选择；保留节点不改。这里r是预测投影维度，填补后完整矩阵不保证秩不超过r，见澄清文档中的恒等式。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
缺口 & 线性 L2/RMSE & PCHIP L2/RMSE & 内选SVD L2/RMSE \\
\midrule\noalign{}
时间/帧 1 & 0.3153 / 2635.9 & 0.2881 / 2556.7 & 0.3274 / 2647.5 \\
时间/帧 3 & 0.6751 / 4163.5 & 0.6377 / 4145.0 & 0.6791 / 4164.5 \\
时间/帧 11 & 0.4705 / 5422.4 & 0.4869 / 5608.7 & 0.4709 / 5419.9 \\
波段/通道 3 & 0.0315 / 338.0 & 0.0290 / 271.9 & 0.0293 / 331.7 \\
波段/通道 9 & 0.0690 / 1018.5 & 0.0677 / 986.7 & 0.0667 / 1013.8 \\
波段/通道 25 & 0.0763 / 1155.2 & 0.0768 / 1112.2 & 0.0741 / 1151.1 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

全部40窗、720个外缺口、四个固定投影维度和内选维度均保留。短时间缺口PCHIP较好；11帧时线性相对L2最小，SVD的绝对RMSE略低。波段缺口中SVD的相对L2可略降，但PCHIP的绝对RMSE仍可更低。不能只留有利指标。缺口宽度变化也改变隐藏目标及相对误差分母，因此这些误差无需单调。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/result_q1_lowrank_blocks.png}
\par\smallskip
\raggedright\small 图4：相同外缺口的两种误差口径。空心点为逐炉窗口/位置平均，实心点为十炉等权均值；不表示置信区间。比较的是被隐藏的原始记录，不是未知潜在干净谱。
\end{minipage}
\end{center}

### 3.4 饱和外推的数值稳定性与物理边界

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
炉次 & 迭代预算 & 最大推断强度 & 相对65535 & 达到停止阈值 \\
\midrule\noalign{}
6C02057 & 20 & 103024.5 & 1.57 & 否 \\
6C02057 & 100 & 185332.6 & 2.83 & 否 \\
6C02057 & 300 & 393480.3 & 6.00 & 否 \\
6C02058 & 20 & 147680.3 & 2.25 & 否 \\
6C02058 & 100 & 1557825.7 & 23.77 & 否 \\
6C02058 & 300 & 2584169.5 & 39.43 & 否 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

上表继承此前已保存的20/100/300次预算轨迹，本轮没有重跑这些迭代，也没有自然封顶真值。附件6的模型峰高随迭代继续大幅增长，而非封顶节点误差仍可很小；300次均未达声明的停止阈值，不能把某次截断预算输出当成已收敛峰高。旧表字段名不能代替源码含义：人工削顶行的clipped_only_relative_l2实际计算的是重建后截尾目标误差，本报告不把它误称为直接削顶基线。

截尾模型$I^{obs}=\min(I^{latent},65535)$中，封顶节点允许任意$65535+A$，$A\geq0$。没有额外形状、能量或标定约束时不存在由这些观测单独确定的有限上界。主图保留观测下界及饱和标记，连续曲面是记录域插值；不将超量程估计写成精确真实峰高。

## 4. 第二问：积分一致性、异常情景与表观时延

### 4.1 物理时间尺度的平滑惩罚

在同一非负积分样条族内，令$q(t)=Q_s\sum_r\beta_rB_r(t)$、$\beta_r\geq0$，并以其积分拟合C。新目标使用Huber损失加$\eta T_s^3\int(\sum_r\beta_rB_r''(t))^2dt/2$，其中$Q_s=5$ m³/s、$T_s=10$ s。它等价于$\eta T_s^3\int[q''(t)]^2dt/(2Q_s^2)$，不把系数二阶差分的旧惩罚数值直接当作相同物理平滑度。

实际运行4种结点间距2.5/5/10/20 s、6个η值10⁻⁷—10⁻²，共240组全观测拟合。每个原生结点区间用两点Gauss积分构造曲率惩罚；IRLS与非负有界最小二乘保留目标轨迹及投影梯度。停止是数值容差意义，不称精确最优。下表q峰均指0.5 s原生网格，连续样条极值可在节点之间。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
炉次 & C拟合RMSE范围/m³ & 原生网格q峰范围/(m³/s) \\
\midrule\noalign{}
6B03205 & 1.484---2.076 & 6.165---8.879 \\
6B03206 & 1.594---3.120 & 6.971---10.093 \\
6B03270 & 1.476---2.283 & 6.533---9.416 \\
6B03271 & 1.527---2.571 & 6.572---8.871 \\
6C02057 & 3.292---9.219 & 12.674---25.312 \\
6C02058 & 1.656---3.469 & 8.012---15.089 \\
6C02059 & 1.581---2.571 & 6.662---12.625 \\
6C02060 & 1.535---2.334 & 6.411---9.652 \\
6C02107 & 1.524---2.229 & 6.086---9.178 \\
6C02108 & 1.486---2.205 & 7.327---10.079 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/result_q2_curvature_limits.png}
\par\smallskip
\raggedright\small 图5：固定物理曲率定义下的参数敏感性。线为不同结点间距，横轴为η；显示高流量炉及一个常规炉的0.5 s网格峰值。这些是模型敏感性，不是流量真值区间或置信带。
\end{minipage}
\end{center}

每炉四个20点累计量外缺口，各spacing仅在两个训练内缺口选择η。所有尺度都由当前保留C构造，外缺口值不参与内层。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
累计量重建方案 & spacing/s & 等炉缺口RMSE/m³ & 最差炉均值/m³ \\
\midrule\noalign{}
linear & --- & 3.618 & 8.410 \\
old\_integrated\_prior\_nested\_choice & --- & 3.545 & 9.116 \\
physical\_curvature & 2.5 & 3.501 & 7.551 \\
physical\_curvature & 5.0 & 3.371 & 7.788 \\
physical\_curvature & 10.0 & 3.454 & 10.601 \\
physical\_curvature & 20.0 & 3.857 & 13.325 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

四个spacing是并列条件，不根据这张外层表再挑5 s并将其分数当无偏新测试。新24配置与旧9配置预算不同。累计量缺口指标只能检验C重构，不能给无真值q贴准确率。平滑更强时不同结点结果更接近，也不能因此判为更真实。

### 4.2 两处尾段仍作为原因未知的敏感性情景

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
炉次 & 转折/s & 累计氧跳步/m³ & 亮度后/前中位 & 尾段行数 \\
\midrule\noalign{}
6C02057 & 376.0 & 54.91 & 1.114 & 23 \\
6C02059 & 717.5 & 30.22 & 0.319 & 120 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/raw_q2_tail_events.png}
\par\smallskip
\raggedright\small 图6：两个转折附近的原始烟气、累计氧增量及亮度。附件5文件在转折后约11 s结束；不补造后续。两炉亮度变化方向不同，不能据此统称同一种熄火。
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
同一全数据训练模型的评分目标 & 行数 & CO₂/CO RMSE \\
\midrule\noalign{}
全记录 & 13589 & 2.439 / 6.886 \\
另屏蔽143行 & 13446 & 2.157 / 6.091 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

屏蔽前后评价目标发生改变，误差下降不是仪器故障的证据，也不是同一总体上的算法改进。原始尾段同时伴随不同光谱表现，其他较大累计跳步也不必然伴随气体塌陷。需要查看测试气体才识别出的联合异常，不能偷偷成为无气体输入的在线门控。主结果仍保留全部原值；屏蔽仅作为明示情景。

### 4.3 起始事件预测必须使用固定起点以前的流量信息

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
预测起点/s & 固定时间MAE/s & k/q早期MAE/s & τ+k/q早期MAE/s \\
\midrule\noalign{}
5 & 7.067 & 6.678 & 7.642 \\
10 & 7.067 & 3.214 & 4.750 \\
15 & 7.067 & 2.173 & 2.735 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

这些数值是对冻结起始试验的450行预测实际重放；表中固定CO₂阈值1 m³/s，q由0至预测起点的原累计氧带截距OLS斜率得到。10 s起点为既有主协议，不因15 s误差更低而事后替换。使用更多早期数据会改变预测结果，说明这里检验的是给定信息时点的起始等待时间。不能用C(t_on)/t_on先定义q再把t_on对1/q回归，从而把代数耦合当独立输运证据。

固定10 s早期流量定义下，阈值1的十炉描述性系数为110.869 m³；它与‘到达阈值时的平均累计氧约117 m³’不是同一估计对象。近似恒流时可报告τ_app(q)=k_on/q，并标明反应达到阈值、输运和分析器响应混合在内；高于训练早期流量范围的情景属于外推。

同一10 s早期OLS定义下，另外九炉的流量估计为1.999—2.512 m³/s，而附件5为7.198 m³/s。高流量端只有这一炉；它作为留出炉时超出其余训练炉的早期流量范围，反比形式在该端仍缺少同类炉次的独立重复。这里的早期OLS量与离线样条q峰、源时钟qᵃ不是同一个流率估计。

既有局部纯延迟加一阶惯性试验为回顾性拟合，本轮只继承剖面，不重新拟合。将局部背景由一次趋势改成二次趋势时，20个炉次/气体组合的最佳τ绝对改变量中位数为15.0 s、最大为70.0 s；窄窗口拟合的较高贴合度不能单独分开反应、纯延迟与混合惯性。完整20组变化和原剖面保留。

### 4.4 同一状态输入下改变响应器的时钟检验

对k>0使用$u(v)=(C^a)^{-1}\{C^a(v-\tau_0)-k\}$；k=0直接$u=v-\tau_0$。实际用首次到达广义逆，历史不足保留缺失，取样右帧不得晚于接收决策v。恒流条件下才退化为$\tau_0+k/q$，k为累计供氧进度而非已知烟道容积。

若将时钟写成积分关系，必须使用同一条$C^a$的导数$q^a=dC^a/dt$；它与前述离线积分样条的平滑q不同，不能混代而声称保持原时钟恒等。

原PLS8与新HGB使用同一686维即时光谱状态、同24格参数、同10785个接收目标和三折训练炉内损失。此处686维与Q3的93维库不同。新HGB每气体150轮/7叶/minleaf50，外层整炉留出；另加同状态零时钟与同支持累计氧基线。clock对齐本身使用C，不能将非零clock的686维模型称为完全不依赖供氧的纯光谱。

每组输入在内层选择供CO₂、CO共同使用的一套τ₀/k，损失按内层训练气体标准差归一化，再等气体、等炉汇总；不是看完外层结果后分别选择两个物理时延。

共同足历史规则使各炉时钟评分从78.0—155.5 s开始，已晚于前节阈值1的起始事件。事件法估计固定早期信息下达到阈值的等待尺度，时钟法则优化后续两气体响应的预测对齐；目标、损失和有效时间段都不同。两类k不作为同一个已标定物理参数合并或平均。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
相同接收目标上的响应器/输入 & CO₂/CO RMSE & CO₂/CO R² \\
\midrule\noalign{}
PLS8零时钟 & 4.051 / 14.000 & -0.311 / -0.074 \\
PLS8内选时钟 & 3.732 / 14.137 & -0.158 / -0.115 \\
HGB零时钟 & 3.448 / 12.662 & 0.052 / 0.093 \\
HGB内选时钟 & 3.034 / 10.704 & 0.222 / 0.357 \\
同支持累计氧 & 2.390 / 6.838 & 0.507 / 0.718 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llllll@{}}
\toprule\noalign{}
留出炉 & HGB τ₀/s & HGB k/m³ & HGB近优数 & PLS τ₀/s & PLS k/m³ \\
\midrule\noalign{}
6B03205 & 20 & 250 & 6 & 30 & 400 \\
6B03206 & 20 & 250 & 8 & 30 & 100 \\
6B03270 & 20 & 250 & 6 & 30 & 50 \\
6B03271 & 20 & 250 & 6 & 30 & 50 \\
6C02057 & 20 & 250 & 9 & 20 & 400 \\
6C02058 & 20 & 250 & 11 & 30 & 400 \\
6C02059 & 20 & 250 & 10 & 20 & 400 \\
6C02060 & 20 & 250 & 6 & 30 & 50 \\
6C02107 & 20 & 250 & 6 & 30 & 400 \\
6C02108 & 20 & 250 & 9 & 20 & 400 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

在固定HGB响应器下，十折均选中τ₀=20 s、k=250 m³的同一内部格点；对齐后的两气体平均RMSE也均低于同状态零时钟。因此本轮不能再笼统写为‘光谱与气体的所有时移识别均失败’。这一结果支持该响应器、状态与候选网格下稳定的预测对齐偏好；十折训练集重叠，既非十次独立物理标定，也不把粗网格内部最优等同于精确唯一参数。

HGB与PLS选中相同格点为0/10折；HGB的5%近优集合为6—11个候选。集合是损失敏感性集合，不是置信区域；候选范围、输入组和预算不由外层精度更改。两种响应器的计算形式与总计算成本不同，不据此声称普遍算法优劣。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/result_q2_clock_profiles.png}
\par\smallskip
\raggedright\small 图7：HGB同状态时钟诊断。左上为逐折相对内层最小损失的超额百分比再等炉平均；右上为各折5\%近优候选个数；下为内选时钟相对同状态零时钟的逐炉RMSE变化，负值较好。离散网格不插值成物理置信区域。
\end{minipage}
\end{center}

自由进度响应$g(v)=F\{C(v-\tau_0)-k\}$在函数类对平移封闭等条件下存在k与F原点的等价类；该条件性推导不自动否定独立光谱响应模型的可识别性。低频线性条件下，特征滤波$T_f$、输出惯性$T_g$及纯延迟τ会给出相位对齐$H\simeq\tau+T_g-T_f$，这也不是一般RMSE最优预测期公式。因此最佳H或clock不能直接读作物理纯延迟，详见澄清文档。

## 5. 第三问：光谱增量与跨炉、跨域泛化

### 5.1 因果输入与累计氧强对照

93维固定光谱库由82个分箱谱形、6个谱带对比、4个亮度/历史回落和1个封顶计数历史特征组成；谱形/对比使用含当前与过去4帧的中位数及4/20 s尾随EMA，亮度另含60 s均值。初值仅从第一帧延拓。95维融合加当前C及过去10 s累计氧端点斜率，不用Q1全炉中心平滑或离线供氧样条。归一化、残差与配置选择在相应训练炉内重建。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
完整H=0输入 & CO₂/CO RMSE & CO₂/CO R² & CO₂/CO体积相对误差 \\
\midrule\noalign{}
累计氧1维 & 2.243 / 6.152 & 0.825 / 0.880 & 0.079 / 0.089 \\
累计氧+流率 & 2.407 / 6.661 & 0.788 / 0.857 & 0.087 / 0.097 \\
谱带对比6维 & 3.581 / 11.155 & 0.533 / 0.600 & 0.089 / 0.153 \\
亮度4维 & 5.232 / 13.300 & 0.005 / 0.454 & 0.119 / 0.152 \\
分箱谱形82维 & 4.734 / 14.727 & 0.033 / 0.226 & 0.161 / 0.226 \\
光谱93维 & 3.762 / 11.265 & 0.474 / 0.583 & 0.123 / 0.179 \\
融合95维 & 2.439 / 6.886 & 0.788 / 0.857 & 0.075 / 0.112 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/result_q3_information_blocks.png}
\par\smallskip
\raggedright\small 图8：完整H=0的固定输入块对比。每种气体以自己的同协议累计氧RMSE作分母；低于1才较好。输入维数增加不自动带来跨炉可用信息。
\end{minipage}
\end{center}

为检验累计氧的优势是否完全可由已过去时间刻画，21:24另立固定时间基线合同。输入只用首帧以来的t/1000，不使用全炉时长或最终累计氧；同固定HGB、同目标及训练支持，另保留[C/1000,t/1000]二维对照。该补充发生在开发结果已知之后，不追认为预注册新测试。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
支持 & 输入 & CO₂/CO RMSE & CO₂/CO体积相对误差 \\
\midrule\noalign{}
full\_H0 & 已过去时间 & 3.116 / 8.157 & 0.082 / 0.135 \\
full\_H0 & 累计氧复算 & 2.243 / 6.152 & 0.079 / 0.089 \\
full\_H0 & 累计氧+时间 & 2.314 / 6.566 & 0.075 / 0.105 \\
common\_H0 & 已过去时间 & 3.150 / 8.578 & 0.094 / 0.134 \\
common\_H0 & 累计氧复算 & 2.303 / 6.405 & 0.079 / 0.089 \\
common\_H0 & 累计氧+时间 & 2.371 / 6.873 & 0.075 / 0.105 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

完整H=0上，累计氧在CO₂的9/10炉、CO的8/10炉误差低于时间基线，平均误差也更低。因此其经验优势不能完全由这里检验的同预算t单变量回归解释。增加t到C却没有改善两气体的宏RMSE，说明有限样本中加入已知输入也不保证更好迁移。这里比较预测表征，不据此证明供氧对烟气的因果效应；全部候选与不利炉次保留，未从外层成绩挑赢家。累计氧复算与既有相同支持的51956条气体预测逐值一致，属于重放核对，不是独立重复。

单个岭回归或PLS对照迁移较差，不能据此证明所有线性模型在数学上不可能有效。这里支持的是所检验特征与固定预算下的经验选择；光谱单模态仍需作为题面要求的实际输出，累计氧模型是界定额外信息的对照，不能取代光谱任务。

### 5.2 按炉交叉拟合残差，改善没有覆盖两个气体

对外层训练集合S、内层验证炉j和其中的残差训练炉l，基线需在同时排除j、l的集合$S_{-j,-l}$训练生成l的残差；修正器也不接触j。选好$\alpha\in\{0,0.1,0.25,0.5,1\}$后，在S内重新按炉交叉拟合残差，再预测外层炉，最后统一截非负。允许α=0回退，并不保证有限样本选择一定提升外层表现。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
共同H=0方案 & CO₂/CO RMSE & CO₂/CO R² & CO₂/CO体积相对误差 \\
\midrule\noalign{}
匹配累计氧基线 & 2.303 / 6.405 & 0.657 / 0.842 & 0.079 / 0.089 \\
光谱残差收缩 & 2.252 / 6.505 & 0.670 / 0.839 & 0.072 / 0.098 \\
融合残差收缩 & 2.257 / 6.648 & 0.673 / 0.833 & 0.069 / 0.102 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/process_q3_residual_change.png}
\par\smallskip
\raggedright\small 图9：光谱残差收缩相对同一累计氧基线的逐炉RMSE变化，负值较好。全部十炉保留，未以删除不利炉次制造增量。
\end{minipage}
\end{center}

CO₂平均RMSE的小幅下降与CO退步同时保留。不能看完外层结果后，只为一个气体选残差、另一个选基线，再把拼成的一对分数叫预先验证模型；这可以是下轮开发候选，但需要另行验证。窗口体积误差和点态RMSE也可出现不同方向。

### 5.3 分箱、UV扣除与低维控制没有消除增量不稳定

在相同H=0/20/60 s接收目标上，比较6个光谱候选与8个融合预算候选，后者允许C-only回退。内部边界整体+8 nm时保持350—1006 nm覆盖及41箱，仅改变82个谱形；物理分箱使用原生分片线性波长积分除带宽。两者沿用同输入的原箱亮度，隔离箱定义。UV候选逐帧减350—400 nm通道中位后截非负，封顶质量仍来自原始计数；它不是校准暗谱。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
共同H=0候选 & CO₂/CO RMSE & CO₂/CO体积相对误差 \\
\midrule\noalign{}
原93维 & 3.975 / 11.943 & 0.122 / 0.181 \\
积分分箱93 & 3.947 / 11.830 & 0.119 / 0.180 \\
移边界93 & 4.028 / 12.081 & 0.127 / 0.178 \\
UV扣除93 & 4.384 / 12.673 & 0.159 / 0.216 \\
仅对比6维 & 3.805 / 11.658 & 0.093 / 0.151 \\
累计氧 & 2.303 / 6.405 & 0.079 / 0.089 \\
原95维融合 & 2.415 / 7.156 & 0.068 / 0.108 \\
C+亮度5维 & 2.266 / 6.391 & 0.057 / 0.097 \\
内选融合预算 & 2.344 / 7.004 & 0.073 / 0.109 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/process_q3_representation_controls.png}
\par\smallskip
\raggedright\small 图10：共同H=0上的受控表示比较。左以原93维光谱误差为分母，右以累计氧误差为分母；分母不同已在图内注明。固定探索候选的局部较好成绩不能替代内层选择器的外层成绩。
\end{minipage}
\end{center}

物理积分仅产生很小变化，移动所有边界没有稳定帮助，UV扣除未提供支持其作为正式校正的结果。C+亮度这个固定候选在部分点态指标上较好，但CO体积误差可变差；融合预算内的嵌套选择器也未稳定超过C-only。不能把外层最优单项回填为事先选择。H=60 s时融合选择器对CO的十折均回退C-only，这些折不算光谱增益。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/raw_q3_band_boundaries.png}
\par\smallskip
\raggedright\small 图11：候选Na/K谱窗相对原/移动分箱边界的位置。每炉先排除该窗封顶帧后取中位谱并归一化，再按网格/前缀组取中位。该全炉描述不进入在线特征，也不证明真实标定误差。
\end{minipage}
\end{center}

### 5.4 假设性波长扰动与整域迁移分别解释

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/result_q3_axis_jitter.png}
\par\smallskip
\raggedright\small 图12：训练波长保持δ=0，外层目标炉的整套波长轴在特征构造前加−1/−0.5/0/0.5/1 nm；不按测试误差挑校正量。纵轴放大为相对各自名义模型的RMSE比，变化不是绝对误差或置信范围。
\end{minipage}
\end{center}

此LOHO扰动中，各固定版本的宏RMSE相对名义值变化总体约为-0.89%至3.38%。它检验有限范围轴偏差的敏感性，不验证实际偏差或一次标定能解决跨域问题。没有完成整域留出下的重新标定对照，不能把两个实验混为机制解释。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
迁移方向 & 输入 & CO₂/CO RMSE & CO₂/CO R² \\
\midrule\noalign{}
6B\_to\_6C & oxygen & 2.839 / 7.418 & 0.383 / 0.729 \\
6B\_to\_6C & optical93 & 3.953 / 14.430 & -0.220 / 0.051 \\
6B\_to\_6C & fusion95 & 2.947 / 10.126 & 0.340 / 0.508 \\
6C\_to\_6B & oxygen & 2.487 / 8.140 & 0.703 / 0.822 \\
6C\_to\_6B & optical93 & 6.581 / 33.457 & -1.002 / -1.879 \\
6C\_to\_6B & fusion95 & 2.906 / 9.406 & 0.610 / 0.764 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/research/b_deep5h_20261126/figures/result_q3_cross_domain.png}
\par\smallskip
\raggedright\small 图13：4个6B炉训练、6个6C炉测试及反向6→4的域迁移。每个方向的误差比以相同方向累计氧基线作分母；两方向源/目标数量与工况都不同，不将其视为平衡独立重复。
\end{minipage}
\end{center}

纯光谱整域迁移明显不稳，尤其6C→6B的CO。下面另列冻结版相同95维输入、完整H=0整炉留出的组合对照；每种气体的模型数/轮数明确列出，不将它写成完全相同计算成本的算法比较。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
组合策略 & 模型数×轮数 & CO₂/CO RMSE \\
\midrule\noalign{}
按行合并 & 1×150 & 2.439 / 6.886 \\
等炉加权合并 & 1×150 & 2.402 / 6.824 \\
单炉专家平均 & 9×150 & 4.408 / 9.493 \\
近总轮数专家平均 & 9×17 & 4.690 / 12.305 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}ll@{}}
\toprule\noalign{}
本轮共同H=0支持域组合 & CO₂/CO RMSE \\
\midrule\noalign{}
同支持合并95维 & 2.415 / 7.156 \\
内选专家/合并组合 & 2.418 / 7.056 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

在这些明确的输入/预算条件下，合并训练优于简单单炉平均。支持域加权组合的CO略好、CO₂略退，未稳定超过累计氧。按前缀分组也未自动解决问题。保留合并训练作为跨炉融合的主实现，有光谱输入与已验证可靠泛化仍是两项主张。

### 5.5 历史一炉冻结预测后揭标签检验

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}
  >{\raggedright\arraybackslash}p{(\linewidth - 6\tabcolsep) * \real{0.2500}}
  >{\raggedright\arraybackslash}p{(\linewidth - 6\tabcolsep) * \real{0.2500}}
  >{\raggedright\arraybackslash}p{(\linewidth - 6\tabcolsep) * \real{0.2500}}
  >{\raggedright\arraybackslash}p{(\linewidth - 6\tabcolsep) * \real{0.2500}}@{}}
\toprule\noalign{}
\begin{minipage}[b]{\linewidth}\raggedright
标签揭示前保存的固定候选
\end{minipage} & \begin{minipage}[b]{\linewidth}\raggedright
CO₂/CO RMSE
\end{minipage} & \begin{minipage}[b]{\linewidth}\raggedright
CO₂/CO R²
\end{minipage} & \begin{minipage}[b]{\linewidth}\raggedright
CO₂/CO体积相对误差
\end{minipage} \\
\midrule\noalign{}
累计氧 & 3.109 / 10.562 & 0.686 / 0.757 & 0.107 / 0.152 \\
93维光谱 & 6.706 / 13.322 & -0.459 / 0.613 & 0.304 / 0.261 \\
95维融合 & 2.834 / 10.174 & 0.739 / 0.774 & 0.021 / 0.132 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

原文件含10个候选、各1479行预测，全部20个气体评分保留；没有重新训练。旧QC和冻结记录早于替换标签捕获，支持这一炉后揭示检验的时间顺序。该炉融合相对累计氧有益，纯光谱较弱；它提供局部证据，不足以代表其他工况、新域或当前新开发算法。更不能从这些候选中按揭示后的最优成绩选择后，再报告无偏赢家。

## 6. 论文修订的采用与保留建议

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}
  >{\raggedright\arraybackslash}p{(\linewidth - 4\tabcolsep) * \real{0.3333}}
  >{\raggedright\arraybackslash}p{(\linewidth - 4\tabcolsep) * \real{0.3333}}
  >{\raggedright\arraybackslash}p{(\linewidth - 4\tabcolsep) * \real{0.3333}}@{}}
\toprule\noalign{}
\begin{minipage}[b]{\linewidth}\raggedright
问题
\end{minipage} & \begin{minipage}[b]{\linewidth}\raggedright
建议采用/保留
\end{minipage} & \begin{minipage}[b]{\linewidth}\raggedright
应撤回或缩小的表述
\end{minipage} \\
\midrule\noalign{}
Q1 & 保留记录网格、相干保护、饱和标记；增益T31/W7作审计候选；插值按缺口尺度解释 & 自然噪点准确率、统一最佳重构器、精确超量程峰高 \\
Q2 & 保留非负流率积分一致性；列参数/尾段敏感性；固定起点事件与响应器clock分开 & 累计量准确即流率准确、k即烟道容积、最优H即纯输运延迟 \\
Q3 & 纯光谱输出与供氧强对照并列；合并训练；小幅及不利增量均报告 & 光谱普遍无用、融合总体领先、按测试炉全程校准后称在线 \\
验证 & 十炉开发、两向整域、历史一炉后揭标签分别列出 & 把十折当独立重复、把新方法重测十炉称全新盲测 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

下一步最能改变物理结论的是独立源事件与采样系统响应、总气体流量/温压基准、枪流量日志、波长/暗谱标定，以及更多覆盖高流量的有标签新炉次。增加状态空间或卡尔曼结构可以表达动态假设，但不能替代这些缺失观测。现有烟气预测不升级为已验证炉内状态、真实脱碳率或闭环终点控制性能。

可用于英文论文的结果段落另存于论文修订建议_中英对照.md；其数字与本报告共用表格来源。该文件提供具体修订内容，不表示旧冻结论文已经修改。

## 7. 复现、完成范围和来源

新增结果保存在本研究目录，旧版462项交付文件及清单按哈希核对，未被本研究替换。Python负责数值计算与数据交换，比赛图实际由MATLAB绘制和导出，保留源文件、CSV/MAT、SVG/PNG/PDF/FIG及灰度预览。源代码和运行记录中的失败、修正与未执行项保留，不把聚合/绘图失败写成模型成功。独立数值组件回执与最终P2的范围分别记录，不能互相替代。

执行边界：688维clock只完成首炉计时pilot，不形成十炉结论；全量执行686维组由实测耗时决定。未执行额外供氧进度预测期、滤波合成扫描、工业状态空间新模型或新炉外部采集，不把讨论中的推导写成这些实验已完成。所有新增结果仍为开发性研究。

参考来源（访问日期2026-11-26；具体URL、哈希与读取范围见sources记录）：

[1] 2026 APMCM Problem B题面、附件1—10及补齐附件1。

[2] NIST, Strong Lines of Potassium / Sodium；空气波长线表，仅用于候选谱带核对。

[3] SciPy官方文档，scipy.linalg.svd；本轮实现采用直接SVD，不通过矩阵求逆补全。

[4] scikit-learn官方文档，Common pitfalls and recommended practices；数据泄漏与训练内变换。

[5] scikit-learn官方示例，Nested versus non-nested cross-validation；选择与评估分离。

[6] Cawley, G. C.; Talbot, N. L. C. On Over-fitting in Model Selection and Subsequent Selection Bias in Performance Evaluation. JMLR, 2010, 11:2079–2107。出版页/摘要已读取，不冒称本轮全文审读。
