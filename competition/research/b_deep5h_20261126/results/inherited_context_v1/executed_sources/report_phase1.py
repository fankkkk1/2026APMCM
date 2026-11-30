"""Build a research checkpoint from saved numeric outputs, without fitting."""
from pathlib import Path
import json
import pandas as pd
from common import ROOT,STAGE,save,digest


def fmt(x,n=3):return f"{float(x):.{n}f}"


def tab(headers,rows):
    def s(x):return str(x).replace("|","/").replace("\n"," ")
    return "\n".join(["| "+" | ".join(map(s,headers))+" |","|"+"---|"*len(headers)]+["| "+" | ".join(map(s,row))+" |" for row in rows])


def picture(name,caption):
    return f"\n![{caption}](figures/{name}.png){{width=160mm}}\n\n{caption}\n"


def pair(d,col):
    return " / ".join(fmt(d.loc[d.gas==g,col].iloc[0]) for g in ["CO2","CO"])


def phase1_text():
    result=STAGE/"results";parts=[]
    inj=pd.read_csv(result/"phase1_summary_v1/injection_macro.csv")
    gaps=pd.read_csv(result/"phase1_summary_v1/block_macro.csv")
    oxy=pd.read_csv(result/"phase1_summary_v1/oxygen_parameter_envelope.csv")
    events=pd.read_csv(result/"events_v1/tail_events.csv")
    ablation=pd.read_csv(result/"ablation_v1/macro_metrics.csv")
    residual=pd.read_csv(result/"residual_v1/macro_metrics.csv")
    gating=pd.read_csv(result/"gating_v1/macro_metrics.csv")
    domains=pd.read_csv(result/"domains_v1/macro_metrics.csv")
    parts.append(r'''# B题深化研究：第一批研究检查点

2026年11月26日。本检查点记录已经运行、可追溯的第一批研究；第二批受控实验仍在进行，本文不声称五小时研究已经结束。旧版完整数据解答及其输入、图件、模型和验收清单保持冻结。

## 1. 这批研究改变了哪些判断

第一问需要缩小“去异常”的表述：当前规则只对一部分孤立偏离有效，连续异常可以漏检；不同缺口尺度也没有统一最优的插值器。第二问的累计曲线贴合不能证明瞬时供氧流率准确，进度时移在自由响应函数模型中存在严格等价。第三问的主要问题不是树模型还不够复杂，而是有效光谱信息较少、输入块之间作用不同，以及少量炉次和网格定义域之间的迁移不稳定。

这些结论不依赖删除不利样本。十炉共13589帧，气体主目标为原始接收端CO₂/CO流量，单位m³/s。尾段屏蔽仅为原先声明的143行情景。零气体值不是缺失编码。所有跨炉成绩按整炉留出获得；当前数据已被用于开发，不能当成未触碰的最终测试。

## 2. 比较口径先于模型结论

本文区分两个目标集：full H=0保留13589帧；common预测期实验对H=0/20/60 s均取同一批接收目标v≥60 s，共12389帧。训练对中的输入时刻是v−H。两个目标集的目标方差和早期数据不同，因此R²和RMSE不能跨表直接比较。

macro指标先逐炉计算，再对十炉等权平均；pooled平方误差则按所有留出点汇总。两种口径回答的问题不同。尾段SSE占比在本文明确使用pooled平方误差分解。逐炉、窗口累计体积误差和完整预测都随CSV保留；相邻行及不同折不视为独立炉次，不用折间SD除以根号10制作置信区间。

在线特征只来自原始当前及过去光谱、累计氧及其尾随差分；Q1的中心窗口重构不进入Q3。固定93维库由82个分箱谱形、6个谱带对比、4个亮度/回落和1个封顶历史特征构成。所有模型预算沿用浅层HGB，避免把容量变化混成信息增量。

## 3. 第一问：局部稳健规则的适用范围

### 3.1 相干变化应保留，但来源不能仅凭相干确定

原规则用9帧时间中位数/MAD、阈值6识别候选，保留65535、宽带共同变化和至少两个相邻通道的同号支持。这个设计避免把明显相干变化当作稀疏点逐一删除，却不能证明这些变化全部来自真实火焰。图1中短波与近红外的相对波动不同，简单的全波长统一倍率也不能充分描述所有变化。
''')
    parts.append(picture("raw_q1_coherent_change","图1：附件3中按宽带亮度相对局部中位数选择的一个相干变化。左为原始谱和9帧参考中位谱，右为两个波段的观测背景；该图不判定变化来自火焰还是仪器。"))
    parts.append(r'''### 3.2 已知注入不能代替真实干净光谱

在十炉各取4个分布于过程不同位置的137帧窗口，共40个真实参考窗口。窄通道试验只在原值100—16000之间注入倍率0.25/0.5/1.5/2.5/4，保证最大值64000，不制造新封顶；每个倍率使用相同位置。持续长度为1、3、5帧。另有波段/整帧相干倍率变化。共680个案例，无损保存参考、注入和修补结果及掩码。

下表为最终“修补召回”，不是未施加相干保护前的阈值候选召回，也不是真实噪点检出率；先平均同炉窗口，再平均十炉。原自然标记点和注入域外新增修补另作审计。
''')
    parts.append(tab(["注入倍率","1帧修补召回","3帧修补召回","5帧修补召回"],[
        [str(m)]+[fmt(inj.loc[(inj.multiplier==m)&(inj.length_frames==L),"repair_recall"].iloc[0],4) for L in [1,3,5]]
        for m in [.25,.5,1.5,2.5,4.]]))
    parts.append(r'''
单点强正偏离比小幅偏离更容易修补，但负向和中等倍率偏离仍可能留存。连续5帧占9帧局部窗口的多数，参考中位数会跟随异常，本规则因此近乎失效；这与简单合成例一致。修补比例低不能单独证明保真或低误报。

### 3.3 插值优劣随缺口定义改变

同一40个窗口检查1/3/11帧连续时间缺口，及在450/589/767/770/900 nm附近的3/9/25通道缺口。插值只接收保留坐标和值，隐藏原值仅用于评分。下表和图2评价的是原始记录，并非已知干净光谱。
''')
    parts.append(tab(["方向","宽度","方法","相对L₂","记录强度RMSE"],[
        [r.axis,int(r["size"]),r.method,fmt(r.relative_l2,4),fmt(r.rmse,1)]
        for _,r in gaps[gaps.scoring=="all"].iterrows()]))
    parts.append(picture("result_q1_gap_scale","图2：不同缺口宽度下的逐炉误差。空心点为各炉窗口平均，实心点为等炉平均；不是置信区间。缺口宽度改变时目标集合及相对误差分母也改变，因此不要求误差随宽度单调。"))
    parts.append(r'''短时间缺口上PCHIP有所改善，11帧缺口上线性略好。波段方向的差别较小，且随宽度/评分量变化。这不推翻旧协议下线性默认的结论，而是说明应把结论绑定具体缺口，不能写成“线性在所有情况下优于PCHIP”。

### 3.4 自然封顶峰高仍没有可验证的有限上界

在截尾观测模型I_obs=min(I_latent,65535)下，对一个封顶节点，任意I_latent=65535+A、A≥0都会给出相同记录。若没有额外的物理上界、标定或形状约束，无法从这条观测推导有限峰高上界。有限个自然节点的连续分片曲面也能在封顶节点抬高并保持其他节点，因此“连续”本身不能解决问题。人工削顶只能检验其模拟条件，不验证自然峰的真实高度。

## 4. 第二问：流率、异常尾段和时延可识别性

### 4.1 累计量贴合与流率准确是两项结论

供氧仍采用非负样条q和其积分累计量，不改变已验收的积分一致性。第一批只改变结点间距相对尺度0.5/1/2及系数平滑惩罚0.1/1/10，共9种参数组合。累计C的样本内拟合变化较小时，瞬时q的最大值也可能变化明显：
''')
    parts.append(tab(["炉次","C拟合RMSE范围/m³","q最大值范围/(m³/s)"],[
        [r.heat,fmt(r.C_rmse_min)+"—"+fmt(r.C_rmse_max),fmt(r.qmax_min)+"—"+fmt(r.qmax_max)] for _,r in oxy.iterrows()]))
    parts.append(picture("process_q2_regularization","图3：两个炉次在9种参数下的估计流率包络及旧版参考曲线。阴影是参数敏感性范围，不是置信区间，也不是已验证的真实流量范围。"))
    parts.append(r'''这一现象有结构依据。只知道一个正累计增量ΔC时，连续非负三角脉冲可以取任意足够大的峰高M，同时把底宽设为2ΔC/M，仍保持相同区间积分。没有带宽/上界条件，区间积分不唯一确定瞬时峰值。重复保持值还涉及数值变化与真实刷新时刻的区别，不能把所有相邻差分零值直接解释为枪流量为零。

### 4.2 两个尾段的伴随证据并不相同
''')
    parts.append(tab(["炉次","时刻/s","C单步增量/m³","亮度后/前中位数","CO₂前→后","CO前→后"],[
        [r.heat,fmt(r.time_s,1),fmt(r.counter_jump_m3,2),fmt(r.brightness_ratio_after_before),
         fmt(r.co2_before_median,2)+"→"+fmt(r.co2_after_median,2),fmt(r.co_before_median,2)+"→"+fmt(r.co_after_median,2)] for _,r in events.iterrows()]))
    parts.append(picture("raw_q2_tail_events","图4：两处转折附近的原始烟气、累计计数增量和光谱亮度。亮度以转折前10秒中位数归一化；附件5的文件在转折后11秒结束，图中不补造后续。"))
    parts.append(r'''附件5亮度约升11%，附件7约降68%，所以不能把两者笼统解释为同一种熄火。十炉原计数中还存在其他较大跳步而气体不塌陷；只用计数突变给气体置零没有证据。需要同时看已测气体才能识别的联合变化，也不能偷偷用作无气体输入预测器的门控。

尾段143行约占1.05%。在旧95维融合留出预测中，它们贡献CO₂约23.3%、CO约21.0%的pooled平方误差；累计氧基线对应约19.9%和13.0%。这解释了屏蔽选择为什么影响成绩，但高误差不能反过来证明数据失效。主结果保留全部值，屏蔽仍只是条件性敏感性。

### 4.3 进度时移与自由响应函数的等价类

在C严格增加的局部区间，考虑

$$u(v)=C^{-1}\{C(v-\tau_0)-k\},\qquad g(v)=F\{C(u(v))\}=F\{C(v-\tau_0)-k\}.$$

若有两个不同可行偏移k和k′=k+δ，共同目标有足够历史，定义域覆盖平移区间，且允许的F类对平移封闭，取F′(z)=F(z+δ)，则

$$F'\{C(v-\tau_0)-k'\}=F\{C(v-\tau_0)-k\}.$$

因此该自由进度响应模型无法唯一分离k与响应曲线的进度原点。这是针对该模型类的条件性证明，不能直接否定独立光谱源响应模型的可识别性。实际时钟使用原C的因果非减包络，平台与不足历史按广义逆规则单列；不把这个代数构造当作真实纯输运时延估计。

旧起始事件法的逆流量尺度仍是有用的表观描述，但需要保留反应起始与输运混合的限定。更精确的物理时延需要独立源事件、管道/采样系统响应或额外标定，而不是只换优化器。

## 5. 第三问：光谱信息在哪些条件下有用

### 5.1 固定输入块的差别

以下为完整H=0、13589目标、十炉等权平均。同一浅层模型预算下，增加输入维数并不必然增加跨炉可用信息。
''')
    full=ablation[(ablation.protocol=="full_H0")&(ablation.evaluation=="full")]
    names=[("oxygen","累计氧"),("process2","累计氧+流率"),("contrasts6","6维谱带对比"),("brightness4","4维亮度"),
           ("shape82","82维谱形"),("optical93","93维光谱"),("fusion95","95维融合"),("fusion_brightness6","亮度+过程6维")]
    parts.append(tab(["输入","CO₂/CO RMSE","CO₂/CO R²","CO₂/CO体积相对误差"],[
        [label,pair(full[full.model==name],"rmse"),pair(full[full.model==name],"r2"),pair(full[full.model==name],"volume_error")]
        for name,label in names]))
    parts.append(picture("result_q3_information_blocks","图5：固定输入块的误差除以各气体累计氧基线误差，低于1才优于该基线。此图使用完整H=0；不能与后面的共同目标实验混合分母。"))
    parts.append(r'''6维对比包括两个滤波尺度下的K候选谱带/相邻连续谱、Na候选谱带/连续谱及近红外/可见谱带对比。它们单独使用比93维略好，而大量分箱谱形在这批浅层跨炉模型下很弱。这个结果不能被概括为“谱形无用”或“光谱无用”，但足以反对无依据地增加维数。

固定16nm箱从350nm起，766nm恰为一条箱边界；两套名义波长轴中的候选峰位与此相邻。图6展示这种几何关系，不证明本厂仪表真的存在标定故障。后续受控试验会将箱边界、数值积分和UV公共基线分别处理。
''')
    parts.append(picture("raw_q3_band_boundaries","图6：各炉在对应谱窗排除封顶帧后先取中位谱，以该中位谱的谱窗最大值归一化，再按网格/前缀域取中位。该图只用于描述，不进入预测输入；纵轴放大局部谱形差别，虚线和点线是数值箱边界。"))
    parts.append(r'''### 5.2 按炉交叉拟合残差，避免样本内残差过于乐观

基线$b(C)$只用累计氧。对外层训练集合$S$，内层验证炉$j$不参与任何拟合；某残差训练炉$l$的目标为$r_l=y_l-b^{(-j,-l)}(C_l)$，其中上标表示从$S$同时排除$j,l$后训练的基线。修正器只在这些训练残差上拟合，再在内层验证炉选择$\alpha\in\{0,0.1,0.25,0.5,1\}$。选完后，在$S$重新生成按炉交叉拟合残差并拟合最终基线/修正器，预测外层炉。最后统一截非负。

下表使用共同v≥60s的12389目标，和上表完整H=0不同。
''')
    rr=residual[(residual.horizon_s==0)&(residual.evaluation=="full")]
    parts.append(tab(["共同目标上的方案","CO₂/CO RMSE","CO₂/CO R²","CO₂/CO体积相对误差"],[
        [label,pair(rr[rr.model==name],"rmse"),pair(rr[rr.model==name],"r2"),pair(rr[rr.model==name],"volume_error")]
        for name,label in [("optical93_matched_base","匹配累计氧基线"),("process2_nested","过程残差修正"),("optical93_nested","光谱残差修正"),("fusion95_nested","融合残差修正")]]))
    parts.append(picture("process_q3_residual_change","图7：光谱残差收缩相对同一累计氧基线的逐炉RMSE变化。负值改善，正值变差；未把不利炉次删除。"))
    parts.append(r'''CO₂平均RMSE从2.303降至2.252，约改善2.2%；CO从6.405升至6.505。虽然比简单直接拼接更接近“光谱修正”的目的，但改善小且不覆盖两个目标。α=0的回退是模型选择的一部分，不把选择了零修正的折算成有光谱增益。

### 5.3 支持域加权专家没有稳定替代合并训练

源炉专家的权重由当前过程/光谱特征与源炉相近累计氧窗口内的训练统计距离生成。内层验证时，合并模型、尺度和源支持统计全部从剩余训练炉重建；没有源炉支持时回退合并预测。β和距离带宽逐气体在内层按炉选择。
''')
    gg=gating[(gating.horizon_s==0)&(gating.evaluation=="full")]
    parts.append(tab(["同一共同目标上的组合","CO₂/CO RMSE","CO₂/CO R²"],[
        [label,pair(gg[gg.model==name],"rmse"),pair(gg[gg.model==name],"r2")]
        for name,label in [("fusion95_matched_base","合并95维基线"),("fusion95_nested","支持域专家/合并嵌套组合")]]))
    parts.append(r'''
CO略有改善而CO₂略有下降，两者都没有因此稳定超过相同目标上的累计氧强基线。相比单炉等权平均，受约束组合更合理，但不能把“权重更复杂”写成已经获得强泛化。

### 5.4 新网格/前缀域比同域新炉更困难

4个6B炉训练、6个6C炉测试，与反向6→4分开报告，均用共同H=0接收目标。这里的域由观测网格和炉号前缀定义，不据此推断硬件身份或因果原因。
''')
    dd=domains[(domains.horizon_s==0)&(domains.evaluation=="full")]
    parts.append(tab(["迁移方向","输入","CO₂/CO RMSE","CO₂/CO R²"],[
        [direction,name,pair(dd[(dd.protocol==direction)&(dd.model==name)],"rmse"),pair(dd[(dd.protocol==direction)&(dd.model==name)],"r2")]
        for direction in ["6B_to_6C","6C_to_6B"] for name in ["oxygen","optical93","fusion95"]]))
    parts.append(picture("result_q3_cross_domain","图8：整域迁移的RMSE除以同方向累计氧基线，分别显示两个气体。训练/目标域为4→6炉和6→4炉，不能把非对称数据量与域差异分开解释。"))
    parts.append(r'''纯光谱在整域迁移中明显不稳，尤其6C→6B的CO误差很大。累计氧基线相对稳健，但也不能推断未来任意钢种或仪器域都有效。反复用十炉挑选特征后，最需要的是新炉次和标定信息，而不是把现有十炉重新命名成外部测试。

## 6. 第一批可以直接用于修订的表述

1. Q1将“可靠去除异常”改为“保护相干变化的孤立偏离修补”，明确持续异常的盲点；线性/PCHIP结论绑定缺口尺度。自然封顶只保留观测下界，不给精确峰高。
2. Q2保留非负流率/积分一致性，增加q对正则参数的敏感性；不要把累计量缺口分数写成真实流率误差。两尾段原因未知，完整与屏蔽口径并列。时延只报告明确假设下的表观尺度或预测对齐偏好。
3. Q3保留强累计氧基线、纯光谱对照、简单融合与按炉交叉拟合修正；报告小改善、退步和域外失败。所有预测期比较使用共同目标，并与完整H=0分开。
4. 工业源状态/终点闭环控制仍需独立碳含量/温度、仪器波长和响应、枪流量日志或可识别事件等校准。现有烟气读数预测不能自行升级为已验证的炉内状态估计。

本检查点只覆盖第一批已运行研究，不把第二批候选或尚未运行的时钟响应器试验写成完成。所有数据、源码和对照均保留在本研究子目录，旧版完整解答及其冻结清单未被替换。
''')
    return "\n\n".join(parts)


if __name__=="__main__":
    text=phase1_text();target=STAGE/"第一批研究检查点.md";target.write_text(text,encoding="utf8")
    save(STAGE/"logs/checkpoint_build.json",dict(status="built",source_sha256=digest(__file__),
         output_sha256=digest(target),characters=len(text),figures=8))
    print({"status":"built","characters":len(text)},flush=True)
