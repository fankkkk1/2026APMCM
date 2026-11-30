# B题完整数据详细解答：十炉统一重建、时延与跨炉预测

2026年11月26日更新。依据新补齐的附件1，当前十炉均有CO₂、CO标签，共13,589条记录、每条2,047个光谱通道。本报告是三问的技术解答与真实计算结果，不是已排版完成的英文参赛论文。

## 一、先明确这次更新改变了什么

新版附件1仍为6B03205，1,479帧、0—739 s。原序号、时间、波长、全部光谱与累计供氧逐元素一致；只有CO₂、CO补齐。CO₂为0.06—21.74 m³/s，CO为0—59.04 m³/s。题面表1的若干示例行也与新记录吻合。其余九炉沿用原只读附件。

因此，第一问的输入与供氧重建的输入未改变，已有十炉结果在逐值核对后仍适用；所有用到气体的重建、相关、时延拟合和训练验证，均改为十炉重新计算。旧版“附件1没有真值、不能评分”的限制已撤销。原先九炉结论与旧论文草稿保留为历史版本，不作为本报告的十炉结论。

当前最重要的数值结论是：

- 光谱采用保留相干闪烁的局部候选处理及原网格双线性重建；26,933个候选点被修补，约占全部节点的0.0968%。这些是规则输出，不是已知真实噪点。
- 固定10 s起点的起始事件预测，在CO₂阈值1 m³/s时，十炉整炉留出MAE为3.214 s，固定时间基线为7.067 s。这个量是表观起始等待时间，不是分离出的纯烟道输运时间。
- 十炉H=0、保留全部原始标签的等炉平均RMSE：累计氧基线为2.243 / 6.152 m³/s，93维纯光谱为3.762 / 11.265，95维融合为2.439 / 6.886，配对顺序均为CO₂/CO。融合不能据此宣称总体优于累计氧。
- 补标前冻结的附件1预测现在可以独立核对：这项核对不重新训练，也不与后续十炉开发评分混合。

## 二、题目目标、符号与数据口径

第一问输出十个连续光谱曲面；第二问输出每炉六类连续函数$q,C,g_2,g_1,G_2,G_1$，四项供氧关系和不同流量下的等效时延；第三问输出仅依赖当前及过去输入的烟气软测量/预测、十炉整炉留出检验和跨炉融合比较。

记$t_i=0.5(i-1)$ s，$I_h(t_i,\lambda_l)$为第$h$炉原光谱。$C$是原累计氧，$\widehat C$是离线积分拟合累计量，$C^a$是在线实际可用的非减计数时钟，三者不得混用。$g_2,g_1$分别为CO₂与CO的接收端流量；$G_j(t)=\int_0^t g_j(s)\,ds$为观测窗口累计体积。

气体列名虽写“浓度”，题面明确其数值含义是m³/s；积分按m³处理，不改释为百分比。温压基准、仪表校准、漏风、后燃烧及物料库存不全，不能据现有数据验证全转炉碳氧物料衡算。积分只覆盖文件接收窗口，不自动等于全吹炼周期排放。

两套实际波长坐标分别为340.535—1027.963 nm与339.390—1023.303 nm，均不是严格等距。第一问保留各炉原轴；第三问依据真实波长分箱或积分，不能直接按相同列号拼接。按共同波长区间处理也不等于已经完成谱线物理校准。

主分析保留全部13,589行。附件5从376.0 s、附件7从717.5 s起的两段同步塌陷，原因仍未知；仅作独立质量情景排除23+120=143行，得到13,446行。重复保持值保留时间权重，不能仅凭相同就断言没有新测量，也不能将相邻帧视为独立炉次。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/flow_overall_model.png}
\par\smallskip
\raggedright\small 图1：十炉完整数据的三问结构。离线重建与在线原始前缀特征分开，验证按整炉分组。
\end{minipage}
\end{center}


\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
附件/炉号 & 帧数 & 终点/s & 修补候选点 & 65535记录数 \\
\midrule\noalign{}
1/6B03205 & 1479 & 739.0 & 3851 & 0 \\
2/6B03206 & 1311 & 655.0 & 2714 & 13 \\
3/6B03270 & 1413 & 706.0 & 3163 & 0 \\
4/6B03271 & 1420 & 709.5 & 2952 & 10 \\
5/6C02057 & 775 & 387.0 & 1260 & 4168 \\
6/6C02058 & 1343 & 671.0 & 2275 & 5805 \\
7/6C02059 & 1555 & 777.0 & 2962 & 100 \\
8/6C02060 & 1373 & 686.0 & 2519 & 326 \\
9/6C02107 & 1459 & 729.0 & 2571 & 2110 \\
10/6C02108 & 1461 & 730.0 & 2666 & 2273 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


## 三、第一问：异常候选与十炉连续光谱

### 3.1 异常定义必须保留真实相干变化

对每一通道取中心9帧时间窗口；边界用最近帧延拓。设局部中位数为$m_{il}$、MAD为$d_{il}$，定义

$$z_{il}=\frac{I_{il}-m_{il}}{\max(1.4826d_{il},1)}.$$

先取$|z_{il}|>6$作为候选，再执行三个保留条件：节点为65535；同帧至少25%的通道同时变化；或左右各两通道中至少两点同号且$|z|\ge3$。只有不满足这些相干支持条件的孤立候选，才用局部时间中位数替换。处理位置、原值、替换值、时间、波长、z和邻域支持均保留。

这一规则实际修补26,933点，各炉比例0.0794%—0.1272%；所有未修补点与65535节点保持原值。没有干净光谱真值，所以不能把标记比例或实现一致性写成“去噪准确率”。Q1的中心窗口仅用于离线分析，不进入Q3在线输入。

