"""Join retrieval records with explicit reading scope; do not inflate source counts."""
from __future__ import annotations
from collections import defaultdict
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
MANIFESTS=["source_manifest.json","deep_reading_manifest.json","extension_source_manifest.json","topic_source_manifest.json",
           "block2_source_manifest.json","simulation_paper_manifest.json","identifiability_source_manifest.json",
           "identifiability_abstract_manifest.json","conditional_solver_source_manifest.json","late_robustness_source_manifest.json"]

EXTENDED=[
 ("D01","original_research_selected_pages","PDF1–5,8–11,15–16; performance targets, covariance, theorem6 and two-fold case","不同折复用数据；先界定所估误差及方差，不能机械套独立均值公式。","深化已有M31摘要；未审计全部证明或复现原实验。"),
 ("D02","original_research_selected_pages","PDF16–25, sections4.4–6, especially model selection within evaluation","评估应包含实际会执行的训练与选择程序。","深化已有M30摘要；未重做原文分类器、数据或效果量。"),
 ("D03","official_modeling_documentation","Cookbook7.2–7.3; opening scaling/exponential examples of7.4","从边界推导Big-M，分别检查病态、数值尺度与原约束。","未安装MOSEK；没有把文档例子的数值当本项目结果。"),
 ("D04","official_example_selected_sections","Lag construction,rolling features,random split and TimeSeriesSplit explanation","区分输入有效时间与可得时间，切分匹配部署问题。","未运行下载的Matplotlib示例；合成时间合同未验证真实预测准确率。"),
 ("D05","official_document_with_identified_caveats","Two-stage formulation,non-anticipativity,information values,CVaR expressions","共享先期信息；具体公式需独立量纲与极端情况检查。","抓取版本EVPI方向及离散CVaR简化需修正；保留快照，不否定全部文档。未装PyPSA。"),
 ("D06","original_author_manuscript_selected_pages","Author manuscript2001-11-28; PDF1–6,8–10,14–17, especially definition and theorem10","离散分位点概率质量下采用准确尾部定义和极小化表达。","不是已核出版元数据的完整正式参考条目；未复现文中金融应用。"),
 ("E01","official_algorithm_documentation","Performance-indicator definitions; HV reference and IGD reference-set sections","评价权衡集时固定方向、参照与可比范围。","只对自编有限集合验算几何；未跑NSGA-II或验证软件所有指标。"),
 ("E02","official_formulation_documentation","Objective direction,inequality encoding and scaling in problem definition","目标与不等式方向要一致，数值尺度与原约束分别核对。","未执行教程；等式接口不可由不等式G<=0段落泛化。"),
 ("E03","official_evaluation_documentation","Convergence/evaluation-budget,HV and decision-making selected explanation","随机求解预算、稳定性与近似前沿不混同全局证明。","未复现教程图或算法性能；未采用其中示例数值作为证据。"),
 ("E04","official_python312_documentation","timeit.repeat/Timer,GC behaviour and interpretation of timing vectors","同一设置保留重复计时，说明统计用途和GC。","七次本机单次调用仅作描述，不宣称普遍排序或总体速度CI。"),
 ("E05","official_python312_documentation","Introduction,profiling versus benchmarking,cProfile/pstats usage","先找热点，再以未剖析运行比较；剖析开销不能当性能差。","未安装line-profiler、py-spy等工具；未作实际竞赛程序提速。"),
 ("E06","official_api_selected_parameters","loadmat squeeze/mat_dtype,format support and notes","格式版本、方向和逻辑类型显式处理。","限定实际numeric/cell/mask/time合同；不能据此声称任意MATLAB对象可读。"),
 ("E07","official_api_selected_parameters","savemat oned_as,format and numeric array examples","写出时就说明行列、类型与单位；跨语言实际往返核对。","未复制文档数据；未假定相同种子在两种语言给相同样本。"),
 ("E08","original_arxiv_metadata_and_abstract","Official arXiv author/title,abstract and revision history; v2 dated2026-09-17","记录本机程序性技能的来源与使用范围。","只核元数据/摘要，未通读论文或独立复现可靠性/效率主张；引用置学习报告，不改比赛正文。"),
 ("F02","open_textbook_selected_paragraphs","Chapter3.1 opening:calendar,population and inflation adjustments; transformations context","总量、率和人均量按题目目标选择。","不是全部第3章；bias-adjustment内容来自M23第5.6节，不冒称在本页。"),
 ("F03","open_textbook_selected_sections","Chapter7 selected error-assumption context,scenario forecasts and prediction-interval section7.5","预测区间说明模型与固定未来解释变量等条件。","未运行R教程；未把书中近似1.96表达称为所有样本的精确t区间。"),
 ("F04","original_author_manuscript_selected_text","arXiv1712.03198v3(2018-12-05),PDF1–21 methods text/tables and worked-example introduction","按目标、生成机制、估计对象、方法、性能量组织模拟并报告MC误差。","作者稿含占位DOI不照搬；未审阅全部33页或视觉验收原图，未复现生存案例。该阅读发生于首轮模拟之后。"),
 ("G01","official_api_selected_definition","PCA centering,variance components and SVD-related selected description","高保留方差不能替代预测目标的验证。","自编完整四点总体用NumPy SVD验算；不是训练集/测试集比较或对全部PCA实现的评价。"),
 ("G02","official_api_selected_class","TOPSIS class,normalization parameter and preference-function context","评价须定义归一化、方向、候选集与理想点。","反例明确采用自编向量归一化变体，不声称是该库默认配置；AHP另为独立代数构造。"),
 ("H03","official_api_formulation_and_status","lsq_linear formulation,bounds,convexity,solver choices,status/success and termination","给定速率后的线性校准检查有界最小二乘与原单位RSS。","非线性三参数问题不继承该凸子问题的全局性质。"),
 ("I01","original_published_paper_selected_pages","Physical PDF1–5 (printed35–39): uncertainty budget,proposition1,LP dual reformulation and theorem2 assumptions; theorem3 statement only","区分所设集合内的可行性保证与附条件的概率界；保护预算不直接等于置信水平。","未通读19页、未审计后续概率证明或复现论文应用；自编三维精确算术例子单独标明合成。"),
]

