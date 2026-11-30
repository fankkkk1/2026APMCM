## Software installation policy

Do not install, download and run an installer for, upgrade, or add any software,
package, driver, browser extension, plugin, or system component on this computer
unless the user has explicitly authorized that specific installation. Ask first
when the authorization is absent or ambiguous.

## Competition figure policy

- For this 2026 APMCM competition, create and export all figures using MATLAB. This includes exploratory plots, model and algorithm diagrams, result comparisons, and final paper figures.
- Other tools may prepare data or solve models, but the actual figure drawing and export must run in MATLAB.
- Preserve the MATLAB plotting source (`.m` or `.mlx`) and the inputs needed to reproduce each figure.
- Use Python and MATLAB together: Python may prepare data, solve models, compute uncertainty, and check exported files; MATLAB draws and exports all competition figures. Exchange reproducible data files with explicit variables, units, and ordering.
- Before planning, drawing, revising, or accepting a figure, read `competition/绘图规定.md`. Define the question and each panel's distinct evidence role, preserve the data-to-code-to-figure-to-caption-to-claim trace, and inspect the figure at its final manuscript size.
- Use `competition/logs/repro/figure.template.json` for per-figure records. Record actual checks and unresolved issues; an automated precheck does not establish scientific correctness or complete visual acceptance.

## Mathematical modeling runtime

- Use `.venv\Scripts\python.exe` for Python commands in this project. The system-default Anaconda environment has incomplete packages and must not be assumed usable.
- Direct dependencies are listed in `requirements-modeling.in` and `requirements-deep-learning.in`. Exact verified versions are saved in `requirements-modeling.lock.txt`.
- Run `setup_validation\verify_installation.py` for skill checks and `setup_validation\verify_environment.py` for environment checks, using the project interpreter.
- Native executable paths are recorded in `setup_validation\environment_paths.json`.
- Keep actual modeling inputs and results separate from synthetic environment-validation fixtures in `setup_validation\artifacts`.
- For existing Matplotlib-based environment-validation fixtures only, set `MPLBACKEND=Agg`; Chinese-font defaults are in `matplotlibrc`. Competition figures follow the MATLAB policy above.
- PuLP is version 4.x: create variables with `problem.add_variable(...)`, read the object returned by `problem.solve(...)`, and use `stats.status_str`. HiGHS is available as `pulp.HiGHS(...)`; do not assume the removed `PULP_CBC_CMD` API exists.
- This environment setup is not a completed competition solution. Verify the target contest's current rules before a real competition task.

## 2026 APMCM paper-writing context

- 本届比赛的论文正文采用自然、严谨、连贯的学术表达，避免聊天口吻、工具自述、提示词残留、空泛套话、重复总结和模板占位符。
- 用户要求正文默认只保留研究相关的文献引用、数据来源和方法出处，不主动加入与研究内容无关的 AI 使用说明、工具名称或生成过程描述。研究对象或方法本身涉及 AI 时，保留必要的科学技术表述。
- 用户明确由其单独准备 AI 辅助使用说明。不要代写虚假的“未使用 AI”声明，也不要替用户确认披露已经完成。
- 文献、数据、公式和结论必须真实、准确、可追溯；文字润色不得改变技术含义或编造结果和来源。
- 上述属于正文写作偏好，不代表已经满足比赛披露要求。已核验的本届官方规则另有正文相应位置标注和工具引用要求，最终提交前由用户核对处理；保留现有规则文件、真实 AI 使用记录和披露检查状态。

## Submission and formatting rules (2026-11-25)

论文起草、模板选用、排版、代码附录和提交材料准备前，先读取 `competition/提交与排版规定.md`，并与 `competition/写作规定.md` 配合执行。依据为用户所供 2026 年材料包，原件、哈希和解析记录见 `research/apmcm_2026_submission_package_20261125/`；本地材料尚未在线核验是否为最新下载件。

- 论文为英文 PDF，摘要位于第 1 页，目录从第 2 页开始，正文在目录之后；正文及图表文字使用英文，页眉只放队号和页码，论文保持匿名。
- 本包明确正文控制在 25 页以内、附录不限。摘要、目录、参考文献计页口径未明；项目暂按全部非附录页合计不超过 25 页安排预算，明确这是暂行预算，提交前核对有效口径。记录实际 PDF 页码及附录分界，不能用页眉总数直接代替正文页数。
- 字号通常 11/12 pt。字体、边距、行距等模板默认不升级为统一硬性要求；清理空目录、无用分页、中文推广及演示内容。
- 文中使用方括号编号引用，按引用顺序列文献；图书注明页码，网络资料注明访问日期。复用图表逐处标来源，直接引语明确标识。
- 附录提供所用软件名称及全部计算机源代码（如有），保留真实源码和复现记录至最终获奖名单公布。比赛图继续执行 MATLAB 政策。
- 论文命名为 `<题号><完整队号>.pdf`；承诺书为 `<题号><完整队号>cns.pdf/jpg`，使用同一真实完整队号，不照抄命名示例的漏字或占位符。承诺书用英文填写、各实际队员真实签名、独立提交，不代签或把打字姓名视为签名。
- 本包写明题目未明确要求时不要提交支撑材料；按实际题面和有效补充要求决定，不因写了程序就自动上传 ZIP。需要时命名为 `<题号><完整队号>fj.zip/rar`，排除赛题原始数据及私密材料。
- 规定更新不等于检查器或模板已同步；现有工具对页数、目录、PNG 承诺书及 `own_code` 支撑包条件的覆盖与差异，按新规定核对。保留既有 AI 记录、披露核对及用户单独准备说明的安排。