整帧抬高不自动删除，但也不能仅凭跨波长相干就证明全部为真实火焰；火焰变化和仪器增益仍可能混合。65535作为疑似截尾处理，在截尾假设下只给潜在强度的下界。附件5/6/9/10的宽带高占比截尾帧分别贡献其90.4%/88.3%/84.4%/92.0%的封顶节点，因此不能把所有封顶都解释成钾双线窄峰。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/raw_q1_native.png}
\par\smallskip
\raggedright\small 图2：原始波长轴上的中位光谱及附件6逐波长封顶比例。封顶位置不仅是单一窄线带。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/process_q1_repair.png}
\par\smallskip
\raggedright\small 图3：一个规则标记点的原始/处理后局部时间曲线，以及各炉修补比例。图中修补仅表示规则执行。
\end{minipage}
\end{center}



### 3.2 连续曲面的具体表达

在原时间—波长矩形网格的一个单元内，令$\alpha=(t-t_i)/(t_{i+1}-t_i)$、$\beta=(\lambda-\lambda_l)/(\lambda_{l+1}-\lambda_l)$。对四个处理后角点取

$$S_h(t,\lambda)=\sum_{a=0}^1\sum_{b=0}^1w_a(\alpha)w_b(\beta)\widetilde I_{h,i+a,l+b},\qquad w_0(s)=1-s,\quad w_1(s)=s.$$

权重非负且和为1，因此曲面连续、保留处理节点、不产生四角范围外的插值过冲。它是分片连续重建，并非宣称处处可导或恢复真实高频过程；观测域以外不外推。完整原网格数组保留，三维图仅为可读性降采样显示，纵轴和颜色为$\log_{10}(1+I/I_{ref})$，$I_{ref}$为一个记录强度单位。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q1_surfaces_1.png}
\par\smallskip
\raggedright\small 图4：附件1—5连续光谱，紫点标记采样展示的65535节点；不绘制不稳定的超量程峰高。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q1_surfaces_2.png}
\par\smallskip
\raggedright\small 图5：附件6—10连续光谱。各图保留本炉真实波长轴，显示网格每5帧、8通道取一点并保留端点，完整数组未降采样。
\end{minipage}
\end{center}


### 3.3 为什么以线性重建为默认

检验先删除整块，再对保留观测拟合：时间方向删除2/4/10帧，位置为20%/50%/80%；波长方向在403/600/800 nm附近删除连续10通道。隐藏值及其质量标记不参与拟合。三种方法的比较对象、坐标和缺口相同，先炉内平均、再等炉平均。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
缺口方向 & 方法 & 相对L2 & 绝对RMSE \\
\midrule\noalign{}
time & PCHIP & 0.44244 & 5053.26 \\
time & linear & 0.43021 & 4921.65 \\
time & log\_rank8 & 0.42890 & 4979.64 \\
wavelength & PCHIP & 0.03781 & 163.68 \\
wavelength & linear & 0.03510 & 147.07 \\
wavelength & log\_rank8 & 0.03274 & 171.52 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}



低秩候选在对数域估计逐帧中心及波长中心，采用秩8分解，封顶位置迭代投影到下界，再对低维因子作线性插值。它的相对L2略低，但绝对RMSE在两轴都高于线性；原始与另一套遮块协议的150次拟合有91次达到20次预算仍未满足容差。因此不能只挑相对指标宣布低秩优越。

时间缺帧误差远高于缺波段误差，反映未观测闪烁难以由邻帧确定。这里评价的是被遮盖的原始记录，不是已知干净信号，也不是先用全数据清洗再遮盖的乐观分数。

进一步在六个固定人工/自然截尾案例中检查20/100/300次迭代，全部在300次仍未收敛；附件6一例估计最大值从约$1.48\times10^5$漂移至$2.58\times10^6$，尽管下界约束始终满足。故本题采用“封顶保留+质量标记”，不把该原型的外推峰高作为精确物理结果。这不否定所有加入额外正则或仪器信息的低秩方法。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q1_blocks.png}
\par\smallskip
\raggedright\small 图6：相同遮块下的逐炉相对L2比较。炉次是类别，点之间不连线；绝对RMSE见上表。
\end{minipage}
\end{center}



## 四、第二问：供氧、烟气、累计体积与时延

### 4.1 供氧用“非负流率+积分”建模

不直接对阶梯计数差分解释瞬时真流量。取非负三次B样条基$B_r$：

$$q(t)=\sum_{r=1}^R a_rB_r(t),\quad a_r\ge0,\qquad\widehat C(t)=C(0)+\int_0^tq(s)\,ds.$$

先仅由保留观测线性补足原网格，得到不含隐藏真值的安全计数。令$s_C$为该安全计数相邻正增量的中位数与0.01 m³的较大者，$s_q=s_C/(0.5s)$，$\xi=a/s_q$。记$n=|\mathcal O|$，$m_D$为$D_2$的行数（分母至少取1）。实际目标为

$$\min_{\xi\ge0}\frac1n\sum_{i\in\mathcal O}\rho_{1.345}\!\left(\frac{\widehat C(t_i)-C_i}{s_C}\right)+\frac{\eta}{2m_D}\Vert D_2\xi\Vert_2^2.$$

Huber损失在$|e|\le\delta$时为$e^2/2$，否则为$\delta(|e|-\delta/2)$；尺度用于数值归一化，不冒称测量噪声标准差。迭代重加权与有界最小二乘求解，最终权重为$\min(1,1.345/|e|)$，异常残差被降权而非凭曲线外观删除。

节点间距5/10/20 s、惩罚$10^{-5}/10^{-3}/10^{-1}$按缺口验证选择；在最小误差2%范围内选较粗节点和较强惩罚，2%是预先声明的简约规则。独立嵌套评价每炉四个20点外缺口，内层另设32%/68%缺口；先移除隐藏值再定尺度和参数。

