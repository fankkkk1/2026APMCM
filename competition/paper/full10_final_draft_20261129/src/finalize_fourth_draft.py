"""Bind actual accepted fourth-version deliverables without changing snapshots."""
import copy
import hashlib
import json
from datetime import datetime,timezone
from pathlib import Path

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def save(p,r):Path(p).write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf8')


def main():
    validation=read(HERE/'qa/Bapmcm26308942_validation.json')
    fidelity=read(HERE/'Bapmcm26308942.fidelity.json')
    visual=read(HERE/'qa/final_page_visual_review.json')
    gates={g:read(HERE/'qa'/(g+'.json')) for g in ['P1','W1','P2','W2']}
    assert all(r['status']=='PASS' for r in [validation,fidelity,visual,*gates.values()])
    assert validation['pdf_sha256']==visual['pdf_sha256']
    assert validation['non_appendix_pages']<=25 and validation['scientific_tables']==15
    assert len(validation['figures'])==22 and validation['numbered_equations']==17
    assert fidelity['all_matlab_figure_pixels_exact']
    disposition=read(HERE/'qa/figure_format_disposition.json')
    disposition['reviewed_pre_export_record']=dict(path='qa/figure_format_disposition.json',sha256=sha(HERE/'qa/figure_format_disposition.json'))
    disposition['primary_manuscript']='Final PDF embeds all 22 MATLAB PNGs with exact pixel preservation; actual final pages passed structure, author visual and independent W2 checks.'
    disposition['final_pixel_report']='Bapmcm26308942.fidelity.json'
    save(HERE/'qa/final_figure_format_disposition.json',disposition)
    contract=read(HERE/'evidence/revision_contract.json');preserved=[]
    for e in contract['preserve_parent']:
        assert sha(ROOT/e['path'])==e['sha256'];preserved.append({**e,'unchanged':True})
    save(HERE/'evidence/parent_integrity_final.json',dict(status='PASS',files=preserved))
    closure=read(HERE/'evidence/scientific_source_closure.json')
    assert len(closure['entries'])==closure['complete_source_count']==65
    for e in closure['entries']:assert sha(HERE/e['public'])==e['sha256']
    figures={Path(e['path']).stem:e for e in validation['figures']}
    bindings=read(HERE/'evidence/figure_bindings_v4.json');dest=HERE/'evidence/final_figure_records';dest.mkdir(exist_ok=True)
    now=datetime.now(timezone.utc).isoformat()
    for b in bindings['figures']:
        original=ROOT/b['record'];assert sha(original)==b['record_sha256']
        r=copy.deepcopy(read(original));r['reviewed_base_record']=dict(path=b['record'],sha256=sha(original))
        included=b['id'] in figures
        r['reviews'].update(data_consistency='PASS_P2_INCREMENTAL' if b['revised'] else 'INHERITED_BYTE_IDENTICAL',
            final_size_visual='PASS_FINAL_MANUSCRIPT' if included else 'INHERITED_CANDIDATE',
            manuscript_embedding='PASS_LOSSLESS_PIXELS' if included else 'NOT_EMBEDDED')
        r['reviews'].setdefault('records',[]).append(dict(checked_at_utc=now,p2='qa/P2.json',w2='qa/W2.json',
            author_visual='qa/final_page_visual_review.json',scope='Independent incremental numeric/figure review and actual final-page layout acceptance.'))
        if included:
            f=figures[b['id']];r['caption']['text']=f['caption'];r['supported_claim']=f['caption']
            r['manuscript_claims']=[dict(figure=f['number'],caption=f['caption'],actual_pdf_pages=f['caption_pages'])]
            r['manuscript_embedding']=dict(status='PASS',manuscript='Bapmcm26308942.docx',pdf='Bapmcm26308942.pdf',
                pdf_sha256=validation['pdf_sha256'],actual_pdf_pages=f['caption_pages'],width_mm=146,
                source_png_sha256=b['png_sha256'],pixel_report='Bapmcm26308942.fidelity.json')
        r['auxiliary_format_limitations']=dict(disposition='qa/final_figure_format_disposition.json',
            note='Verified MATLAB PNG pixels are embedded. Some SVG glyphs are outlines; auxiliary single-figure PDFs may have font warnings. Native FIG/source/input retained.')
        final=dest/(b['id']+'.json');save(final,r)
        b.update(record=final.relative_to(ROOT).as_posix(),record_sha256=sha(final),embedded=included)
    bindings.update(status='PASS_DELIVERY_WITH_DOCUMENTED_AUXILIARY_LIMITATIONS',embedded_count=len(figures))
    save(HERE/'evidence/final_figure_bindings_v4.json',bindings)
    manifest=dict(status='PASS',draft=4,created_utc=now,parent=contract['parent'],
        deliverables=[dict(path=(HERE/n).relative_to(ROOT).as_posix(),sha256=sha(HERE/n),bytes=(HERE/n).stat().st_size)
            for n in ['Bapmcm26308942.docx','Bapmcm26308942.pdf']],
        actual_pages=validation['pages'],non_appendix_pages=validation['non_appendix_pages'],
        appendix_A_first_page=validation['appendix_start_page'],figures=22,tables=15,
        numbered_equations=17,native_math_objects=validation['native_math_count'],complete_source_files=65,
        source_lines=closure['total_lines'],primary_predictions_unchanged=True,diagnostic_model_refits=True,
        parent_integrity='PASS',all_matlab_pixels_exact=True,minimum_figure_dpi=validation['minimum_embedded_figure_dpi'],
        gates={g:dict(status=r['status'],sha256=sha(HERE/'qa'/(g+'.json'))) for g,r in gates.items()},
        submitted=False,limitations=['Ten repeatedly studied heats; developmental evaluation.',
            'Transport is not uniquely identified; sole high-flow regime lacks replication.',
            'Auxiliary figure format warnings are preserved separately from the verified manuscript PDF.'])
    save(HERE/'build_manifest.json',manifest)
    note=f'''# 第四版修改说明

第四版在保留第三版原文件、原始数据及主模型预测的基础上，落实全文复核中有证据支持的改进。

1. Q1明确M0–M3是完整规则对照，说明共有保护机制、强度取样范围及320个位置×3倍数的干预口径；区分53项提议、7项否决保留原值与46项实际修复。
2. Q2加入中位数常数基线及逐炉供氧参数；保留移除唯一高流量炉后排名反转的结果，区分累计量重建与瞬时流率真值、事件时间尺度与纯输运时延。
3. Q3加入等权纯供氧树和实际分支对照，补充仅改变评分范围的尾段敏感性及进度分层；主方案仍为固定半权融合，未将探索性门控或进度权重升格为最终模型。
4. 图14在MATLAB中重绘，展示与主方案相同结构的7档提前预测，共同接收时刻支持为12389帧。保留CO在60秒时劣于匹配基线的结果，并解释裁剪H=0与完整H=0的不同。
5. 统一H与训练炉数量符号、稳定模型名称、图注和引用编号，补充两篇已核验领域文献；复现说明区分旧程序固定输出与新入口的目录保护。

实际PDF共{validation['pages']}页，其中全部非附录页{validation['non_appendix_pages']}页；附录A从实际第{validation['appendix_start_page']}页开始。保留22幅科学图、15张科学表、17个编号公式，以及65份完整科学源码/配置（{closure['total_lines']}行）。新增实验、诊断和MATLAB绘图源均已纳入附录。完整H=0预测与第三版逐帧差异不超过7.11×10⁻¹⁵；主文22幅图的PNG像素完整保留。

P1、W1、P2、W2及实际PDF结构、页数、源码完整性和图像核对均有本目录qa中的回执。图件原生FIG、绘图源及输入继续保留；辅助单图PDF的字体警告、部分SVG的字形轮廓限制见qa/final_figure_format_disposition.json，未将警告或原始失败记录改写为全通过。

交付为本目录Bapmcm26308942.docx和Bapmcm26308942.pdf；本次未执行比赛上传。结论仍限于十炉开发性验证，最终提交口径、承诺书和用户单独准备的披露材料继续按项目既有规定核对。
'''
    (HERE/'第四版修改说明.md').write_text(note,encoding='utf8')
    print(json.dumps({k:manifest[k] for k in ['status','actual_pages','non_appendix_pages','figures','tables','complete_source_files']},ensure_ascii=False))


if __name__=='__main__':main()
