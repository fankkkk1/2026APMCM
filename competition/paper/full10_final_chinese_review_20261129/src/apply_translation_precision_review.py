"""Apply the independent W2 review's concrete translation clarifications."""
from pathlib import Path
import json

HERE=Path(__file__).resolve().parents[1]
path=HERE/'src/translations_zh.txt'
mapping={}
for line in path.read_text(encoding='utf8').splitlines():
    key,value=line.split(' | ',1);mapping[key]=value
changes={
    'U077':[
        ('在边界处，将绝对对数强度距离与同帧波长桥接估计、以及由其他同网格炉次训练的岭估计比较。若两种背景距离均未改善，则否决时间替换；距离相等时保留原值。',
         '在边界处，分别计算原值和替换建议到同帧波长桥接值及由其他同网格炉次训练的岭估计值的绝对对数强度距离。若替换建议对两种背景估计的距离均未缩短，则否决该时间替换；距离相等时保留原值。')],
    'U098':[('附近存在基线返回，并与两端点保持足够距离。',
             '附近存在基线返回，且与两侧端点值有足够的幅度差。')],
    'U095':[('节点间距','结点间距')],
    'U096':[('节点间距','结点间距')],
    'U100':[('样条节点及实根','样条结点及实根')],
    'U110':[('5 s节点','5 s结点间距')],
    'U210':[('目标煤气仅用于评分。','目标炉次的煤气观测值仅用于评分。')],
    'U258':[('最外侧值在坐标轴边界截断。','最外侧上下文通道的索引在坐标轴边界处截断。')],
    'U326':[('节点间距','结点间距')],
}
log=[]
for key,pairs in changes.items():
    for old,new in pairs:
        assert old in mapping[key],(key,old)
        mapping[key]=mapping[key].replace(old,new)
        log.append(dict(id=key,before=old,after=new))
path.write_text(''.join(f'{k} | {v}\n' for k,v in mapping.items()),encoding='utf8')
(HERE/'qa/translation_precision_fixes.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'applied_review_clarifications':len(log)}))