累计量缺口RMSE：非负积分3.5454 m³、线性3.6181、GCV3.8348。此实验本来覆盖全部十炉，其输入未变，故核对后继承。新轮又对十炉选定模型重新拟合，保存完整目标轨迹、状态和系数，结果与原曲线在数值容差内一致。它验证累计量重建和导数—积分一致性，不能当成瞬时流量真值误差。


\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
炉号 & 平均q/(m³/s) & 累计量拟合RMSE/m³ & IRLS次数 & 稠密网格最小q \\
\midrule\noalign{}
6B03205 & 4.587 & 1.738 & 2 & 0.7156 \\
6B03206 & 5.067 & 1.909 & 4 & 1.5493 \\
6B03270 & 4.717 & 2.152 & 3 & 1.9237 \\
6B03271 & 4.828 & 2.569 & 5 & 2.3221 \\
6C02057 & 9.137 & 4.379 & 8 & 0.0959 \\
6C02058 & 4.975 & 2.535 & 8 & 2.1790 \\
6C02059 & 4.635 & 1.924 & 8 & 1.3959 \\
6C02060 & 4.821 & 1.859 & 3 & 0.0000 \\
6C02107 & 4.672 & 1.818 & 2 & 0.4940 \\
6C02108 & 4.779 & 1.826 & 2 & 1.4121 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}



### 4.2 烟气先审计孤立脉冲，再连续重建

采用保留持久阶跃的规则：中心21点中位数/MAD，以$\max(1.4826MAD,0.05)$ m³/s为尺度，$|z|>6$为候选。只修补1—5点、两端相距不超过3 s的返回型孤立脉冲；两端差不超过脉冲幅度的一半，且块内每一点均须在同一方向超过两端至少3个局部尺度。满足者用两端线性插值，长尾变化与不支持的候选保留。

主规则在十炉两气体中得到两个候选块、共4点，均不满足修补条件，所以实际修补数为0。阈值4/6/8与尺度下限0.02/0.05/0.1均保存敏感性结果。这说明当前规则没有充分依据删除这些点，不等于证明数据无异常。合成阶跃与正负短脉冲仅检验程序，不是真实检出率证据。

每个气体缺口检验必须先删除隐藏点，再仅对保留观测作上述审计。线性、PCHIP和GCV均使用同一处理后的保留输入，评分对照未改动的隐藏原值。禁止先全数据去异常、再遮块造成信息泄漏。Q3标签始终使用原始记录。

连续气体主曲线采用GCV平滑三次样条$s_j(t)$并截为非负：

$$g_j(t)=\max\{0,s_j(t)\},\qquad G_j(t)=\int_0^t g_j(v)\,dv.$$

在样条结点和实根处分段，利用多项式原函数只累计正值段。这样非负流量与非减累计量一致，不把有负值的原样条直接积分。它是在明确异常审计之后的数值样条，不被改称为已完成全面稳健仪表标定。


\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
气体 & 方法 & 十炉平均RMSE/(m³/s) & MAE/(m³/s) \\
\midrule\noalign{}
CO & GCV\_nonnegative & 0.21077 & 0.18388 \\
CO & PCHIP & 0.27576 & 0.24020 \\
CO & linear & 0.20792 & 0.18131 \\
CO2 & GCV\_nonnegative & 0.08143 & 0.06845 \\
CO2 & PCHIP & 0.10103 & 0.08461 \\
CO2 & linear & 0.08621 & 0.07372 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


CO的线性误差略低、CO₂的非负GCV略低，没有一种方法对两种气体同时占优。精确正值积分与0.05 s梯形复算的最大差为0.000772 m³；这是拟合函数的积分一致性，不是排放真值误差。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/raw_q2_signals.png}
\par\smallskip
\raggedright\small 图7：附件5末段氧计数跳增与烟气同步下跌。主分析保留原记录，另设质量情景。
\end{minipage}
\end{center}


### 4.3 每炉六类曲线与窗口体积

十炉全部$q,\widehat C,g_2,g_1,G_2,G_1$曲线见附录。下表累计氧给原始窗口增量，气体给非负曲线精确积分；二者不是已闭合的物料衡算。表内CO占比定义为$G_1/(G_1+G_2)$，分母仅含测到的CO与CO₂，不是含N₂等组分的全烟气体积分数。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llllll@{}}
\toprule\noalign{}
炉号 & 终点/s & 氧增量/m³ & CO₂积分/m³ & CO积分/m³ & CO两气体占比/\% \\
\midrule\noalign{}
6B03205 & 739.0 & 3391.33 & 9350.41 & 24869.17 & 72.68 \\
6B03206 & 655.0 & 3319.06 & 9633.84 & 16980.56 & 63.80 \\
6B03270 & 706.0 & 3328.96 & 10032.74 & 23386.43 & 69.98 \\
6B03271 & 709.5 & 3424.90 & 10539.06 & 18606.56 & 63.84 \\
6C02057 & 387.0 & 3536.60 & 4843.07 & 11029.75 & 69.49 \\
6C02058 & 671.0 & 3339.14 & 8385.10 & 20442.86 & 70.91 \\
6C02059 & 777.0 & 3601.39 & 9858.41 & 20240.03 & 67.25 \\
6C02060 & 686.0 & 3306.63 & 9034.55 & 21374.06 & 70.29 \\
6C02107 & 729.0 & 3405.00 & 10989.26 & 21411.12 & 66.08 \\
6C02108 & 730.0 & 3487.91 & 10353.30 & 19304.11 & 65.09 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


第十炉补入后，CO体积占比范围应重新由本表读取，不能沿用旧九炉的64%—71%范围。附件1原始梯形积分为CO₂ 9350.400、CO 24869.075 m³；它与本表拟合后积分有定义差异，不能混作同一数值。


### 4.4 与累计供氧的四项关系