EXCLUDED={
 "M02":"归档页面正文不足（约399字符），未当作NIST完整V&V依据。",
 "M06":"归档供备用；未实质审阅或用于本轮新规定。",
 "F01":"HTTP获取成功但只得浏览器检查页（约131字符）；不用作论文正文证据。",
 "H01":"作者大学PDF抓取SSL失败；未声称已读全文。",
 "H02":"HTTP获取成功但只得约100字符检查页；不算已读原始文摘。",
}


def main():
    sources=[]
    for name in MANIFESTS:
        data=json.loads((ROOT/name).read_text(encoding="utf-8"))
        for row in data["sources"]:sources.append({**row,"retrieval_manifest":name})
    if len({r["id"] for r in sources})!=len(sources):raise ValueError("Duplicate retrieval IDs")
    notes=json.loads((ROOT/"reading_notes.json").read_text(encoding="utf-8"))["notes"]
    extra=[dict(source_id=i,evidence_type=e,read_scope=s,adopted_lesson=l,limits=x) for i,e,s,l,x in EXTENDED]
    all_notes={r["source_id"]:r for r in notes+extra}
    by_id={r["id"]:r for r in sources}
    if set(all_notes)-set(by_id):raise ValueError("Reading note lacks retrieval ID")
    hashes=defaultdict(list)
    for r in sources:
        if r["status"]=="fetched":
            file=ROOT/r["local_path"]
            if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=r["sha256"]:raise ValueError(f"Source drift {r['id']}")
            hashes[r["sha256"]].append(r["id"])
        r["retrieval_reading_status"]=r.get("reading_status","not_recorded_in_original_retrieval")
        r["reading_note"]=all_notes.get(r["id"])
        if r["reading_note"]:
            r["reading_status"]="reviewed_with_explicit_scope"
        elif r["id"] in ["M02","F01","H02"]:
            r["reading_status"]="not_substantive_access_or_content_insufficient"
        elif r["status"]!="fetched":
            r["reading_status"]="not_reviewed_retrieval_failed"
        else:
            r["reading_status"]="archived_not_reviewed"
        if r["id"]=="F02":
            r["retrieval_label"]=r["title"]
            r["title"]="FPP3 Transformations and adjustments (Chapter3 actual resource)"
        r["excluded_or_access_note"]=EXCLUDED.get(r["id"])
    counts={"retrieval_entries":len(sources),"http_fetch_success_entries":sum(r["status"]=="fetched" for r in sources),
            "failed_retrieval_entries":sum(r["status"]!="fetched" for r in sources),"scoped_reading_records":len(all_notes),
            "supplementary_scoped_reading_records":len(extra),"note":"Records are not independent studies or full-paper reads; include selected sections,abstracts and same-study deepening."}
    result={"date":"2026-11-23","counts":counts,"identical_payload_groups":[v for v in hashes.values() if len(v)>1],"sources":sources,
            "expanded_existing_scope":{"W01":"Additionally read rules7–10 main prose: result logic,discussion,prioritization and feedback; no original figure visual audit. Separately consulted the publisher correction on the web (DOI10.1371/journal.pcbi.1005830): it concerns the missing Fig1 key,not a retraction of the prose. This associated web check is not an additional archived payload or independent study.","W03":"Subsequently read the main prose of all ten rules,including3/4/6/7/9 and conclusion. Figure captions were encountered as extracted text; no independent visual audit of original illustrations,no external example execution or installation. Guidance on reuse,testing,refactoring and publication is adapted to project scope,not a fixed software framework.","M23":"Additionally read chapter5.6 inverse transformations and bias adjustment; exact lognormal relation derived independently, not copied from second-order approximation.","M11":"Additionally read t_eval output-grid semantics,stepwise event sign-change caveat and success definition; checked deterministic known-root example in both Python and MATLAB.","M22":"Additionally read physical PDF pages91–93,102–106,217–221 (printed89–91,100–104,215–219): communication/audience,iterative process,irrelevant assumptions,dimensional scoring and educational feedback/rubrics. These are teaching examples,not competition scoring or formatting authority; no full-guide reading claimed."},
            "local_primary_help":"Installed MATLAB R2026b optimoptions,exportgraphics help and executed native interfaces; not falsely counted as successful MathWorks web fetches."}
    (ROOT/"extended_reading_notes.json").write_text(json.dumps({"notes":extra,"not_used":EXCLUDED,"expanded_existing_scope":result["expanded_existing_scope"]},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (ROOT/"all_sources_index.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=["# 全部来源与实际阅读范围","",f"截至本索引更新，计{counts['retrieval_entries']}条归档获取记录，其中HTTP/内容下载成功{counts['http_fetch_success_entries']}条、失败{counts['failed_retrieval_entries']}条；有明确范围的定向阅读记录{counts['scoped_reading_records']}条。","",
           "这些不是同等独立来源，更不是全文阅读数量。包括教材选节、API选段、摘要、已读摘要的全文选页深化、同一章节入口以及获取失败/检查页。实际用途与限制逐条列明；HTTP成功、哈希通过不能证明内容充分或科学结论正确。","",
           "主阶段明细保留在原[来源目录](来源目录.md)；本表合并延长阶段，原始抓取记录不覆盖。合并JSON将原始初始阅读标记保存在retrieval_reading_status，当前是否选读由reading_status及具体reading_note说明，不能把抓取时的not_yet_reviewed当成最后状态。","",
           "## 获取、阅读与取舍","","| ID | 资料及本地快照 | 获取/实际审阅 | 学到什么及限制 |","| --- | --- | --- | --- |"]
    for r in sources:
        note=r["reading_note"]
        title=r["title"].replace("|","/")
        if r["id"]=="F02":title="FPP3第3章：变换与调整（实际资源范围）"
        local=f"[{title}]({r['local_path']})" if r.get("local_path") else title
        scope=("选读："+note["read_scope"]) if note else (EXCLUDED.get(r["id"]) or "获取失败，未审阅正文。")
        if r["id"] in result["expanded_existing_scope"]:
            scope += " 补读："+result["expanded_existing_scope"][r["id"]]
        lesson=(note["adopted_lesson"]+" 限制："+note["limits"]) if note else (r.get("error") or "不作为本轮采用的实质证据。")
        lines.append(f"| {r['id']} | {local} | {r['status']}；{scope.replace('|','/')} | {lesson.replace('|','/')} |")
    lines += ["","## 重复、版本与访问限制","", "相同字节载荷分组："+str(result["identical_payload_groups"])+"。D01/D02分别深化M31/M30同一研究，也不能当新增独立研究。",
              "","pandas stable页面与本机2.3.3有版本差别，采用C13匹配版；没有为文档新接口升级环境。MATLAB网页403与本机帮助/实际接口核对分开记录。F01/H02检查页和M02内容不足没有冒充有效正文。",
              "","F04为33页作者稿，实际选读前21页方法文字及表格，不是审阅全部原图或复现应用案例。M23额外阅读第5.6节；F02对应第3章，已分清资源范围。",
              "","M22晚阶段补读为PDF物理页91–93、102–106、217–221，对应印刷页89–91、100–104、215–219；教学反馈表与摘要评分示例不作为APMCM官方要求。取舍见[建模沟通补读](建模沟通补读.md)。",
              "","所有来源原文只作研究材料。未执行其安装命令或下载示例代码，未把原文整体升级为项目指令。最终采用的执行条款以competition目录的筛选规定为准。"]
    (ROOT/"全部来源索引.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps({**counts,"identical_payload_groups":result["identical_payload_groups"]},ensure_ascii=False))


if __name__=="__main__":main()
