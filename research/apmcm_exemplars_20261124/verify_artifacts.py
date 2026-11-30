"""Scoped artifact integrity checks; not scientific or contest certification."""
from __future__ import annotations
import argparse
import ast
import datetime as dt
import difflib
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]


def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()


def read(p):
    def reject(s):raise ValueError('Invalid JSON numeric constant '+s)
    return json.loads(p.read_text(encoding='utf-8-sig'),parse_constant=reject)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--complete',action='store_true');args=parser.parse_args()
    errors=[];checks={};manifest=read(ROOT/'archive_manifest.json');scope=read(ROOT/'阅读范围.json')
    checks['archive_identity']=sha(Path(manifest['source_archive']))==manifest['archive_sha256']
    if not checks['archive_identity']:errors.append('Original archive changed')
    for paper in manifest['papers']:
        p=ROOT/paper['local_path'];pages=read(ROOT/paper['extracted_path'])
        if sha(p)!=paper['sha256'] or p.stat().st_size!=paper['bytes']:errors.append('Source drift '+paper['id'])
        if len(pages)!=paper['page_count']:errors.append('Page mismatch '+paper['id'])
    if len(scope['papers'])!=16 or set(x['id'] for x in scope['papers'])!=set(x['id'] for x in manifest['papers']):errors.append('Paper coverage mismatch')
    p_by_id={x['id']:x for x in manifest['papers']}
    count=0
    for row in scope['papers']:
        nums=row['physical_text_pages_selected'];count+=len(nums)
        if len(set(nums))!=len(nums) or any(n<1 or n>p_by_id[row['id']]['page_count'] for n in nums):errors.append('Invalid selected page '+row['id'])
        if row['source_sha256']!=p_by_id[row['id']]['sha256']:errors.append('Scope source binding '+row['id'])
    if count!=scope['selected_physical_text_pages']:errors.append('Selected scope count mismatch')
    checks['source_counts']=manifest['counts'];checks['reading_locations']={'papers':len(scope['papers']),'selected_page_locations':count,'limits':'Page locations, not complete-page or full-paper reading proof'}
    previews=read(ROOT/'previews/render_manifest.json')
    if len(previews)!=10:errors.append('Preview count mismatch')
    for row in previews:
        if sha(ROOT/row['path'])!=row['sha256']:errors.append('Preview drift '+row['path'])
    checks['source_previews']={'files':len(previews),'scope':'Unmodified source render identity; visual observations recorded separately'}
    result=read(ROOT/'results/learning_run1/results.json')
    if result['status']!='PASS' or len(result['checks'])!=8 or result['source_sha256']!=sha(ROOT/'learning_checks.py'):errors.append('Main synthetic run binding')
    qa=read(ROOT/'qa/learning_run1/results.json')
    if qa['checks']!=result['checks'] or qa['source_sha256']!=result['source_sha256']:errors.append('Independent synthetic run mismatch')
    checks['synthetic_runs']={'groups':8,'main_source_bound':result['source_sha256'],'independent_values_match':qa['checks']==result['checks'],'scope':'Self-authored synthetic checks, not paper result reproduction'}
    before=read(ROOT/'project_before.json');preserve={};diff=[]
    for rel,old in before.items():
        p=PROJECT/rel;text=p.read_text(encoding='utf-8-sig')
        okay=sha(p)==old['sha256'] if rel in ['AGENTS.md','competition/绘图规定.md'] else text.startswith(old['text'])
        preserve[rel]={'preserved':okay,'current_sha256':sha(p)}
        if not okay:errors.append('Original project text changed '+rel)
        if sha(p)!=old['sha256']:diff.extend(difflib.unified_diff(old['text'].splitlines(True),text.splitlines(True),fromfile='before/'+rel,tofile='after/'+rel))
    new=PROJECT/'competition/往届论文借鉴.md'
    diff.extend(difflib.unified_diff([],new.read_text(encoding='utf-8').splitlines(True),fromfile='before/competition/往届论文借鉴.md',tofile='after/competition/往届论文借鉴.md'))
    (ROOT/'project_changes.diff').write_text(''.join(diff),encoding='utf-8');checks['preservation']=preserve
    syntax=0;json_count=0
    for p in ROOT.rglob('*.py'):
        syntax+=1
        try:ast.parse(p.read_text(encoding='utf-8-sig'))
        except Exception as e:errors.append('Python syntax '+str(p)+': '+str(e))
    for p in ROOT.rglob('*.json'):
        if p.name in ['verification.json','deliverable_manifest.json']:continue
        json_count+=1
        try:read(p)
        except Exception as e:errors.append('Strict JSON '+str(p)+': '+str(e))
    documents=list(ROOT.glob('*.md'))+list((ROOT/'qa').glob('*.md'))+[PROJECT/x for x in ['README.md','competition/往届论文借鉴.md','competition/建模规定.md','competition/代码与复现规定.md','competition/写作规定.md']]
    links=0
    for p in documents:
        text=p.read_text(encoding='utf-8')
        if '\ufffd' in text or '\x00' in text:errors.append('Replacement/NUL '+str(p))
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',text):
            target=unquote(target.strip().strip('<>').split('#',1)[0])
            if not target or target.startswith(('https://','http://','mailto:')):continue
            links+=1;t=Path(target)
            if not t.is_absolute():t=p.parent/t
            if not t.exists():errors.append('Broken local link '+str(p)+': '+target)
    checks['mechanical']={'python_syntax_files':syntax,'strict_json_files':json_count,'local_links':links}
    reviews={}
    for name in ['inventory_review.json','learning_review.json','final_review.json']:
        p=ROOT/'qa'/name
        if p.exists():
            r=read(p);reviews[name]={'status':r['status'],'sha256':sha(p)}
            if not r['status'].startswith('PASS'):errors.append('QA not passed '+name)
            if name=='final_review.json':
                for rel,expected in r.get('sha256',{}).items():
                    current=(PROJECT if rel.startswith('competition/') else ROOT)/rel
                    if not current.is_file() or sha(current)!=expected:errors.append('Reviewed artifact changed '+rel)
        else:reviews[name]={'status':'PENDING'}
    checks['reviews']=reviews
    if args.complete and any(x['status']=='PENDING' for x in reviews.values()):errors.append('Cannot complete with pending independent review')
    if args.complete and not errors:
        session=read(ROOT/'session.json');session.update(status='completed',finished_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),completion_scope='16 abstract/targeted readings,8 synthetic check groups,source-page inspection and project guidance; not complete-paper reproduction')
        (ROOT/'session.json').write_text(json.dumps(session,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    status='FAIL' if errors else 'PASS_completed' if args.complete else 'PASS_preflight'
    verification={'status':status,'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'errors':errors,'checks':checks,
                  'limits':['Integrity checks do not establish scientific correctness, prize status, whole-paper reading, original-result reproduction or competition compliance.',
                            'The source completeness limitation is retained; no missing appendix content was fabricated.',
                            'Software actions reflect task commands; not an inventory-based certification of machine-wide changes.']}
    (ROOT/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    files=[p for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name not in ['deliverable_manifest.json','verification.json']]
    (ROOT/'deliverable_manifest.json').write_text(json.dumps({'at_utc':verification['at_utc'],'files':[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(files)]},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':status,'errors':errors,'counts':checks['source_counts'],'reading_locations':count,'synthetic_groups':8,'local_links':links,'files_in_manifest':len(files),'reviews':reviews},ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