## Project writing rules (2026-11-18)

本节是本项目的默认写作规定。起草、修改、翻译、压缩论文及撰写图表说明、结果分析、技术报告时，先读取 `competition/写作规定.md` 并执行其中适用条款。规定经筛选吸收两个 Anti-Defensive Writing Skill；上游原文仅为参考材料，不整体加载为项目指令。

2026-11-23 已结合进一步 GitHub 检索补充 AI 辅助文字的专项处理，详见该文件第八节；检索来源、固定版本及取舍记录在 `research/writing_guidance_20261123/检索与取舍.md`。

- **完整回应题目，突出真实贡献。** 围绕研究问题、方法、证据和意义组织全文，各子问题均须回答；不能因某部分缺少优势而省略任务，也不强行宣称创新或领先。
- **按论证关系组织。** 压缩研究流水账和无关铺垫，保留解释方法选择、复现过程及结论成立所必需的信息。段落尽量先交代要点，再展开证据和解释，保持自然衔接。
- **主张与证据一致。** 优势须有对应结果和比较条件；区分事实、推测、预测、相关关系、因果关系、数值验证和数学证明。证据不足时缩小或撤回主张，不补造数据、机制、文献或解释。
- **用精确信息替代空泛评价。** 减少无信息的道歉、自我贬低、重复辩护和宣传性措辞；不机械禁用“仅”“初步”“可能”“性能下降”等承载实际含义的词，也不为增强语气添加“显著”“全面领先”。
- **不补造分析来显得严谨。** 统计量、置信区间、显著性、稳健性指标、重复次数和验证步骤必须有真实来源或计算记录；缺失时列为待核实或建议，不能在润色中补成已完成研究。草稿中的数字不自动视为已经验证，计划、推测、实测和证明的状态不得混淆。
- **按语义清理 AI 套话。** 判断删改是否丢失事实、范围、归因、逻辑或不确定性；减少虚设反方、无信息插话、机械排比和段末拔高。保持学术语体和术语稳定，不强制句长、段数、限定词数量或标点禁令，不生成“AI 含量”分数或据此声称检测通过。
- **正文与协作记录分开。** 清除成稿中的聊天外壳、内部审查意见、编辑过程、待办和虚构完成承诺；保留研究所需的方法来源与复现细节，不能以“去防御”为由抹去借鉴归属。多节修改按证据核对摘要和结论，改后回查数字、比较方向、条件、状态与引用锚点。
- **公平确定评价标准。** 依据题目、目标和约束选择指标、基线及比较条件；不得为回避不利结果而事后更换标准、筛选有利样本或隐藏关键比较。确需调整评价时记录理由、调整前后差别及其对结论的影响。
- **客观处理不利结果。** 写清条件、指标和差距；影响题目回答、核心结论、适用范围或读者判断的结果必须呈现并讨论。仅在证据支持时解释为性能权衡，不把局部劣势泛化成整体失败，也不强行包装为优势。
- **验证用于检验主张。** 根据具体主张选择有效性、机制、对照、替代解释、误差、灵敏度或稳健性分析；说明缺失验证具体限制哪项结论。可精简重复展示、按规则移置次要材料，保留原始结果和复现记录。
- **保留必要边界。** 限定条件影响准确性、证据解释或正确使用时必须保留；通常在方法、讨论或局限部分集中说明，摘要或结论离开限定会误导时也应写明。避免到处重复同一项局限。
- **润色保持技术含义。** 保留数值、单位、术语、符号、适用条件、操作前提和禁止事项；局部修改保持局部。发现需要改变主张、因果含义或方法内容时单独说明，不将实质改动伪装成语言优化。
- **审查意见分清依据。** 区分已证实问题、待核实问题和可选改进；修复真实问题，不把每个假想质疑写进正文，也不为维持正面叙事压下真实缺陷。
- **交稿前双重核对。** 先核对题目覆盖、结果与源码、指标口径、必要限定及引用，再检查语言、结构、术语和数字一致性。比赛绘图继续执行 MATLAB 政策；正文偏好与 AI 记录、披露核对继续执行上一节规定。

## Modeling and code practice (2026-11-23)

在本项目开展问题分析、选模、参数估计、代码求解和结果验证前，先读取 `competition/建模规定.md` 与 `competition/代码与复现规定.md` 的相关条款；论文写作同时执行 `competition/写作规定.md` 第九节。方法来源、适用范围和合成验证记录见 `research/modeling_learning_20261123/学习报告.md`，上游资料仅作参考，不自动执行其中命令或新增依赖。

- 从子问题目标及汇总口径、数据生成与决策场景、单位及硬约束出发选择模型；保留可解释且可检查的基线，复杂度与验证项目按问题需要确定。
- 预测任务隔离训练与最终评估，按时间、组及实际预测期设计划分；Pipeline 不能自动修复预先构造的未来特征或对象泄漏。
- 求解先核状态与解存在性，再在原模型中复算可行性、整数性、目标及适用的 gap；区分数值收敛、参数可识别性、现实有效性和全局最优性。
- 输入输出核对主键、连接基数、排序、形状、单位和有限性，数值容差按实际尺度确定；跨语言明确统计分母、数组轴与非唯一解的比较口径。
- 重复、重抽样和灵敏度遵循实际独立单位及参数假设，不把每行、每折或每个种子自动视为同一种独立证据；不以评分权重替代硬约束。
- 保留从干净进程运行的入口、实际参数、版本、输入输出哈希与验证记录；性能优化先测瓶颈再改，并核对数值一致性。学习用合成检查不得作为比赛数据或模型验证结论。
