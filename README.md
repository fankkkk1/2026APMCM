# 2026 APMCM 成果与复现环境

## 成果入口

- 最后一次交付的英文论文（压缩代码附录版）：[PDF](competition/paper/full10_compact_appendix_20261129/Bapmcm26308942.pdf)、[Word](competition/paper/full10_compact_appendix_20261129/Bapmcm26308942.docx)、[配套源码包](competition/paper/full10_compact_appendix_20261129/Bapmcm26308942fj.zip)。交付记录见同目录 `delivery_receipt.json`。
- 最终研究稿、复算代码和证据：[competition/paper/full10_final_draft_20261129](competition/paper/full10_final_draft_20261129/)。
- 中文审查稿：[competition/paper/full10_final_chinese_review_20261129](competition/paper/full10_final_chinese_review_20261129/)。
- 建模源码：[competition/src](competition/src/)；MATLAB 最终图件：[competition/figures/full10_final_paper_20261129](competition/figures/full10_final_paper_20261129/)；结果与复现记录：[competition/results](competition/results/)、[competition/logs/repro](competition/logs/repro/)。

这是公开成果归档，未收录本机虚拟环境、凭据、私人身份及签名材料、原始赛题数据、内部 AI 使用记录、论文历史草稿和下载的第三方全文。上述文件仍保留在本地。完整复算需要另行准备合法取得的比赛原始数据，并按各入口配置路径；归档中的检查记录反映当时实际检查结果。

部分大型 SVG、CSV 等文本成果以无损 `.gz` 格式保存，原始路径、大小及 SHA-256 记录在 [github-assets.json](github-assets.json)。MATLAB 源码和其他成果保持原格式。克隆后，在已配置的 Python 环境中运行以下命令可恢复原文件；脚本逐项验证哈希，不覆盖内容不同的本地文件：

```powershell
.\.venv\Scripts\python.exe utils\github_assets.py restore
```

## 数学建模环境

本项目已建立独立的 Windows x64 / CPython 3.12.16 环境，解释器安装在用户目录下，由 uv 管理。运行项目代码时使用 `.venv\Scripts\python.exe`，或使用下面的启动入口。原 Anaconda 的部分计算库不完整且带有旧运行库，系统默认 `python` 不能代替本项目解释器。

## 开始使用

1. 双击 `Start-Jupyter.cmd` 启动本地 JupyterLab。
2. 选择内核 **Python (2026APMCM - Modeling)**。
3. 打开 `output/jupyter-notebook/environment-check.ipynb`，按顺序运行验证示例。

需要在命令行运行 `.py` 时，双击 `Open-Modeling-Terminal.cmd`。VS Code 已为本项目指定 `.venv`，并安装 Python、Jupyter、Ruff 扩展；已有的 LaTeX Workshop 可继续使用。

```powershell
.\.venv\Scripts\python.exe your_script.py
.\.venv\Scripts\python.exe -m pip check
```

## 已配置的主要能力

| 方向 | 组件 |
| --- | --- |
| 科学计算与数据 | NumPy、SciPy、pandas、Polars、PyArrow、SymPy、NetworkX、SimPy |
| 规划与优化 | SciPy/HiGHS、PuLP、OR-Tools、Pyomo、CVXPY、pymoo、DEAP、Optuna |
| 统计与预测 | statsmodels、ARCH、pmdarima、StatsForecast、Pingouin、Lifelines、HMMlearn、tslearn |
| 机器学习 | scikit-learn、imbalanced-learn、XGBoost、LightGBM、CatBoost、SHAP |
| 深度学习 | PyTorch、torchvision，使用官方 CPU 版，无需 CUDA |
| 决策与灵敏度 | SALib、scikit-fuzzy、pymcdm |
| 比赛图表与流程图 | MATLAB R2026b；全部比赛图的绘制和导出在 MATLAB 内运行 |
| 既有环境验证后端 | Matplotlib、Seaborn、Plotly、Kaleido、SciencePlots、Graphviz，仅保留环境验证与兼容能力 |
| 图像与 OCR | OpenCV、scikit-image、Pillow、RapidOCR/ONNX Runtime，本地 CPU 识别 |
| 地理数据 | GeoPandas、Shapely、PyProj、Pyogrio、Rasterio、OSMnx、Folium |
| 数据文件 | CSV、Excel、Parquet、HDF5、MATLAB v7.3、NetCDF |
| 文档处理 | python-docx、python-pptx、Pandoc、PyMuPDF、pypdf、pdfplumber、ReportLab、xlwings |
| 开发与实验 | JupyterLab、Notebook、IPython 内核、交互控件、pytest、Ruff、debugpy |