保留参数曲线$(\widehat C(t),g_j(t))$、$(\widehat C(t),G_j(t))$；累计氧有平台时不强制把气体写成单值$g(C)$。完整数据逐炉Pearson相关为：



\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
炉号 & C---CO₂ & C---CO & C---累计CO₂ & C---累计CO \\
\midrule\noalign{}
6B03205 & 0.116 & 0.644 & 0.993 & 0.980 \\
6B03206 & 0.197 & 0.882 & 0.992 & 0.958 \\
6B03270 & -0.020 & 0.930 & 0.993 & 0.967 \\
6B03271 & 0.082 & 0.871 & 0.992 & 0.958 \\
6C02057 & -0.130 & 0.636 & 0.995 & 0.985 \\
6C02058 & 0.032 & 0.884 & 0.996 & 0.972 \\
6C02059 & -0.199 & 0.537 & 0.996 & 0.974 \\
6C02060 & 0.173 & 0.840 & 0.999 & 0.978 \\
6C02107 & 0.249 & 0.896 & 0.998 & 0.975 \\
6C02108 & 0.187 & 0.906 & 0.998 & 0.966 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}



累计量共同随时间上升，会产生很高相关；这不独立证明线性因果机制。仅在$q>0$且曲线可微的区间，有

$$\frac{dG_j}{d\widehat C}=\frac{g_j}{q}.$$

它解释气体体积相对供氧进度的局部斜率，而不是氧利用率。主阶段回归同时保存600—2800、800—2400、1000—2200 m³三种窗口，避免只挑最有利区间。高流量炉较小的累计比值与分母q较大一致，但不能据此宣布跨炉严格反比。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_relations.png}
\par\smallskip
\raggedright\small 图8：十炉四项供氧关系。新补标炉为蓝色，高流量炉为橙色，其余八炉为灰色；全部保留原观察尾段。
\end{minipage}
\end{center}



### 4.5 时延一：可验证的固定起点事件预测

阈值事件$t_{on}$取原CO₂第一次达到阈值的采样时刻。固定在10 s作预测，只以0—10 s原累计氧的带截距OLS斜率估$q_{early}$。比较训练炉起始时间均值、$k_{on}/q_{early}$、以及非负$\tau_{on}+k_{on}/q_{early}$；每次留出整炉，用其余九炉估参数。

禁止先用$C(t_{on})/t_{on}$反算流量，再把起始时间对其倒数回归；那会在预测量中使用待解释的起始时刻。当前事件法没有这种恒等式泄漏。


\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
CO₂阈值/(m³/s) & 固定时间MAE/s & 进度/早期流量MAE/s & 常数+进度MAE/s \\
\midrule\noalign{}
0.5 & 6.822 & 3.602 & 5.561 \\
1 & 7.067 & 3.214 & 4.750 \\
2 & 6.711 & 2.763 & 3.969 \\
3 & 7.156 & 3.086 & 4.781 \\
5 & 9.011 & 5.289 & 8.534 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


阈值1下逐炉检验：

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
炉号 & 早期q/(m³/s) & 实测起始/s & 预测/s & 有符号误差/s \\
\midrule\noalign{}
6B03205 & 2.428 & 50.0 & 45.201 & -4.799 \\
6B03206 & 2.435 & 42.0 & 45.908 & 3.908 \\
6B03270 & 2.476 & 49.0 & 44.352 & -4.648 \\
6B03271 & 2.512 & 48.5 & 43.692 & -4.808 \\
6C02057 & 7.198 & 17.0 & 15.385 & -1.615 \\
6C02058 & 2.155 & 48.5 & 51.865 & 3.365 \\
6C02059 & 2.170 & 50.0 & 51.248 & 1.248 \\
6C02060 & 1.999 & 52.0 & 56.035 & 4.035 \\
6C02107 & 2.372 & 48.0 & 46.588 & -1.412 \\
6C02108 & 2.173 & 49.0 & 51.300 & 2.300 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


在十炉上作描述性全样本拟合，阈值1的$k_{on}=110.869$ m³；阈值0.5—3给103.526—125.864 m³。全样本常数+反比拟合为$\tau_{on}=5.303$ s、$k_{on}=98.511$ m³；它不能替代上表样本外误差，增加常数项并未改善留出MAE。

如果将起始等待时间作为工程等效滞后，并采用近似恒定供氧，得到$\tau_{app}(q)\approx110.869/q$。下表范围仅来自阈值0.5—3的敏感性，不是置信区间，也不是纯输运测量。校准用的是早期$q$（范围1.999—7.198 m³/s），高于此范围的流量只是外推情景。


\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
恒定流量情景/(m³/s) & 阈值1表观时间/s & 阈值0.5---3范围/s \\
\midrule\noalign{}
2.4 & 46.2 & 43.1---52.4 \\
4 & 27.7 & 25.9---31.5 \\
5 & 22.2 & 20.7---25.2 \\
6.5 & 17.1 & 15.9---19.4 \\
9 & 12.3 & 11.5---14.0 \\
12 & 9.2 & 8.6---10.5 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}



反应达到可检阈值的等待与气体输运都可能随1/q缩放；只有一个高流量炉，不能据反比规律把两者分离。因此这张表可以回答明确假设下的等效时间尺度，不能当作已标定的烟道时延表。

### 4.6 时延二：变流量进度时钟及其识别边界

令$C^a$为决策时已经可用的原始非减计数的分段线性函数。对$k>0$定义

$$u(v)=\left(C^a\right)^{-1}_{first}\!\left(C^a(v-\tau_0)-k\right),\qquad\tau_{eff}(v)=v-u(v).$$

精确平台值取首次达到时刻，平台之后的插值使用上升前的最后平台点；没有足够历史则标记不可用，不夹到首帧。当$k=0$时单独约定$u(v)=v-\tau_0$，避免平台上的首次达到逆误使零进度基线产生额外等待。

