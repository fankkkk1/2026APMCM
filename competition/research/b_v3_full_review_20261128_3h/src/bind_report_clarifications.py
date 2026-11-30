"""Bind the small post-QC report clarifications without overstating QC scope."""
from pathlib import Path
from datetime import datetime,timezone
import difflib,hashlib,json

HERE=Path(__file__).resolve().parents[1]
report=HERE/'第三版全文审阅与提升建议.md'
quality=json.loads((HERE/'checks/final_report_quality_review.json').read_text(encoding='utf8'))
current=report.read_text(encoding='utf8')
changes=[
 ('| §3.1，实页 5 | “an observed process fluctuation” 单独看略易预设变化的物理来源 | 可选改为 “an observed broadband variation”；全文已有原因未知的限定，不据此判定存在实质因果错误 |\n',
  '',
  'Optional precision from the separately completed coherent_variation_wording_note.json; not a newly established causal error.'),
 ('| [500,1500) | 3,830 |','| 500–1500 | 3,830 |',
  'Explicit half-open stratum interval labels match unchanged C<1500 and C<2500 code.'),
 ('| [1500,2500) | 3,781 |','| 1500–2500 | 3,781 |',
  'Boundary disambiguation only; no score or row changes.'),
 ('旧实验还包含一个因果保护规则：观察满 10 s 后，若目标前 10 s 的供氧斜率位于 `[0.8 × min(源炉早期斜率), 1.2 × max(源炉早期斜率)]` 之外，则从 t=10 s 起固定回退到五输入树，不采用历史参考分支；此前仍使用固定混合。它没有切换到纯供氧模型。本轮从冻结分支重新组成这一既有规则，结果与旧日志一致。',
  '旧实验还包含一个因果保护规则：观察满 10 s 后，若目标早期供氧斜率超出源炉早期斜率范围的 0.8–1.2 倍，则回退到五输入树，暂不采用历史参考分支；此前仍使用固定混合。它没有切换到纯供氧模型。本轮从冻结分支重新组成这一既有规则，结果与旧日志一致。',
  'Applies the independent QC optional precision: exact source support interval and fixed t>=10 s fallback.'),
 ('| §4.2，实页 12 | “The same routine outer gaps compare gas smoothers…” 的主语不自然 | 改为 “Gas smoothers are compared using the same routine outer gaps, without fitting hidden target values.” |\n',
  '',
  'Adds E03 from the completed independent English review; unchanged gap protocol.'),
 ('from 0.0763 with linear interpolation to 0.0423',
  'from 0.0763 to 0.0423',
  'Applies independent QC optional precision: names the existing baseline in the conclusion suggestion.')
]
previous=current
for new,old,reason in changes:
    assert previous.count(new)==1,(new[:100],previous.count(new))
    previous=previous.replace(new,old,1)
sha=lambda text:hashlib.sha256(text.encode('utf8')).hexdigest()
assert sha(previous)==quality['reviewed_report']['sha256']
snapshot=HERE/'evidence/report_reviewed_snapshot.md'
snapshot.write_text(previous,encoding='utf8')
diff=''.join(difflib.unified_diff(previous.splitlines(keepends=True),current.splitlines(keepends=True),fromfile='independently_reviewed_report',tofile='clarified_report'))
(HERE/'evidence/report_post_QC_clarifications.diff').write_text(diff,encoding='utf8')
receipt=dict(status='PASS_LIMITED_CLARIFICATION_BINDING',created_utc=datetime.now(timezone.utc).isoformat(),
    independent_reviewed_snapshot_sha256=sha(previous),clarified_report_sha256=sha(current),
    change_count=len(changes),changes=[dict(new=new,old=old,reason=reason) for new,old,reason in changes],
    limit='Independent final-report QC applies to the bound snapshot. This receipt checks exactly six local post-QC clarifications, supported by unchanged code/metrics and independent language-review findings. It does not relabel the final report as wholly re-reviewed or modify the manuscript.')
(HERE/'checks/report_post_QC_delta.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in receipt.items() if k!='changes'},ensure_ascii=False))