`matplotlibrc` 已设置微软雅黑、黑体等中文字体回退。Kaleido 静态导出使用电脑现有的 Edge；Jupyter 内核与启动入口已配置其路径。Graphviz 使用用户目录下的便携版本，其官方 SHA-256 校验已通过。

PuLP 安装的是 4.x，变量使用 `problem.add_variable(...)` 创建，`problem.solve(...)` 返回的结果对象通过 `stats.status_str` 读取状态。旧版 3.x 教程需要迁移。本环境已配置 HiGHS，可显式使用 `pulp.HiGHS(msg=False)` 求解。

电脑原有的 TeX Live 2023 / XeLaTeX 和 MATLAB R2026b 沿用。2026-11-17 经用户授权增装 Optimization、Statistics and Machine Learning、Global Optimization、Symbolic Math 四个工具箱，均已通过实际函数调用测试；MATLAB 保持 26.2.0.3386108，未升级。安装记录见 `setup_validation/toolbox_install_20261117/安装与验证记录.md`，专项结果见 `setup_validation/artifacts/toolboxes/matlab_toolbox_check.json`。

## 检查与复现

双击 `Verify-Environment.cmd`，或运行：

```powershell
.\.venv\Scripts\python.exe setup_validation\verify_environment.py
.\.venv\Scripts\python.exe setup_validation\verify_installation.py
```

- `setup_validation/environment_check.json`：环境检测结果、解释器、实际版本、失败项。
- `setup_validation/installation_check.json`：6 项 Codex 技能的文件校验与运行结果。
- `setup_validation/environment_paths.json`：本机原生工具路径与 Graphviz 下载校验信息。
- `setup_validation/artifacts/`：验证时生成的合成样例，不是比赛数据或研究结论。
- `requirements-modeling.in`：常用组件清单。
- `requirements-deep-learning.in`：CPU 深度学习组件和官方下载索引。
- `requirements-modeling.lock.txt`：验证环境中 Python 包的精确版本。