恒定正流量下退化为$\tau_0+k/q$；一般变流量下，$k>0$时有$\tau_{eff}=\tau_0+k/\bar q^a$，其中$\bar q^a$为对应计数区间平均率，不是无条件用当前瞬时q替代。这是有效供氧进度，不把k当烟道容积。



扩展网格$\tau_0\in\{0,10,20,30\}$ s，$k\in\{0,50,100,150,250,400\}$ m³，在所有候选均有历史的相同10,785个接收目标上做训练组内选择。十折选择如下；5%近优集合是描述性阈值，不是置信区域。

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
留出炉 & τ₀/s & k/m³ & 近优候选数 \\
\midrule\noalign{}
6B03205 & 30.0 & 400.0 & 6 \\
6B03206 & 30.0 & 100.0 & 22 \\
6B03270 & 30.0 & 50.0 & 20 \\
6B03271 & 30.0 & 50.0 & 19 \\
6C02057 & 20.0 & 400.0 & 16 \\
6C02058 & 30.0 & 400.0 & 16 \\
6C02059 & 20.0 & 400.0 & 24 \\
6C02060 & 30.0 & 50.0 & 20 \\
6C02107 & 30.0 & 400.0 & 17 \\
6C02108 & 20.0 & 400.0 & 19 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


k=400上界出现6/10折，τ₀=30上界出现7/10折，近优集合为6—24个候选。740次PLS数值拟合均完成，最大迭代172/2000；因此不能把不唯一仅解释成求解器没有收敛。



局部纯延迟+一阶惯性诊断另固定接收窗100—220 s，比较线性与二次背景趋势，延迟0—80 s、惯性常数0/2/5/10/20/40/60 s。改变趋势形式后延迟估计明显变化。当前数据与这些模型没有唯一确定纯输运时间；该负面结果必须保留。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/process_q2_delay.png}
\par\smallskip
\raggedright\small 图9：固定10 s起点的十炉起始预测，以及背景趋势改变时的局部时延敏感性。
\end{minipage}
\end{center}



### 4.7 积分为何仍留在接收时间轴

时间对应$u\leftrightarrow v$给出的$g(v(u))$只是接收尺度的源状态代理，不自动成为炉口真实流率。若额外假设同一气体包守量、时间映射可微且两处计数导数为正，则

$$r_{source}(u)\,du=g_{receiver}(v)\,dv,\qquad r_{source}(u)=g_{receiver}(v(u))\frac{dv}{du}.$$

由进度时钟还有$dv/du=q^a(u)/q^a(v-\tau_0)$。平台处不满足这些可微条件，且实际还有温压、混合和反应问题。因此没有用未经验证的源流率作总排放积分；报告的$G$始终在原接收轴上计算。

## 五、第三问：光谱软测量、十炉留出与融合

### 5.1 首先定义“实时预测”

$$\widehat g_j(t+H)=\max\{0,f_j(\boldsymbol x_{0:t})\}.$$

$H=0$是当前接收读数软测量，$H>0$才是提前预测。它们都不等于已经测到炉口当前状态；后者依赖尚未独立识别的时延。Q2时钟用于检验对应关系，不把最优移位或最优预测期自动认作物理时延。

在线输入直接从原始光谱及已有计数构造。禁用Q1全炉重建、中心平滑、未来峰值、最终吹炼时长和离线样条流量。所有输入可用时刻均早于或等于预测起点；气体真值只用作历史训练标签和独立留出评分。

### 5.2 两套特征必须分开复现

**54维光谱/70维融合。** 在共同物理波长域内，对原生分片线性谱做精确带积分平均，构造43个粗波段及亮度、局部对比、饱和比例等54维量；特征滤波常数0/5/15/60 s只在训练组内选择。加16个过程历史变量得到70维：时间、累计氧、4 s及10 s计数斜率，在0/2/5/10 s四种滞后取值。

**固定93维光谱/95或109维融合。** 350—1006 nm分为41个16 nm箱，取各箱原生通道均值，先做含当前及过去4帧的中位数。41维对数谱形分别取4/20 s指数平均，共82维；三个谱带—连续带对比取4/20 s共6维；再加4/20/60 s亮度、相对历史最大亮度的回落、4 s封顶计数，共5维。总计93。加累计氧和10 s斜率得到95维；改加16过程历史得到109维。这套4/20/60 s固定，不声称也是每折内选。

两套特征都依据真实波长，而不是相同列号；93维保留原生箱均值的实际定义，不把它写成54维的精确带积分。其性能差异涉及多项结构，不能归因于某一个未经单独消融的模块。名义763—772等谱带也不代表已精确完成元素谱线标定。

指数平均在$T_f>0$时为下式；$T_f=0$单独定义为$z_i=x_i$，不计算除零表达式：

$$z_i=(1-\alpha)z_{i-1}+\alpha x_i,\qquad\alpha=1-e^{-0.5/T_f}.$$

首帧初始化，运行历史最大值仅使用已发生样本。$T_f$是特征记忆尺度，不是气体输运时间。对原始前缀和修改未来值的检验已确认所用特征的因果性。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/raw_q3_domains.png}
\par\smallskip
\raggedright\small 图10：十炉的平均供氧与光学输入域差异；高流量仅一个炉次，原始域覆盖不均匀。
\end{minipage}
\end{center}



### 5.3 模型、划分和指标

模型族为PLS和浅层HGB。PLS缩放与成分数4/8/12在训练炉内选择；HGB每种气体分别训练，150轮、学习率0.05、至多7叶、叶最少50点、L2=1、不启用自动早停、固定种子20261126。固定93维对照不按外层成绩重挑时间常数。

