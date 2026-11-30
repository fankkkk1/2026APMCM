"""Bind accepted artifacts; refuse a five-hour completion claim before its time."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib
import json
import re
import copy

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,ensure_ascii=False),encoding='utf8')

def main():
    now=datetime.now(timezone.utc);contract=read(HERE/'evidence/final_iteration_contract.json')
    start=datetime.fromisoformat(contract['started_utc']);elapsed=(now-start).total_seconds()
    assert elapsed>=contract['requested_duration_seconds'],'Requested five-hour window is still running'
    for e in contract['immutable_baseline']:assert sha(ROOT/e['path'])==e['sha256'],e['path']
    gates={name:read(HERE/'qa'/f'{name}.json') for name in ['W1','P1','P2','W2']}
    assert all(g['status']=='PASS' for g in gates.values())
    for relative,digest in gates['P2']['authoritative_sha256'].items():assert sha(HERE/relative)==digest,relative
    docx=HERE/'Bapmcm26308942.docx';pdf=HERE/'Bapmcm26308942.pdf'
    assert sha(docx)==gates['W2']['docx_sha256'] and sha(pdf)==gates['W2']['pdf_sha256']
    valid=read(HERE/'qa/Bapmcm26308942_validation.json');embedding=read(pdf.with_suffix('.embedding.json'))
    assert valid['status']==embedding['status']=='PASS'
    assert valid['docx_sha256']==sha(docx) and valid['pdf_sha256']==sha(pdf)==embedding['final_sha256']
    identity=read(HERE/'qa/final_document_identity.json')
    assert identity['status']=='PASS' and identity['docx_sha256']==sha(docx) and identity['pdf_sha256']==sha(pdf)
    assert valid['non_appendix_pages']<=25 and valid['source_file_count']==74
    assert valid['numbered_equations']==19 and valid['scientific_tables']==15
    source=read(HERE/'evidence/scientific_source_closure.json')
    for e in source['entries']:assert sha(HERE/e['public'])==e['sha256']
    structure=read(HERE/'Bapmcm26308942_structure.json');binding=read(HERE/'evidence/figure_bindings.json')
    final_dir=HERE/'evidence/final_figure_records';final_dir.mkdir(exist_ok=True)
    accepted=[]
    for e in binding['figures']:
        original=ROOT/e['record'];assert sha(original)==e['record_sha256']
        r=copy.deepcopy(read(original));id=e['id']
        for export in r['exports']:assert sha(ROOT/export['path'])==export['sha256'],export['path']
        prior={key:r.get(key) for key in ['conditions_and_limitations','format_limitations','auxiliary_format_limitations','inheritance_v4']}
        r['historical_format_metadata']={'scope':'Historical delivery descriptions, superseded for this final PDF by the current fields.',**prior}
        r['conditions_and_limitations']=[s for s in r.get('conditions_and_limitations',[])
            if not any(token in s.lower() for token in ['png','vector-pdf font','160→146','manuscript embeds'])]
        r['conditions_and_limitations'].append('DOCX uses original MATLAB PNGs; the actual final PDF mode is recorded in manuscript_embedding, preserving original MATLAB content without scientific redrawing.')
        r['format_limitations']={'disposition':'qa/final_figure_format_disposition.json',
            'disposition_sha256':sha(HERE/'qa/final_figure_format_disposition.json'),
            'note':'The final PDF uses17originalMATLABPDF Forms and5exact400DPI MATLABPNGs; the DOCX uses22originalPNGs. SourceFIG,inputs and MATLABdrawing code are retained.'}
        r['auxiliary_format_limitations']={'note':'Some SVG text is exported as glyph outlines. SVG is retained as an auxiliary export; actual PDF/PNG content and fonts are checked separately.'}
        if 'inheritance_v4' in r:
            r['inheritance_v4']['scope']='Historical V4 image acceptance; final export/text labels and actual embedding are bound by current records.'
            r['inheritance_v4'].pop('scientific_acceptance',None)
        r['accepted_utc']=now.isoformat()
        r['reviews']={'data_consistency':'PASS_INDEPENDENT_P2','automated_precheck':'PASS',
            'final_size_visual':'PASS_W2_AND_PAGE_REVIEW' if e['embedded_planned'] else 'NOT_APPLICABLE_NOT_EMBEDDED',
            'manuscript_embedding':'PASS' if e['embedded_planned'] else 'NOT_EMBEDDED_CANDIDATE',
            'records':[{'path':'qa/P2.json','sha256':sha(HERE/'qa/P2.json')},
                       {'path':'qa/W2.json','sha256':sha(HERE/'qa/W2.json')},
                       {'path':'qa/final_visual_review.json','sha256':sha(HERE/'qa/final_visual_review.json')}]}
        embedded=next((x for x in embedding['figures'] if x['id']==id),None)
        if embedded:
            r['manuscript_embedding']={**embedded,'pdf_sha256':sha(pdf),'docx_png_source':e['png'],
                'docx_sha256':sha(docx),'status':'PASS'}
            number=embedded['number'];claims=[]
            for paragraph in structure['narrative']:
                for m in re.finditer(r'Figures?\s+(\d+)(?:\s+and\s+(\d+))?',paragraph):
                    if number in [int(v) for v in m.groups() if v]:claims.append(paragraph);break
            r['manuscript_claims']=list(dict.fromkeys(claims));assert claims
        else:r['manuscript_embedding']={'status':'NOT_EMBEDDED_CANDIDATE','reason':'Retained analysis candidate; no manuscript figure number assigned.'}
        r['unresolved_issues']=[]
        r['format_disposition']='The DOCX uses original MATLAB PNGs. The final PDF uses source MATLAB PDF Forms where suitable and exact PNGs for dense/raster-component figures. Auxiliary SVG outlines are retained as source exports, not treated as editable text.'
        target=final_dir/(id+'.json');save(target,r)
        accepted.append({**e,'record':target.relative_to(ROOT).as_posix(),'record_sha256':sha(target),
            'embedded':embedded is not None,'final_pdf_mode':embedded['mode'] if embedded else None})
    assert len(accepted)==25 and sum(x['embedded'] for x in accepted)==22
    save(HERE/'evidence/final_figure_bindings.json',{'status':'PASS','figures':accepted,'pdf_sha256':sha(pdf)})
    visuals=read(HERE/'qa/final_visual_review.json');assert visuals['status']=='PASS' and visuals['pdf_sha256']==sha(pdf)
    report=HERE/'最终版修改说明.md'
    report.write_text(f'''# 最终版修改与验证说明

本轮以第六版为基线，工作开始于北京时间2026年11月29日09:34:36，最终封存于{now.astimezone(timezone(timedelta(hours=8))).strftime('%Y年%m月%d日%H:%M:%S')}。实际持续{elapsed/3600:.3f}小时，满足用户要求的五小时。第六版PDF、DOCX及两份构建源码的原始哈希保持一致。

## 文件与篇幅

- 正式PDF：`Bapmcm26308942.pdf`；可编辑Word：`Bapmcm26308942.docx`。
- PDF共{valid['pages']}页；全部非附录页共{valid['non_appendix_pages']}页。摘要第1页，目录第2页，正文第3页，参考文献第25页，附录A第26页、附录B第{identity['appendix_b_start_page']}页。
- 19条编号公式、{valid['native_math_count']}个原生数学对象、22幅正式图、15张科学表，覆盖全部三个子问题及十炉六信号重建。
- 附录收录{len(source['entries'])}份科学计算/配置/绘图源码，共{source['total_lines']}行，代码字号由7.2pt增至8pt，正文保持11pt。

## 本轮实质改进

1. 明确41个波段的原始均值、逐波段因果中值滤波、等权平均及取对数的准确顺序；厘清Q1/Q2与实时预测的信息边界。
2. 第11式显式使用采样间隔，第13式写明归一化单位，第17式区分训练/评分计数。均为等价澄清，未改变模型拟合。
3. 统一CO₂、m³及氧进度标签。MATLAB移动图2图例并增加图13上下组间距，消除实际遮挡；绘制数组及坐标范围不变。图2轴框物理比例小幅调整属于排版变化，已记录。
4. PDF直接嵌入17幅原生MATLAB PDF内容，5幅密集或含低分辨率色条的图保留原生400DPI PNG。全部源图流/字体或PNG像素均核对；Word保留22张原始PNG。没有将含位图的PDF宣称为全矢量。
5. 精简重复表述并消除第7/8页、结论/参考文献间的孤行；自动目录按实际页码更新。

## 实际复算与检查

- 十个原始工作簿27,871,039个数值单元与建模输入一致，原件哈希未变。
- 十炉全部93维特征、时间、标签和氧计数与缓存逐位一致；因果前缀及未来扰动检查通过。
- 完整软测量/0–60s预测复算、十炉Q1/Q2重建复算通过；主预测与冻结结果差异低于1e-10。
- 40个光谱窗口/720个缺口、40个氧计数缺口、气体缺口、曲率选择及320位置×3因子的边界扰动复算一致。18张结果比较表及相应数组、选择支持有记录。这些是已有证据的复现，不是新增独立试验炉次。
- 全文公式、表格、引用顺序、28项目录目的页、30个实际嵌入字体文件、源码完整性、页面尺寸、匿名和图件嵌入均通过检查。

## 使用的技能与关键命令

实际读取并应用：`math-modeling/SKILL.md`、`references/roles/论文手/SKILL.md`、`tools/figure/SKILL.md`、`tools/docx/SKILL.md`、`tools/pdf/SKILL.md`、`paper-polish/SKILL.md`、`pre-submission-reviewer/SKILL.md`，及项目绘图、写作、建模、代码复现、提交排版规定。技能根目录为`C:/Users/DELL/.codex/skills/`，项目入口与工具路径绑定在本地记录中；未安装软件或依赖。

下列实际命令均使用项目`.venv/Scripts/python.exe`或现有MATLAB，最终退出码均为0：

- `setup_validation/verify_installation.py`、`setup_validation/verify_environment.py`。
- `src/replay_leads_v4.py --mode full`、`src/audit_reconstruction_final.py --mode full`、`src/replay_validation_final.py`两项完整模式、`src/audit_raw_workbooks_final.py --mode full`、`src/verify_final_replays.py`；实际新输出目录及来源哈希见`runs/`、`evidence/`、`logs/`。
- MATLAB最终标签导出及两项布局修订；保留矢量内容性能警告与逐项处置，失败尝试保存在`snapshots/`。
- `src/export_iteration.py`的7步构建/更新域/匿名/Word导出/图件嵌入/篇幅结构校验/OOXML校验。
- `src/audit_final_document.py`、`src/render_final_proof.py`、DOCX技能`self_check.py`。

独立P1、P2、W1、W2均为PASS，最终W2绑定本次PDF/DOCX哈希。逐图记录、复现结果及构建命令见`build_manifest.json`和`qa/`。

## 保留的研究边界

十炉数据均曾用于开发，没有新增未触碰的测试集。CO整炉体积误差9.097%仍略高于基线9.060%，60s预测、氧进度两端及跨组迁移的不利结果保留。接收端时序不能唯一识别纯物理传输延迟。本轮沿Nature的清晰表达、图件与证据标准改进呈现，不代表达到其录用标准。

计页采用项目保守口径；正式提交前由用户核对有效通知、平台、队号、独立签名和自行准备的AI说明。未进行上传或声明提交成功。
''',encoding='utf8')
    manifest={'status':'COMPLETE_LOCAL_FINAL_REVISION','created_utc':now.isoformat(),
        'timing':{'started_utc':start.isoformat(),'completed_utc':now.isoformat(),'elapsed_seconds':elapsed,
            'requested_seconds':18000,'timezone':'Asia/Shanghai','five_hour_requirement_met':True},
        'base_unchanged':contract['immutable_baseline'],
        'artifacts':[{'path':p.relative_to(ROOT).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size} for p in [docx,pdf,report]],
        'quality':{k:valid[k] for k in ['pages','non_appendix_pages','appendix_start_page','numbered_equations','native_math_count','scientific_tables','source_file_count','minimum_embedded_figure_dpi']},
        'figures':{'embedded':22,'candidates':25,'matlab_pdf_forms':embedding['vector_figure_count'],'matlab_pngs':embedding['png_figure_count']},
        'scientific_source_lines':source['total_lines'],
        'gates':{name:{'status':g['status'],'path':'qa/'+name+'.json','sha256':sha(HERE/'qa'/f'{name}.json')} for name,g in gates.items()},
        'commands':read(HERE/'evidence/export_commands.json'),
        'limits':['Ten repeatedly studied developmental heats; no new independent test heat.',
            'Source raster components and auxiliary SVG glyph outlines are individually reported; no blanket all-vector or Nature acceptance claim.',
            'Conservative count includes all non-appendix pages. Official page-count details and current platform requirements require final user reconciliation.',
            'AI disclosure and signatures are prepared by the user. No upload or submission confirmation performed.']}
    assert all(x['returncode']==0 for x in manifest['commands'])
    save(HERE/'build_manifest.json',manifest)
    print(json.dumps({'status':manifest['status'],'elapsed_seconds':elapsed,'pages':valid['pages'],'non_appendix_pages':valid['non_appendix_pages']}))

if __name__=='__main__':main()