需要在另一套 Windows x64 / Python 3.12 环境重装 Python 包时，可使用：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-modeling.lock.txt
```

此清单不包含独立安装的 Graphviz、VS Code、TeX Live 或 MATLAB。迁移到另一台电脑后，需重新核对这些原生工具路径，再运行 `setup_validation/configure_environment.py` 配置启动入口和内核。

这里的验证只覆盖安装和常用功能。正式建模还需对真实数据、模型假设、误差、灵敏度和当届竞赛规则逐项检查。

## 三角色环境复核（2026-11-17）

已按 GitHub 官方仓库要求复核建模手、编程手、论文手的依赖。详细来源、版本、测试结果与限制见 `setup_validation/三角色环境配置报告.md`，原始证据见 `setup_validation/role_research/github_requirements.json`。

- `Start-MATLAB.cmd`：以本项目为工作目录启动现有 MATLAB，并加载 `utils/` 中的出版绘图辅助代码。
- `Verify-Role-Workflow.cmd`：运行 Python 数据 → MATLAB 绘图 → Word 原生公式与图片 → PDF 的合成链路检查。
- `.vscode/settings.json` 与现有 Jupyter 内核已补齐项目 Python、Pandoc、MATLAB、TeX 与 PDF 工具路径。
- `setup_validation/search_role_literature.py`：使用现有 Skill 的解析与融合能力，在项目层适配 AnySearch 当前学术路由，并显式报告双引擎健康状态。OpenAlex 已接入本机 Windows DPAPI 加密保存的个人 Key；2026-11-17 实测两个引擎均通过，并取得 DOI 一致结果。报告见 `setup_validation/scholar_role_check.json`。
- `Configure-OpenAlex.cmd`：在本机隐藏输入或更新 OpenAlex Key，验证后加密保存到已被 Git 忽略的项目私有目录。Key 不进入聊天、代码或命令参数；仅通过认证请求头发给 OpenAlex。日额度耗尽时不反复重试，短时限流执行有界退避。
- 三角色初始复核未安装或升级软件；随后经用户授权增装了上述四个 MATLAB 工具箱。GPU 版 PyTorch、MATLAB Engine 仍未新增，其他专用工具箱按实际题目另行确认。

正式比赛的探索图、流程图和论文图均遵循 MATLAB 政策。既有 Notebook 中的 Matplotlib 示例是环境验证夹具，不用于比赛分析或论文插图。

## 建模补充 Skill（2026-11-17）

经用户授权，新增 `scientific-critical-thinking`、`scientific-brainstorming`、`matlab-solve-optimization`、`matlab-use-symbolic-math`、`matlab-read-documentation`。五项均固定到已记录的 GitHub 提交，48 个上游文件逐字节校验通过；三个 Python 辅助 CLI 与四项 MATLAB 功能测试通过。

原有 `math-modeling` 继续组织主流程，新项按模型探索、假设审查、优化求解、符号推导及文档查询任务加载。MathWorks 示例中的 MCP 调用链未配置；本次通过现有 MATLAB `-batch` 实测函数及官方文档辅助程序。完整来源、许可证、使用边界和复查命令见 `setup_validation/skill_supplements_20261117/安装与验证记录.md`。

## 编程补充 Skill（2026-11-17）

经用户授权，新增 `python-testing-patterns`、`python-performance-optimization`、`matlab-review-code`、`matlab-debug-code`、`matlab-write-tests`、`matlab-optimize-performance`。六项固定到已记录的 GitHub 提交，36 个上游文件逐字节校验通过。既有 pytest、标准库 CPU/内存分析，以及 MATLAB 静态检查、异常诊断、参数化单元测试和官方性能辅助程序均通过基础验证。

MATLAB 沿用现有批处理方式；MCP 专用工具、交互断点、可选测试产品及 Python 扩展插件未在本次新增配置。安装来源、许可证、可用范围和复查命令见 `setup_validation/programming_skill_supplements_20261117/安装与验证记录.md`。复查六项新技能可运行 `.venv\Scripts\python.exe setup_validation\verify_supplemental_skills.py --group programming`。

## 写作补充 Skill（2026-11-17）

经用户授权，新增 `scientific-writing`、`paper-polish`、`citation-management`、`pre-submission-reviewer`，分别补充英文科学写作、学术英语润色、文献管理与终稿审查。四项固定到已记录的 GitHub 提交，63 个上游文件逐字节校验通过；14 个辅助 CLI 启动检查和 8 项离线合成样例检查通过。已有基础技能、建模与编程补充技能，以及 14 项环境检查也已复查通过。

写作继续采用“中文论证提纲 → 固定术语与符号 → 英文分节起草 → 技术与语言分别审查 → 最后完成摘要”。现有 `论文手` 组织论文工作，DOCX/LaTeX/PDF 工具负责文档输出；比赛图表仍统一由 MATLAB 绘制、导出并保留源文件。通用期刊模板、审稿评分和风格偏好不代替本届比赛规则或真实证据。

文献管理的常用路径可使用现有 `requests`；可选 Google Scholar 抓取所需的 `scholarly` 未安装。去重依据 DOI 或引用键，不是标题模糊匹配。来源、许可证、测试范围与限制见 `setup_validation/writing_skill_supplements_20261117/安装与验证记录.md`。复查四项新技能可运行 `.venv\Scripts\python.exe setup_validation\verify_supplemental_skills.py --group writing`。

## 按 2026 APMCM 规则准备的参赛工作区

`competition/参赛环境使用指南.md` 说明英文工作模板、现有 Word 转 PDF、匿名预检、AI 使用记录、支撑材料白名单打包与不可覆盖的版本快照。双击 `Open-Competition-Guide.cmd` 阅读，双击 `Check-Submission.cmd` 检查正式文件是否就绪。

官方比赛时间为北京时间 2026-11-26 06:00 至 2026-11-30 09:00。当前仅完成赛前环境与合成链路验证；实际队号、题号、正式题面及签字承诺书仍待填入。工具不会自动上传或声称已经提交。

2026-11-25 已将用户所供 2026 年材料的要求写入 [提交与排版规定](competition/提交与排版规定.md)，并同步 `AGENTS.md`、写作规定、使用指南和结构化规则记录：摘要 → 目录 → 正文，正文 25 页、附录不限，英文图表、引用、代码附录、承诺书及支撑材料提交条件。计页细则与平台要求保留待核对；模板和检查器尚未同步改造，其通过状态不覆盖新增检查。原件、来源与模板问题见 [解析清单](research/apmcm_2026_submission_package_20261125/解析与使用清单.md)。

## 项目写作规定（2026-11-18）

根目录 `AGENTS.md` 已加入默认写作规则，详细条款、写法示例、交稿检查清单及两个上游 Skill 的固定版本来源见 [competition/写作规定.md](competition/写作规定.md)。后续起草、修改、翻译和压缩按此执行：完整回答题目，突出有证据的贡献，减少流水账与空泛自我否定，保留关键不利结果和必要限定。此次为项目文档调整，未安装 Skill 或新增运行依赖。

## Python 与 MATLAB 协作绘图规定（2026-11-19）

[competition/绘图规定.md](competition/绘图规定.md) 明确 Python 负责数据处理、模型求解及文件检查，MATLAB 统一绘制和导出全部比赛图。每张图先明确研究问题与子图证据职责，再保存数据、变换、源码、图件、图注和正文主张的完整对应关系，最后按论文实际尺寸验收。示意图另查节点、连线方向及图层。

逐图记录从 [competition/logs/repro/figure.template.json](competition/logs/repro/figure.template.json) 复制填写；自动预检、目视检查与论文嵌入检查分别记录真实状态。现有 MATLAB 辅助代码继续使用，本次仅整合项目规范与记录模板。

## AI 防御性写作规范补充（2026-11-23）

继续检索 GitHub 并通读 8 个相关仓库的主 Skill 后，已在 [写作规定第八节](competition/写作规定.md#八ai-辅助文字的专项处理2026-11-23) 补充语义分类、统计与方法信息来源核对、协作痕迹清理和改前改后核对；核心要求已同步到 `AGENTS.md`。检索版本、采纳与舍弃理由见 [检索与取舍](research/writing_guidance_20261123/检索与取舍.md)。上游文件仅作为参考快照保存，未安装新 Skill、执行上游检查脚本或新增依赖。

## 建模、代码与论文学习记录（2026-11-23）

本轮在线学习形成 [建模规定](competition/建模规定.md)、[代码与复现规定](competition/代码与复现规定.md)，并补充 [写作规定](competition/写作规定.md) 第九节；核心入口已加入 `AGENTS.md`。来源、实际阅读范围、时间记录、合成小例与独立复核见 [学习报告](research/modeling_learning_20261123/学习报告.md)。示例只供学习验证，不是本届赛题成果；沿用现有 Python/MATLAB 环境和绘图分工。

## 往届优秀论文资料学习（2026-11-24）

用户所供2022—2025年16份PDF已完成摘要及定向章节学习，逐篇范围、建模与代码结构、写作取舍及合成检查见[学习报告](research/apmcm_exemplars_20261124/学习报告.md)。[往届论文借鉴](competition/往届论文借鉴.md)给出按题型迁移的工作顺序，具体风险已补入三项项目规定；旧文数字、图、软件和篇幅均不直接照搬。资料并非完整复现包，部分所列附录未包含在所供PDF中，未独立核验奖项或声称原结果已经复现。