十次整炉留出，每次只用其余九炉训练，内层为三折按炉分组；不随机拆相邻帧。主口径全部原始标签，质量屏蔽另算。每炉计算RMSE、MAE、$R^2$与接收窗口体积误差：

$$RMSE_h=\sqrt{\frac1{n_h}\sum_i(\widehat g_{hi}-g_{hi})^2},\quad R_h^2=1-\frac{\sum_i(\widehat g_{hi}-g_{hi})^2}{\sum_i(g_{hi}-\bar g_h)^2},\quad E_{G,h}=\frac{|\widehat G_h-G_h|}{G_h}.$$

宏平均为十炉指标的算术平均；真正pooled RMSE是在全部留出点上先汇总平方误差再开方，两者单列。积分按各炉连续接收段分别计算再汇总，不跨时间重置或屏蔽缺口积分。训练行等权与训练炉等权也明确区分。

### 5.4 H=0完整数据结果

下表全部为十炉、13,589个留出目标，单元格配对顺序CO₂/CO。所有HGB参数相同，差别是输入与预先声明的滤波策略。


\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
HGB输入 & 维数 & 宏RMSE/(m³/s) & 宏R² & 平均窗口体积相对误差 \\
\midrule\noalign{}
仅累计氧 C & 1 & 2.243 / 6.152 & 0.825 / 0.880 & 0.079 / 0.089 \\
C + 10 s流量 & 2 & 2.407 / 6.661 & 0.788 / 0.857 & 0.087 / 0.097 \\
16维过程历史 & 16 & 2.504 / 6.721 & 0.773 / 0.857 & 0.088 / 0.111 \\
54维光谱 & 54 & 4.695 / 15.423 & 0.164 / 0.245 & 0.171 / 0.256 \\
93维光谱 & 93 & 3.762 / 11.265 & 0.474 / 0.583 & 0.123 / 0.179 \\
54光谱+16过程 & 70 & 2.427 / 6.971 & 0.788 / 0.855 & 0.071 / 0.102 \\
93光谱+2过程 & 95 & 2.439 / 6.886 & 0.788 / 0.857 & 0.075 / 0.112 \\
93光谱+16过程 & 109 & 2.399 / 7.163 & 0.794 / 0.846 & 0.066 / 0.112 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


PLS对照：

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
输入 & 宏RMSE CO₂/CO & 宏R² CO₂/CO \\
\midrule\noalign{}
optical & 5.351 / 13.191 & -0.243 / 0.493 \\
fusion & 6.018 / 11.788 & -1.452 / 0.568 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


在当前特征与预算下，累计氧仍是较强的总体预测量。93维纯光谱优于本轮54维纯光谱，但都没有总体超过累计氧；95/70/109维融合也没有稳定超越它。PLS在一些CO₂折上的迁移很差，不能把其数值完成等同于预测有效。

因此建议保留两类可使用输出：仅光谱输入时的HGB软测量模型；过程计数可用时的累计氧基线与融合对照。若选择93维作为光谱实现，它是基于当前开发比较的建议，不是未经触碰测试后的优胜证明。不能由此泛化成“光谱无用”，也不能为了题面融合叙事强称已获得总体增益。



真正按全部留出点计算的pooled结果如下，不与上表宏平均混写：

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lll@{}}
\toprule\noalign{}
输入 & pooled RMSE CO₂/CO & pooled R² CO₂/CO \\
\midrule\noalign{}
C-only & 2.314 / 6.663 & 0.836 / 0.878 \\
optical93 & 4.034 / 12.178 & 0.503 / 0.592 \\
fusion95 & 2.497 / 7.465 & 0.810 / 0.847 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


### 5.5 每炉都要检验，不能只给平均数



CO2逐炉RMSE/R²：

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
留出炉 & 累计氧 & 93维光谱 & 95维融合 \\
\midrule\noalign{}
6B03205 & 3.109 / 0.686 & 6.706 / -0.459 & 2.834 / 0.739 \\
6B03206 & 2.234 / 0.879 & 5.057 / 0.380 & 3.058 / 0.773 \\
6B03270 & 2.031 / 0.899 & 3.491 / 0.700 & 2.306 / 0.869 \\
6B03271 & 1.932 / 0.895 & 3.383 / 0.679 & 2.348 / 0.845 \\
6C02057 & 2.468 / 0.696 & 3.424 / 0.415 & 3.374 / 0.432 \\
6C02058 & 1.802 / 0.874 & 5.166 / -0.033 & 1.753 / 0.881 \\
6C02059 & 3.137 / 0.757 & 3.524 / 0.693 & 3.501 / 0.697 \\
6C02060 & 1.381 / 0.921 & 2.269 / 0.787 & 1.515 / 0.905 \\
6C02107 & 2.013 / 0.845 & 2.850 / 0.690 & 1.985 / 0.850 \\
6C02108 & 2.326 / 0.800 & 1.745 / 0.888 & 1.715 / 0.891 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


CO逐炉RMSE/R²：

\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
留出炉 & 累计氧 & 93维光谱 & 95维融合 \\
\midrule\noalign{}
6B03205 & 10.562 / 0.757 & 13.322 / 0.613 & 10.174 / 0.774 \\
6B03206 & 5.398 / 0.929 & 9.632 / 0.773 & 8.351 / 0.829 \\
6B03270 & 7.670 / 0.884 & 15.819 / 0.505 & 8.892 / 0.844 \\
6B03271 & 5.676 / 0.917 & 9.241 / 0.780 & 7.696 / 0.848 \\
6C02057 & 4.996 / 0.901 & 8.991 / 0.680 & 4.188 / 0.931 \\
6C02058 & 2.844 / 0.975 & 22.472 / -0.577 & 5.283 / 0.913 \\
6C02059 & 7.654 / 0.825 & 10.173 / 0.691 & 10.504 / 0.671 \\
6C02060 & 4.436 / 0.935 & 7.504 / 0.813 & 4.396 / 0.936 \\
6C02107 & 4.057 / 0.942 & 8.563 / 0.741 & 3.593 / 0.954 \\
6C02108 & 8.226 / 0.732 & 6.935 / 0.810 & 5.783 / 0.868 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


