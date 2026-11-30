"""Generate the current complete-ten-heat answer from saved real outputs."""
from pathlib import Path
import json,re
import numpy as np,pandas as pd
from scipy.optimize import nnls
from refinement_common import ROOT,LOG,load_heats,save,digest

OUT=ROOT/'competition/results/b_full10_20261126';FIG='competition/figures/b_full10_20261126/'
def tab(headers,rows):
 def s(x):return str(x).replace('|','/').replace('\n',' ')
 return '\n'.join(['| '+' | '.join(map(s,headers))+' |','|'+'---|'*len(headers)]+['| '+' | '.join(map(s,row))+' |' for row in rows])
def f(x,n=3):return f'{float(x):.{n}f}'
def image(name,caption):return f'\n![{caption}]({FIG}{name}.png){{width=160mm}}\n\n{caption}\n'
def read(sub):return pd.read_csv(LOG/sub)
def pair(d,col):return f'{float(d.loc[d.gas=="CO2",col].iloc[0]):.3f} / {float(d.loc[d.gas=="CO",col].iloc[0]):.3f}'

def main():
 OUT.mkdir(parents=True,exist_ok=True);parts=[];heats=load_heats();audit=json.loads((LOG/'input_update_audit.json').read_text())
 q1=read('../../paper/first_draft_20261126/figure_inputs/heat_summary.csv') if False else pd.read_csv(ROOT/'competition/paper/first_draft_20261126/figure_inputs/heat_summary.csv')
 gas=read('gas_offline_v1/offline_signals.csv');oxygen=read('oxygen_replay_v1/diagnostics.csv');relations=read('gas_offline_v1/oxygen_relations.csv');onset=read('onset_local_v1/onset_macro.csv');onset=onset[onset.origin_s==10]
 coarse=read('causal_coarse_v1/macro_metrics.csv');fixed=read('featurebank93_v1/macro_metrics.csv');fuse=read('fusion_fixed_v1/macro_metrics.csv')
 horizon_folder='common_horizon_v2';horizon=read(horizon_folder+'/macro_metrics.csv');horizon=horizon[horizon.evaluation=='full']
 events=read('onset_local_v1/onset_events.csv');events=events[events.origin_s==10]
 primary=[('仅累计氧 C',1,coarse[(coarse.study=='main_full_support')&(coarse.family=='HGB')&(coarse.budget=='oxygen')&(coarse.horizon_s==0)&(coarse.evaluation=='full')]),
 ('C + 10 s流量',2,fixed[(fixed.study=='fixed_featurebank93')&(fixed.budget=='process2')&(fixed.evaluation=='full')]),
 ('16维过程历史',16,coarse[(coarse.study=='main_full_support')&(coarse.family=='HGB')&(coarse.budget=='process')&(coarse.horizon_s==0)&(coarse.evaluation=='full')]),
 ('54维光谱',54,coarse[(coarse.study=='main_full_support')&(coarse.family=='HGB')&(coarse.budget=='optical')&(coarse.horizon_s==0)&(coarse.evaluation=='full')]),
 ('93维光谱',93,fixed[(fixed.study=='fixed_featurebank93')&(fixed.budget=='optical93')&(fixed.evaluation=='full')]),
 ('54光谱+16过程',70,coarse[(coarse.study=='main_full_support')&(coarse.family=='HGB')&(coarse.budget=='fusion')&(coarse.horizon_s==0)&(coarse.evaluation=='full')]),
 ('93光谱+2过程',95,fixed[(fixed.study=='fixed_featurebank93')&(fixed.budget=='fusion93_process2')&(fixed.evaluation=='full')]),
 ('93光谱+16过程',109,fixed[(fixed.study=='fixed_featurebank93')&(fixed.budget=='fusion93_process16')&(fixed.evaluation=='full')])]
 assert all(len(d)==2 for _,_,d in primary)
 simple=primary[0][2];opt=primary[4][2];fusion=primary[6][2]
 onset1=onset[onset.threshold_m3_s==1];maep=float(onset1[onset1.model=='progress'].mae_s.iloc[0]);maec=float(onset1[onset1.model=='constant'].mae_s.iloc[0])
 parts.append(rf'''# B题完整数据详细解答：十炉统一重建、时延与跨炉预测

2026年11月26日更新。依据新补齐的附件1，当前十炉均有CO₂、CO标签，共13,589条记录、每条2,047个光谱通道。本报告是三问的技术解答与真实计算结果，不是已排版完成的英文参赛论文。

## 一、先明确这次更新改变了什么

新版附件1仍为6B03205，1,479帧、0—739 s。原序号、时间、波长、全部光谱与累计供氧逐元素一致；只有CO₂、CO补齐。CO₂为0.06—21.74 m³/s，CO为0—59.04 m³/s。题面表1的若干示例行也与新记录吻合。其余九炉沿用原只读附件。

因此，第一问的输入与供氧重建的输入未改变，已有十炉结果在逐值核对后仍适用；所有用到气体的重建、相关、时延拟合和训练验证，均改为十炉重新计算。旧版“附件1没有真值、不能评分”的限制已撤销。原先九炉结论与旧论文草稿保留为历史版本，不作为本报告的十炉结论。

当前最重要的数值结论是：

- 光谱采用保留相干闪烁的局部候选处理及原网格双线性重建；26,933个候选点被修补，约占全部节点的{26933/(13589*2047)*100:.4f}%。这些是规则输出，不是已知真实噪点。
- 固定10 s起点的起始事件预测，在CO₂阈值1 m³/s时，十炉整炉留出MAE为{maep:.3f} s，固定时间基线为{maec:.3f} s。这个量是表观起始等待时间，不是分离出的纯烟道输运时间。
- 十炉H=0、保留全部原始标签的等炉平均RMSE：累计氧基线为{pair(simple,'rmse')} m³/s，93维纯光谱为{pair(opt,'rmse')}，95维融合为{pair(fusion,'rmse')}，配对顺序均为CO₂/CO。融合不能据此宣称总体优于累计氧。
- 补标前冻结的附件1预测现在可以独立核对：这项核对不重新训练，也不与后续十炉开发评分混合。

## 二、题目目标、符号与数据口径

第一问输出十个连续光谱曲面；第二问输出每炉六类连续函数$q,C,g_2,g_1,G_2,G_1$，四项供氧关系和不同流量下的等效时延；第三问输出仅依赖当前及过去输入的烟气软测量/预测、十炉整炉留出检验和跨炉融合比较。

记$t_i=0.5(i-1)$ s，$I_h(t_i,\lambda_l)$为第$h$炉原光谱。$C$是原累计氧，$\widehat C$是离线积分拟合累计量，$C^a$是在线实际可用的非减计数时钟，三者不得混用。$g_2,g_1$分别为CO₂与CO的接收端流量；$G_j(t)=\int_0^t g_j(s)\,ds$为观测窗口累计体积。

气体列名虽写“浓度”，题面明确其数值含义是m³/s；积分按m³处理，不改释为百分比。温压基准、仪表校准、漏风、后燃烧及物料库存不全，不能据现有数据验证全转炉碳氧物料衡算。积分只覆盖文件接收窗口，不自动等于全吹炼周期排放。

两套实际波长坐标分别为340.535—1027.963 nm与339.390—1023.303 nm，均不是严格等距。第一问保留各炉原轴；第三问依据真实波长分箱或积分，不能直接按相同列号拼接。按共同波长区间处理也不等于已经完成谱线物理校准。

主分析保留全部13,589行。附件5从376.0 s、附件7从717.5 s起的两段同步塌陷，原因仍未知；仅作独立质量情景排除23+120=143行，得到13,446行。重复保持值保留时间权重，不能仅凭相同就断言没有新测量，也不能将相邻帧视为独立炉次。
''')
 parts.append(image('flow_overall_model','图1：十炉完整数据的三问结构。离线重建与在线原始前缀特征分开，验证按整炉分组。'))
 parts.append(tab(['附件/炉号','帧数','终点/s','修补候选点','65535记录数'],[[f'{int(r.attachment)}/{r.heat}',int(r.rows),f(r.end_s,1),int(r.flagged),int(r.capped)] for _,r in q1.iterrows()]))
 parts.append(r'''
## 三、第一问：异常候选与十炉连续光谱

### 3.1 异常定义必须保留真实相干变化

对每一通道取中心9帧时间窗口；边界用最近帧延拓。设局部中位数为$m_{il}$、MAD为$d_{il}$，定义

$$z_{il}=\frac{I_{il}-m_{il}}{\max(1.4826d_{il},1)}.$$

先取$|z_{il}|>6$作为候选，再执行三个保留条件：节点为65535；同帧至少25%的通道同时变化；或左右各两通道中至少两点同号且$|z|\ge3$。只有不满足这些相干支持条件的孤立候选，才用局部时间中位数替换。处理位置、原值、替换值、时间、波长、z和邻域支持均保留。

这一规则实际修补26,933点，各炉比例0.0794%—0.1272%；所有未修补点与65535节点保持原值。没有干净光谱真值，所以不能把标记比例或实现一致性写成“去噪准确率”。Q1的中心窗口仅用于离线分析，不进入Q3在线输入。

整帧抬高不自动删除，但也不能仅凭跨波长相干就证明全部为真实火焰；火焰变化和仪器增益仍可能混合。65535作为疑似截尾处理，在截尾假设下只给潜在强度的下界。附件5/6/9/10的宽带高占比截尾帧分别贡献其90.4%/88.3%/84.4%/92.0%的封顶节点，因此不能把所有封顶都解释成钾双线窄峰。
''')
 parts.append(image('raw_q1_native','图2：原始波长轴上的中位光谱及附件6逐波长封顶比例。封顶位置不仅是单一窄线带。'))
 parts.append(image('process_q1_repair','图3：一个规则标记点的原始/处理后局部时间曲线，以及各炉修补比例。图中修补仅表示规则执行。'))
 parts.append(r'''
### 3.2 连续曲面的具体表达

在原时间—波长矩形网格的一个单元内，令$\alpha=(t-t_i)/(t_{i+1}-t_i)$、$\beta=(\lambda-\lambda_l)/(\lambda_{l+1}-\lambda_l)$。对四个处理后角点取

$$S_h(t,\lambda)=\sum_{a=0}^1\sum_{b=0}^1w_a(\alpha)w_b(\beta)\widetilde I_{h,i+a,l+b},\qquad w_0(s)=1-s,\quad w_1(s)=s.$$

权重非负且和为1，因此曲面连续、保留处理节点、不产生四角范围外的插值过冲。它是分片连续重建，并非宣称处处可导或恢复真实高频过程；观测域以外不外推。完整原网格数组保留，三维图仅为可读性降采样显示，纵轴和颜色为$\log_{10}(1+I/I_{ref})$，$I_{ref}$为一个记录强度单位。
''')
 parts.append(image('result_q1_surfaces_1','图4：附件1—5连续光谱，紫点标记采样展示的65535节点；不绘制不稳定的超量程峰高。'))
 parts.append(image('result_q1_surfaces_2','图5：附件6—10连续光谱。各图保留本炉真实波长轴，显示网格每5帧、8通道取一点并保留端点，完整数组未降采样。'))
 blocks=pd.read_csv(ROOT/'competition/logs/repro/b_refinement_20261126_1011/spectral_blocks_v2/macro_metrics.csv');blocks=blocks[(blocks.protocol=='original_protocol')&(blocks.scored=='all_observed')]
 parts.append('### 3.3 为什么以线性重建为默认\n\n检验先删除整块，再对保留观测拟合：时间方向删除2/4/10帧，位置为20%/50%/80%；波长方向在403/600/800 nm附近删除连续10通道。隐藏值及其质量标记不参与拟合。三种方法的比较对象、坐标和缺口相同，先炉内平均、再等炉平均。\n\n'+tab(['缺口方向','方法','相对L2','绝对RMSE'],[[r.axis,r.method,f(r.relative_l2,5),f(r.rmse,2)] for _,r in blocks.iterrows()]))
 parts.append(r'''

低秩候选在对数域估计逐帧中心及波长中心，采用秩8分解，封顶位置迭代投影到下界，再对低维因子作线性插值。它的相对L2略低，但绝对RMSE在两轴都高于线性；原始与另一套遮块协议的150次拟合有91次达到20次预算仍未满足容差。因此不能只挑相对指标宣布低秩优越。

时间缺帧误差远高于缺波段误差，反映未观测闪烁难以由邻帧确定。这里评价的是被遮盖的原始记录，不是已知干净信号，也不是先用全数据清洗再遮盖的乐观分数。

进一步在六个固定人工/自然截尾案例中检查20/100/300次迭代，全部在300次仍未收敛；附件6一例估计最大值从约$1.48\times10^5$漂移至$2.58\times10^6$，尽管下界约束始终满足。故本题采用“封顶保留+质量标记”，不把该原型的外推峰高作为精确物理结果。这不否定所有加入额外正则或仪器信息的低秩方法。
''')
 parts.append(image('result_q1_blocks','图6：相同遮块下的逐炉相对L2比较。炉次是类别，点之间不连线；绝对RMSE见上表。'))
 parts.append(r'''
## 四、第二问：供氧、烟气、累计体积与时延

### 4.1 供氧用“非负流率+积分”建模

不直接对阶梯计数差分解释瞬时真流量。取非负三次B样条基$B_r$：

$$q(t)=\sum_{r=1}^R a_rB_r(t),\quad a_r\ge0,\qquad\widehat C(t)=C(0)+\int_0^tq(s)\,ds.$$

先仅由保留观测线性补足原网格，得到不含隐藏真值的安全计数。令$s_C$为该安全计数相邻正增量的中位数与0.01 m³的较大者，$s_q=s_C/(0.5s)$，$\xi=a/s_q$。记$n=|\mathcal O|$，$m_D$为$D_2$的行数（分母至少取1）。实际目标为

$$\min_{\xi\ge0}\frac1n\sum_{i\in\mathcal O}\rho_{1.345}\!\left(\frac{\widehat C(t_i)-C_i}{s_C}\right)+\frac{\eta}{2m_D}\Vert D_2\xi\Vert_2^2.$$

Huber损失在$|e|\le\delta$时为$e^2/2$，否则为$\delta(|e|-\delta/2)$；尺度用于数值归一化，不冒称测量噪声标准差。迭代重加权与有界最小二乘求解，最终权重为$\min(1,1.345/|e|)$，异常残差被降权而非凭曲线外观删除。

节点间距5/10/20 s、惩罚$10^{-5}/10^{-3}/10^{-1}$按缺口验证选择；在最小误差2%范围内选较粗节点和较强惩罚，2%是预先声明的简约规则。独立嵌套评价每炉四个20点外缺口，内层另设32%/68%缺口；先移除隐藏值再定尺度和参数。

累计量缺口RMSE：非负积分3.5454 m³、线性3.6181、GCV3.8348。此实验本来覆盖全部十炉，其输入未变，故核对后继承。新轮又对十炉选定模型重新拟合，保存完整目标轨迹、状态和系数，结果与原曲线在数值容差内一致。它验证累计量重建和导数—积分一致性，不能当成瞬时流量真值误差。
''')
 parts.append(tab(['炉号','平均q/(m³/s)','累计量拟合RMSE/m³','IRLS次数','稠密网格最小q'],[[r.heat,f(r.q_mean_m3_s),f(r.cumulative_fit_rmse_m3),int(r.irls_iterations),f(r.min_dense_flow,4)] for _,r in oxygen.iterrows()]))
 parts.append(r'''

### 4.2 烟气先审计孤立脉冲，再连续重建

采用保留持久阶跃的规则：中心21点中位数/MAD，以$\max(1.4826MAD,0.05)$ m³/s为尺度，$|z|>6$为候选。只修补1—5点、两端相距不超过3 s的返回型孤立脉冲；两端差不超过脉冲幅度的一半，且块内每一点均须在同一方向超过两端至少3个局部尺度。满足者用两端线性插值，长尾变化与不支持的候选保留。

主规则在十炉两气体中得到两个候选块、共4点，均不满足修补条件，所以实际修补数为0。阈值4/6/8与尺度下限0.02/0.05/0.1均保存敏感性结果。这说明当前规则没有充分依据删除这些点，不等于证明数据无异常。合成阶跃与正负短脉冲仅检验程序，不是真实检出率证据。

每个气体缺口检验必须先删除隐藏点，再仅对保留观测作上述审计。线性、PCHIP和GCV均使用同一处理后的保留输入，评分对照未改动的隐藏原值。禁止先全数据去异常、再遮块造成信息泄漏。Q3标签始终使用原始记录。

连续气体主曲线采用GCV平滑三次样条$s_j(t)$并截为非负：

$$g_j(t)=\max\{0,s_j(t)\},\qquad G_j(t)=\int_0^t g_j(v)\,dv.$$

在样条结点和实根处分段，利用多项式原函数只累计正值段。这样非负流量与非减累计量一致，不把有负值的原样条直接积分。它是在明确异常审计之后的数值样条，不被改称为已完成全面稳健仪表标定。
''')
 gm=read('gas_offline_v1/macro_metrics.csv');parts.append(tab(['气体','方法','十炉平均RMSE/(m³/s)','MAE/(m³/s)'],[[r.gas,r.model,f(r.rmse,5),f(r.mae,5)] for _,r in gm.iterrows()]))
 integration=read('gas_offline_v1/integration_checks.csv');parts.append(f'\nCO的线性误差略低、CO₂的非负GCV略低，没有一种方法对两种气体同时占优。精确正值积分与0.05 s梯形复算的最大差为{integration.integration_discrepancy_m3.max():.3g} m³；这是拟合函数的积分一致性，不是排放真值误差。\n')
 parts.append(image('raw_q2_signals','图7：附件5末段氧计数跳增与烟气同步下跌。主分析保留原记录，另设质量情景。'))
 volume_rows=[]
 for h,d in gas.groupby('heat',sort=True):
  d=d.sort_values('time_s');last=d.iloc[-1];o=next(x for x in heats if x['heat']==h);ratio=last.G_co_m3/(last.G_co_m3+last.G_co2_m3)
  volume_rows.append([h,f(d.time_s.max(),1),f(o['oxygen_m3'][-1]-o['oxygen_m3'][0],2),f(last.G_co2_m3,2),f(last.G_co_m3,2),f(100*ratio,2)])
 parts.append('### 4.3 每炉六类曲线与窗口体积\n\n'+r'十炉全部$q,\widehat C,g_2,g_1,G_2,G_1$曲线见附录。下表累计氧给原始窗口增量，气体给非负曲线精确积分；二者不是已闭合的物料衡算。表内CO占比定义为$G_1/(G_1+G_2)$，分母仅含测到的CO与CO₂，不是含N₂等组分的全烟气体积分数。'+'\n\n'+tab(['炉号','终点/s','氧增量/m³','CO₂积分/m³','CO积分/m³','CO两气体占比/%'],volume_rows))
 parts.append('\n第十炉补入后，CO体积占比范围应重新由本表读取，不能沿用旧九炉的64%—71%范围。附件1原始梯形积分为CO₂ 9350.400、CO 24869.075 m³；它与本表拟合后积分有定义差异，不能混作同一数值。\n')
 parts.append('### 4.4 与累计供氧的四项关系\n\n'+r'保留参数曲线$(\widehat C(t),g_j(t))$、$(\widehat C(t),G_j(t))$；累计氧有平台时不强制把气体写成单值$g(C)$。完整数据逐炉Pearson相关为：'+'\n\n')
 rel=relations[relations.evaluation=='full'].pivot(index='heat',columns='variable',values='pearson')
 parts.append(tab(['炉号','C—CO₂','C—CO','C—累计CO₂','C—累计CO'],[[h]+[f(r[k]) for k in ['CO2','CO','G_CO2','G_CO']] for h,r in rel.iterrows()]))
 parts.append(r'''

累计量共同随时间上升，会产生很高相关；这不独立证明线性因果机制。仅在$q>0$且曲线可微的区间，有

$$\frac{dG_j}{d\widehat C}=\frac{g_j}{q}.$$

它解释气体体积相对供氧进度的局部斜率，而不是氧利用率。主阶段回归同时保存600—2800、800—2400、1000—2200 m³三种窗口，避免只挑最有利区间。高流量炉较小的累计比值与分母q较大一致，但不能据此宣布跨炉严格反比。
''')
 parts.append(image('result_q2_relations','图8：十炉四项供氧关系。新补标炉为蓝色，高流量炉为橙色，其余八炉为灰色；全部保留原观察尾段。'))
 parts.append(r'''
### 4.5 时延一：可验证的固定起点事件预测

阈值事件$t_{on}$取原CO₂第一次达到阈值的采样时刻。固定在10 s作预测，只以0—10 s原累计氧的带截距OLS斜率估$q_{early}$。比较训练炉起始时间均值、$k_{on}/q_{early}$、以及非负$\tau_{on}+k_{on}/q_{early}$；每次留出整炉，用其余九炉估参数。

禁止先用$C(t_{on})/t_{on}$反算流量，再把起始时间对其倒数回归；那会在预测量中使用待解释的起始时刻。当前事件法没有这种恒等式泄漏。
''')
 rows=[]
 for th in [.5,1,2,3,5]:
  a=onset[onset.threshold_m3_s==th];rows.append([f'{th:g}']+[f(a[a.model==k].mae_s.iloc[0]) for k in ['constant','progress','offset_progress']])
 parts.append(tab(['CO₂阈值/(m³/s)','固定时间MAE/s','进度/早期流量MAE/s','常数+进度MAE/s'],rows))
 ev=events[events.threshold_m3_s==1].copy();pred=read('onset_local_v1/onset_predictions.csv');pred=pred[(pred.origin_s==10)&(pred.threshold_m3_s==1)&(pred.model=='progress')]
 ev=ev.merge(pred[['heat','prediction_s','error_s']],on='heat',validate='one_to_one')
 parts.append('\n阈值1下逐炉检验：\n\n'+tab(['炉号','早期q/(m³/s)','实测起始/s','预测/s','有符号误差/s'],[[r.heat,f(r.early_q_m3_s),f(r.onset_s,1),f(r.prediction_s),f(r.error_s)] for _,r in ev.iterrows()]))
 ks=[]
 for th,a in events.groupby('threshold_m3_s'):
  x=1/a.early_q_m3_s.to_numpy();y=a.onset_s.to_numpy();ks.append(dict(threshold=float(th),k=float(x@y/(x@x))))
 k1=next(x['k'] for x in ks if x['threshold']==1);kr=[x['k'] for x in ks if x['threshold'] in [.5,1,2,3]]
 coef=nnls(np.column_stack([np.ones(len(ev)),1/ev.early_q_m3_s]),ev.onset_s)[0]
 parts.append(rf'''
在十炉上作描述性全样本拟合，阈值1的$k_{{on}}={k1:.3f}$ m³；阈值0.5—3给{k_min(kr):.3f}—{max(kr):.3f} m³。全样本常数+反比拟合为$\tau_{{on}}={coef[0]:.3f}$ s、$k_{{on}}={coef[1]:.3f}$ m³；它不能替代上表样本外误差，增加常数项并未改善留出MAE。

如果将起始等待时间作为工程等效滞后，并采用近似恒定供氧，得到$\tau_{{app}}(q)\approx{k1:.3f}/q$。下表范围仅来自阈值0.5—3的敏感性，不是置信区间，也不是纯输运测量。校准用的是早期$q$（范围{ev.early_q_m3_s.min():.3f}—{ev.early_q_m3_s.max():.3f} m³/s），高于此范围的流量只是外推情景。
''')
 parts.append(tab(['恒定流量情景/(m³/s)','阈值1表观时间/s','阈值0.5—3范围/s'],[[q,f(k1/q,1),f(min(kr)/q,1)+'—'+f(max(kr)/q,1)] for q in [2.4,4,5,6.5,9,12]]))
 parts.append(r'''

反应达到可检阈值的等待与气体输运都可能随1/q缩放；只有一个高流量炉，不能据反比规律把两者分离。因此这张表可以回答明确假设下的等效时间尺度，不能当作已标定的烟道时延表。

### 4.6 时延二：变流量进度时钟及其识别边界

令$C^a$为决策时已经可用的原始非减计数的分段线性函数。对$k>0$定义

$$u(v)=\left(C^a\right)^{-1}_{first}\!\left(C^a(v-\tau_0)-k\right),\qquad\tau_{eff}(v)=v-u(v).$$

精确平台值取首次达到时刻，平台之后的插值使用上升前的最后平台点；没有足够历史则标记不可用，不夹到首帧。当$k=0$时单独约定$u(v)=v-\tau_0$，避免平台上的首次达到逆误使零进度基线产生额外等待。

恒定正流量下退化为$\tau_0+k/q$；一般变流量下，$k>0$时有$\tau_{eff}=\tau_0+k/\bar q^a$，其中$\bar q^a$为对应计数区间平均率，不是无条件用当前瞬时q替代。这是有效供氧进度，不把k当烟道容积。
''')
 choices=json.loads((LOG/'clock_expanded_v2/choices.json').read_text());clockrun=json.loads((LOG/'clock_expanded_v2/run.json').read_text());support=json.loads((LOG/'clock_expanded_v2/common_support.json').read_text());ns=sum(x['n_receipts'] for x in support)
 parts.append('\n'+rf'扩展网格$\tau_0\in\{{0,10,20,30\}}$ s，$k\in\{{0,50,100,150,250,400\}}$ m³，在所有候选均有历史的相同{ns:,}个接收目标上做训练组内选择。十折选择如下；5%近优集合是描述性阈值，不是置信区域。'+'\n\n'+tab(['留出炉','τ₀/s','k/m³','近优候选数'],[[d['heat'],d['selected']['tau0_s'],d['selected']['k_m3'],len(d['near_optimal'])] for d in choices]))
 parts.append(f'\nk=400上界出现{sum(x["selected"]["k_m3"]==400 for x in choices)}/10折，τ₀=30上界出现{sum(x["selected"]["tau0_s"]==30 for x in choices)}/10折，近优集合为{min(len(x["near_optimal"]) for x in choices)}—{max(len(x["near_optimal"]) for x in choices)}个候选。{clockrun["PLS_fit_diagnostics"]["fits"]}次PLS数值拟合均完成，最大迭代{clockrun["PLS_fit_diagnostics"]["maximum_iterations_observed"]}/2000；因此不能把不唯一仅解释成求解器没有收敛。\n')
 parts.append(r'''
局部纯延迟+一阶惯性诊断另固定接收窗100—220 s，比较线性与二次背景趋势，延迟0—80 s、惯性常数0/2/5/10/20/40/60 s。改变趋势形式后延迟估计明显变化。当前数据与这些模型没有唯一确定纯输运时间；该负面结果必须保留。
''')
 parts.append(image('process_q2_delay','图9：固定10 s起点的十炉起始预测，以及背景趋势改变时的局部时延敏感性。'))
 parts.append(r'''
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
''')
 parts.append(image('raw_q3_domains','图10：十炉的平均供氧与光学输入域差异；高流量仅一个炉次，原始域覆盖不均匀。'))
 parts.append(r'''
### 5.3 模型、划分和指标

模型族为PLS和浅层HGB。PLS缩放与成分数4/8/12在训练炉内选择；HGB每种气体分别训练，150轮、学习率0.05、至多7叶、叶最少50点、L2=1、不启用自动早停、固定种子20261126。固定93维对照不按外层成绩重挑时间常数。

十次整炉留出，每次只用其余九炉训练，内层为三折按炉分组；不随机拆相邻帧。主口径全部原始标签，质量屏蔽另算。每炉计算RMSE、MAE、$R^2$与接收窗口体积误差：

$$RMSE_h=\sqrt{\frac1{n_h}\sum_i(\widehat g_{hi}-g_{hi})^2},\quad R_h^2=1-\frac{\sum_i(\widehat g_{hi}-g_{hi})^2}{\sum_i(g_{hi}-\bar g_h)^2},\quad E_{G,h}=\frac{|\widehat G_h-G_h|}{G_h}.$$

宏平均为十炉指标的算术平均；真正pooled RMSE是在全部留出点上先汇总平方误差再开方，两者单列。积分按各炉连续接收段分别计算再汇总，不跨时间重置或屏蔽缺口积分。训练行等权与训练炉等权也明确区分。

### 5.4 H=0完整数据结果

下表全部为十炉、13,589个留出目标，单元格配对顺序CO₂/CO。所有HGB参数相同，差别是输入与预先声明的滤波策略。
''')
 parts.append(tab(['HGB输入','维数','宏RMSE/(m³/s)','宏R²','平均窗口体积相对误差'],[[name,dim,pair(d,'rmse'),pair(d,'r2'),pair(d,'absolute_relative_volume_error')] for name,dim,d in primary]))
 pls=coarse[(coarse.study=='main_full_support')&(coarse.family=='PLS')&(coarse.horizon_s==0)&(coarse.evaluation=='full')]
 parts.append('\nPLS对照：\n\n'+tab(['输入','宏RMSE CO₂/CO','宏R² CO₂/CO'],[[b,pair(pls[pls.budget==b],'rmse'),pair(pls[pls.budget==b],'r2')] for b in ['optical','fusion']]))
 parts.append('''\n在当前特征与预算下，累计氧仍是较强的总体预测量。93维纯光谱优于本轮54维纯光谱，但都没有总体超过累计氧；95/70/109维融合也没有稳定超越它。PLS在一些CO₂折上的迁移很差，不能把其数值完成等同于预测有效。

因此建议保留两类可使用输出：仅光谱输入时的HGB软测量模型；过程计数可用时的累计氧基线与融合对照。若选择93维作为光谱实现，它是基于当前开发比较的建议，不是未经触碰测试后的优胜证明。不能由此泛化成“光谱无用”，也不能为了题面融合叙事强称已获得总体增益。
''')
 pooled_c=read('fusion_fixed_v1/pooled_point_metrics.csv');pooled_f=read('featurebank93_v1/pooled_point_metrics.csv');pr=[]
 for name,d in [('C-only',pooled_c[(pooled_c.budget=='oxygen')&(pooled_c.strategy=='pooled_rows150')&(pooled_c.evaluation=='full')]),('optical93',pooled_f[(pooled_f.study=='fixed_featurebank93')&(pooled_f.budget=='optical93')&(pooled_f.evaluation=='full')]),('fusion95',pooled_f[(pooled_f.study=='fixed_featurebank93')&(pooled_f.budget=='fusion93_process2')&(pooled_f.evaluation=='full')])]:pr.append([name,pair(d,'rmse'),pair(d,'r2')])
 parts.append('\n真正按全部留出点计算的pooled结果如下，不与上表宏平均混写：\n\n'+tab(['输入','pooled RMSE CO₂/CO','pooled R² CO₂/CO'],pr))
 per_fixed=read('featurebank93_v1/per_heat_metrics.csv');per_c=read('fusion_fixed_v1/per_heat_metrics.csv');per_fixed=per_fixed[(per_fixed.study=='fixed_featurebank93')&(per_fixed.evaluation=='full')];per_c=per_c[(per_c.budget=='oxygen')&(per_c.strategy=='pooled_rows150')&(per_c.evaluation=='full')]
 parts.append('\n### 5.5 每炉都要检验，不能只给平均数\n')
 for gasname in ['CO2','CO']:
  rows=[]
  for h in sorted(per_c.heat.unique()):
   choices=[per_c[(per_c.heat==h)&(per_c.gas==gasname)]]+[per_fixed[(per_fixed.heat==h)&(per_fixed.gas==gasname)&(per_fixed.budget==b)] for b in ['optical93','fusion93_process2']]
   rows.append([h]+[f(d.rmse.iloc[0])+' / '+f(d.r2.iloc[0]) for d in choices])
  parts.append('\n'+gasname+'逐炉RMSE/R²：\n\n'+tab(['留出炉','累计氧','93维光谱','95维融合'],rows))
 parts.append('\n各炉完整观测/留出预测曲线见附录，并保留负R²、不利炉次和完整尾段。第一炉的95维冻结预测较累计氧好，不意味着全部十炉均得到同样增益；测试高流量炉时，训练里没有同级高流量样本，必须作为域外迁移风险解释。\n')
 parts.append('### 5.6 模型怎样跨炉融合\n\n每个外层留出折比较：九炉合并训练（行等权）、合并但每炉总权重相等、九个单炉模型预测平均。专家方案分别用每专家150轮与17轮，预算为9×150和9×17，而合并为1×150；这些不是相同墙钟开销。下表固定95维输入，完整数据评分：\n\n')
 d=fuse[(fuse.budget=='fusion93_process2')&(fuse.evaluation=='full')]
 parts.append(tab(['策略','总轮数/每气体','宏RMSE CO₂/CO','平均体积误差CO₂/CO'],[[s,b,pair(d[d.strategy==s],'rmse'),pair(d[d.strategy==s],'absolute_relative_volume_error')] for s,b in [('pooled_rows150','1×150'),('pooled_heats150','1×150'),('experts_mean150','9×150'),('experts_mean17','9×17')]]))
 parts.append('\n结论支持全局合并训练作为当前默认融合，简单平均单炉融合专家明显较差；等炉与等行权重的差别较小。增加总专家轮数也没有弥补单炉迁移不足。没有依据声称某个按批次分组训练一定更优。\n')
 parts.append(image('process_q3_combinations','图11：95维输入的合并训练与九专家平均。图示轮数明确，非相同计算成本假设。'))
 parts.append('### 5.7 质量屏蔽必须与主口径分开\n\n同一95维特征，分别报告全标签训练/全目标评分、全训练/屏蔽评分、屏蔽训练/全评分、屏蔽训练/屏蔽评分，不能只展示最高分：\n\n')
 sr=[]
 for study,train in [('fixed_featurebank93','full'),('fixed_featurebank93_masked_training','masked')]:
  for evaluation in ['full','quality_masked']:
   d=fixed[(fixed.study==study)&(fixed.budget=='fusion93_process2')&(fixed.evaluation==evaluation)];sr.append([train,evaluation,int(d.n.iloc[0]),pair(d,'rmse'),pair(d,'r2')])
 parts.append(tab(['训练标签','评分标签','评分行数','宏RMSE CO₂/CO','宏R² CO₂/CO'],sr))
 parts.append('### 5.8 同一接收目标下的预测期比较\n\nH=0/10/20/30/40/60 s统一使用接收时刻v≥60 s的12,389个原始目标，输入取v−H。54/70维在H=0训练组内选择的滤波常数随H冻结，但每个H重拟合映射。累计氧、16维过程、54维光谱、70维融合及训练均值均在相同目标上比较。\n\n')
 hr=[]
 for H in [0,10,20,30,40,60]:
  a=horizon[horizon.horizon_s==H];hr.append([H]+[pair(a[a.budget==b],'rmse') for b in ['oxygen','optical','fusion']])
 parts.append(tab(['H/s','累计氧宏RMSE CO₂/CO','54维光谱','70维融合'],hr))
 parts.append('\n不同H误差变化还包含特征记忆、慢趋势和预测目标的作用。即使某个正H较好，也不能把它直接等同气体输运延迟；Q2参数剖面已显示识别不足。H=0全目标表和本节共同目标表的接收区间不同，不能直接横向作微小数值比较。\n')
 parts.append(image('result_q3_horizons','图12：相同12,389个接收目标下的H扫描，包含累计氧强基线；各线为等炉平均RMSE。'))
 parts.append('### 5.9 新补标签揭晓前冻结预测的核验\n\n以下三个行等权、全历史训练候选在获得新附件气体真值前已经保存，本轮仅评分、未重训：\n\n')
 frozen=read('frozen_prelabel_scores.csv');rows=[]
 for candidate,name in [('oxygen__full__rows','累计氧'),('optical93__full__rows','93维光谱'),('fusion93_process2__full__rows','95维融合')]:
  a=frozen[frozen.candidate_id==candidate];rows.append([name,pair(a,'rmse'),pair(a,'r2'),pair(a,'absolute_relative_volume_error')])
 parts.append(tab(['既有冻结候选','附件1 RMSE CO₂/CO','R² CO₂/CO','窗口体积相对误差'],rows))
 parts.append(r'''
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
''')
 for i,h in enumerate(heats):
  if i:parts.append('\n\\newpage\n')
  parts.append(f'\n### 炉次{h["heat"]}（附件{h["attachment"]}）\n')
  parts.append(image('result_q2_six_'+h['heat'],f'图A{2*i+1}：{h["heat"]}六类连续曲线；虚线仅标记单独质量情景。'))
  parts.append(image('result_q3_oof_'+h['heat'],f'图A{2*i+2}：{h["heat"]}真实气体与累计氧、54维光谱、70维融合的整炉留出预测。'))
 text='\n\n'.join(parts).replace('\\\\','\\')
 # String literals above use raw Markdown math; normalize doubled backslashes only.
 (ROOT/'题目分析报告.md').write_text(text,encoding='utf8')
 old=(LOG/'snapshots/术语表格_9炉标签历史.md').read_text(encoding='utf8')
 old=old.replace('2026-11-26。与《题目分析报告》本轮整合版配套。','2026-11-26。与补齐气体后的十炉《题目分析报告》配套。')
 old=old.replace('不混称实测或盲炉占位零','不把预测输出混称为实测')
 old=old.replace('| 待预测炉 / blind prediction heat | — | 用户确认的附件1、6B03205 | 无真值不能报真实准确率 |','| 新补标炉 / newly labeled heat | — | 附件1、6B03205，本轮两气体已补齐 | 当前可评分；旧冻结预测与十炉开发评估分开 |')
 old=old.replace('九炉每次整炉留一，其他八炉训练','十炉每次整炉留一，其他九炉训练').replace('盲炉真实验证','补标前冻结预测核验')
 old=old.replace('八个训练炉','九个训练炉').replace('n/(8n_h)','n/(9n_h)').replace('八个单炉模型','九个单炉模型').replace('8×150轮不同于合并150轮总预算','9×150或9×17轮，均与合并150轮明确区分').replace('双方向邻域规则标出的局部点','时间MAD与波长相干支持规则标出的局部点')
 old=old.replace('$F_h(', '$S_h(').replace('$1-\\exp(-0.5/T_f)$，无量纲','$T_f>0$时$1-\\exp(-0.5/T_f)$；$T_f=0$时取1，无量纲')
 old=old.replace('| 二阶差分及惩罚 / second difference and penalty |','| 惩罚行数 / penalty row count | $m_D$ | $D_2$的行数，分母至少取1 | 不等于观测条数 |\n| 二阶差分及惩罚 / second difference and penalty |')
 (ROOT/'术语表格.md').write_text(old,encoding='utf8')
 save(LOG/'report_numbers.json',dict(onset_mae_progress=maep,onset_mae_constant=maec,all10_onset_k_fits=ks,clock_common_targets=ns,labels=13589,masked_labels=13446,horizon_common_targets=12389,script_sha256=digest(__file__)))
 save(LOG/'report_build.json',dict(status='PASS',analysis_sha256=digest(ROOT/'题目分析报告.md'),notation_sha256=digest(ROOT/'术语表格.md'),script_sha256=digest(__file__)))
 print(dict(status='PASS',analysis_characters=len(text),heats=10,all_curves=20),flush=True)

def k_min(x):return min(x)
if __name__=='__main__':main()