各炉完整观测/留出预测曲线见附录，并保留负R²、不利炉次和完整尾段。第一炉的95维冻结预测较累计氧好，不意味着全部十炉均得到同样增益；测试高流量炉时，训练里没有同级高流量样本，必须作为域外迁移风险解释。


### 5.6 模型怎样跨炉融合

每个外层留出折比较：九炉合并训练（行等权）、合并但每炉总权重相等、九个单炉模型预测平均。专家方案分别用每专家150轮与17轮，预算为9×150和9×17，而合并为1×150；这些不是相同墙钟开销。下表固定95维输入，完整数据评分：



\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
策略 & 总轮数/每气体 & 宏RMSE CO₂/CO & 平均体积误差CO₂/CO \\
\midrule\noalign{}
pooled\_rows150 & 1×150 & 2.439 / 6.886 & 0.075 / 0.112 \\
pooled\_heats150 & 1×150 & 2.402 / 6.824 & 0.071 / 0.109 \\
experts\_mean150 & 9×150 & 4.408 / 9.493 & 0.180 / 0.178 \\
experts\_mean17 & 9×17 & 4.690 / 12.305 & 0.120 / 0.118 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


结论支持全局合并训练作为当前默认融合，简单平均单炉融合专家明显较差；等炉与等行权重的差别较小。增加总专家轮数也没有弥补单炉迁移不足。没有依据声称某个按批次分组训练一定更优。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/process_q3_combinations.png}
\par\smallskip
\raggedright\small 图11：95维输入的合并训练与九专家平均。图示轮数明确，非相同计算成本假设。
\end{minipage}
\end{center}


### 5.7 质量屏蔽必须与主口径分开

同一95维特征，分别报告全标签训练/全目标评分、全训练/屏蔽评分、屏蔽训练/全评分、屏蔽训练/屏蔽评分，不能只展示最高分：



\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}lllll@{}}
\toprule\noalign{}
训练标签 & 评分标签 & 评分行数 & 宏RMSE CO₂/CO & 宏R² CO₂/CO \\
\midrule\noalign{}
full & full & 13589 & 2.439 / 6.886 & 0.788 / 0.857 \\
full & quality\_masked & 13446 & 2.157 / 6.091 & 0.821 / 0.888 \\
masked & full & 13589 & 2.295 / 6.899 & 0.807 / 0.857 \\
masked & quality\_masked & 13446 & 1.932 / 5.981 & 0.861 / 0.893 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}

### 5.8 同一接收目标下的预测期比较

H=0/10/20/30/40/60 s统一使用接收时刻v≥60 s的12,389个原始目标，输入取v−H。54/70维在H=0训练组内选择的滤波常数随H冻结，但每个H重拟合映射。累计氧、16维过程、54维光谱、70维融合及训练均值均在相同目标上比较。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
H/s & 累计氧宏RMSE CO₂/CO & 54维光谱 & 70维融合 \\
\midrule\noalign{}
0 & 2.303 / 6.405 & 4.478 / 15.916 & 2.528 / 7.326 \\
10 & 2.475 / 6.780 & 4.490 / 15.698 & 2.660 / 7.521 \\
20 & 2.569 / 7.019 & 4.198 / 15.368 & 2.742 / 7.484 \\
30 & 2.621 / 7.206 & 4.232 / 14.246 & 2.746 / 7.464 \\
40 & 2.664 / 7.377 & 4.068 / 13.564 & 2.741 / 7.470 \\
60 & 2.751 / 7.579 & 4.172 / 13.721 & 2.935 / 7.558 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


不同H误差变化还包含特征记忆、慢趋势和预测目标的作用。即使某个正H较好，也不能把它直接等同气体输运延迟；Q2参数剖面已显示识别不足。H=0全目标表和本节共同目标表的接收区间不同，不能直接横向作微小数值比较。



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_horizons.png}
\par\smallskip
\raggedright\small 图12：相同12,389个接收目标下的H扫描，包含累计氧强基线；各线为等炉平均RMSE。
\end{minipage}
\end{center}


### 5.9 新补标签揭晓前冻结预测的核验

以下三个行等权、全历史训练候选在获得新附件气体真值前已经保存，本轮仅评分、未重训：



\begin{center}
\begin{minipage}{\linewidth}
\centering
\small
{\def\LTcaptype{none} % do not increment counter
\begin{tabular}{@{}llll@{}}
\toprule\noalign{}
既有冻结候选 & 附件1 RMSE CO₂/CO & R² CO₂/CO & 窗口体积相对误差 \\
\midrule\noalign{}
累计氧 & 3.109 / 10.562 & 0.686 / 0.757 & 0.107 / 0.152 \\
93维光谱 & 6.706 / 13.322 & -0.459 / 0.613 & 0.304 / 0.261 \\
95维融合 & 2.834 / 10.174 & 0.739 / 0.774 & 0.021 / 0.132 \\
\bottomrule\noalign{}
\end{tabular}
}
\end{minipage}
\end{center}


原先10个候选的20项气体分数全部保留，不只挑获胜者。融合在该炉CO₂上优于累计氧，纯光谱CO₂的R²为负，窗口积分也明显偏低。此核验比看到标签后重新挑模型更清楚，但仅有一炉，而且此前已接触该炉光谱、供氧及题面少量示例，不能称为十炉都未触碰的最终测试。现在标签已进入开发，后续还需要新独立炉次。

## 六、三问如何衔接，以及可以写到什么程度

第一问提供离线质量审计、波长处理原则及光谱连续表征；它不向在线模型传入双侧平滑后的未来信息。第二问提供供氧动力学约束、接收端积分及“进度比固定时间更稳”的事件规律，但不提供已确定的炉口真实气体标签。第三问使用原始因果前缀，在严格整炉外推中检验光谱、供氧和融合的实际增量。

能够支持的贡献是：保持原始时间/波长含义；保留相干闪烁与封顶质量；供氧导数—积分一致；缺口先删后拟合；十炉全部有真实标签后统一复算；强基线、专家融合、质量情景、预测期和冻结预测均透明比较。不能支持的主张包括：精确恢复自然封顶峰高、唯一识别输运延迟、光谱总体优于氧、融合处处提高准确率、闭合碳氧平衡或完成端点闭环控制。

更高价值的后续数据是更多高流量炉、仪器同步和温压基准、独立输运/示踪参照、谱线校准及新的未开发炉次。有这些证据后，才适合把进度时钟与状态空间估计结合并验证源状态和闭环控制；目前不把未实施卡尔曼融合写成已取得结果。

## 七、复现与结果索引

- 当前原始替换文件已只读保留，逐字段差异见本轮输入审计；其余九炉未改。
- 本轮数值源码在`competition/src/b/full10`，改编来源与精确差分保留；固定种子20261126，计算环境为项目`.venv`。
- 第一问完整修补数组和逐点审计、原遮块/截尾实验已按输入逐值等同性绑定，不伪装成新气体依赖实验。
- 当前十炉连续曲线、各炉留出预测、宏与pooled指标、完整参数和源码/输入输出校验值见`competition/results/b_full10_20261126`及对应运行记录。
- 全部图由MATLAB实际绘制与导出，保留`.m`、MAT/CSV输入和SVG/PNG/PDF/FIG；三维曲面沿用输入未变且已检查的MATLAB导出。

以上是技术分析与可复现计算，不表示正式英文论文、承诺书、披露或平台提交已经完成。旧九标签论文初稿已标记为过时，后续论文需依据本报告更新。

## 方法与数据来源

1. 2026 APMCM Problem B题面、附件1—10及用户提供的补齐附件1。
2. SciPy官方文档：PchipInterpolator、make_smoothing_spline，2026-11-26已核验保存。
3. Huber, P. J. Robust Estimation of a Location Parameter. 1964, 35(1):73–101. DOI:10.1214/aoms/1177703732。
4. Wold, S., Sjöström, M., Eriksson, L. PLS-regression: a basic tool of chemometrics. 2001,58(2):109–130. DOI:10.1016/S0169-7439(01)00155-1。
5. Friedman, J. H. Greedy function approximation: a gradient boosting machine. 2001,29(5):1189–1232. DOI:10.1214/aos/1013203451。
6. scikit-learn官方文档：PLSRegression、HistGradientBoostingRegressor、按组验证与数据泄漏。方法文献的书目信息核对不冒称全部全文审读。

\newpage

## 附录：十炉全部六曲线与真实留出预测

每炉上图是第二问的六类离线连续曲线，下图是该炉完全未参加训练时的第三问接收读数预测。下图采用预先声明的54/70维分组选择方案，较好的93/95维对照完整逐点预测与逐炉分数也随CSV保留，不以删去较差方案制造优势。灰线是原始气体；所有预测均是整炉外层留出结果，不是全数据拟合曲线。



### 炉次6B03205（附件1）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6B03205.png}
\par\smallskip
\raggedright\small 图A1：6B03205六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6B03205.png}
\par\smallskip
\raggedright\small 图A2：6B03205真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6B03206（附件2）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6B03206.png}
\par\smallskip
\raggedright\small 图A3：6B03206六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6B03206.png}
\par\smallskip
\raggedright\small 图A4：6B03206真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6B03270（附件3）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6B03270.png}
\par\smallskip
\raggedright\small 图A5：6B03270六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6B03270.png}
\par\smallskip
\raggedright\small 图A6：6B03270真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6B03271（附件4）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6B03271.png}
\par\smallskip
\raggedright\small 图A7：6B03271六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6B03271.png}
\par\smallskip
\raggedright\small 图A8：6B03271真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6C02057（附件5）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6C02057.png}
\par\smallskip
\raggedright\small 图A9：6C02057六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6C02057.png}
\par\smallskip
\raggedright\small 图A10：6C02057真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6C02058（附件6）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6C02058.png}
\par\smallskip
\raggedright\small 图A11：6C02058六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6C02058.png}
\par\smallskip
\raggedright\small 图A12：6C02058真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6C02059（附件7）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6C02059.png}
\par\smallskip
\raggedright\small 图A13：6C02059六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6C02059.png}
\par\smallskip
\raggedright\small 图A14：6C02059真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6C02060（附件8）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6C02060.png}
\par\smallskip
\raggedright\small 图A15：6C02060六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6C02060.png}
\par\smallskip
\raggedright\small 图A16：6C02060真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6C02107（附件9）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6C02107.png}
\par\smallskip
\raggedright\small 图A17：6C02107六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6C02107.png}
\par\smallskip
\raggedright\small 图A18：6C02107真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}



\newpage



### 炉次6C02108（附件10）



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q2_six_6C02108.png}
\par\smallskip
\raggedright\small 图A19：6C02108六类连续曲线；虚线仅标记单独质量情景。
\end{minipage}
\end{center}



\begin{center}
\begin{minipage}{\linewidth}
\centering
\includegraphics[width=160mm]{C:/Users/DELL/Documents/ChatGPT/2026APMCM/competition/figures/b_full10_20261126/result_q3_oof_6C02108.png}
\par\smallskip
\raggedright\small 图A20：6C02108真实气体与累计氧、54维光谱、70维融合的整炉留出预测。
\end{minipage}
\end{center}
