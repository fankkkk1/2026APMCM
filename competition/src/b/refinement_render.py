"""Typeset internal analysis PDFs while keeping each MATLAB plot with caption.

The root Markdown stays readable. Only the derived PDF input uses a nonfloating
LaTeX minipage, with the already exported MATLAB vector PDF at 180 mm width.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
R=ROOT/'competition/logs/repro/b_refinement_20261126_1011'
PANDOC=ROOT/'.venv/Lib/site-packages/pypandoc/files/pandoc.exe'
ENGINE=Path('E:/texlive/2023/bin/windows/xelatex.exe')


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def typeset(version):
    records=[]
    header=R/'typeset_header.tex'
    header.write_text('\\usepackage{graphicx}\n\\usepackage{booktabs,array,calc}\n',encoding='utf8',newline='\n')
    for kind,name in [('analysis','题目分析报告.md'),('notation','术语表格.md'),
                      ('mechanism',str((R/'模型解释补充.md').relative_to(ROOT)))]:
        src=ROOT/name;text=src.read_text(encoding='utf8');plots=0;short_tables=0
        if kind=='analysis':
            cell='| competition/figures/b_refinement_20261126 |'
            if text.count(cell)!=1:raise ValueError('Expected one long figure-directory table cell')
            text=text.replace(cell,r'| \texttt{competition/\allowbreak figures/\allowbreak b\_refinement\_20261126} |')
            pattern=r'!\[([^\]]*)\]\(([^\n]+)\.png\)\{width=180mm\}\n\n(图Q[123]：[^\n]+)'
            def replace(match):
                nonlocal plots
                plots+=1;graphic=(ROOT/(match.group(2)+'.pdf')).as_posix()
                caption=match.group(3).replace('%',r'\%').replace('&',r'\&').replace('_',r'\_')
                return '\n'.join([r'\begin{center}',r'\begin{minipage}{\linewidth}',r'\centering',
                    r'\includegraphics[width=\linewidth]{'+graphic+'}',r'\par\smallskip',
                    r'\raggedright\small '+caption,r'\end{minipage}',r'\end{center}'])
            text=re.sub(pattern,replace,text)
            if plots!=3:raise ValueError('Expected exactly three figure/caption pairs')
            table_pattern=r'(?m)^\|[^\n]+\n\|[-: |]+\n(?:\|[^\n]+(?:\n|$))+'
            def keep_table(match):
                nonlocal short_tables
                markdown=match.group(0);lines=markdown.strip().splitlines()
                if len(lines)-2>12:return markdown
                converted=subprocess.run([str(PANDOC),'--from=markdown','--to=latex','--wrap=none'],
                    input=markdown,capture_output=True,text=True,encoding='utf8',timeout=30,check=True).stdout
                if '\\endfirsthead' in converted:raise ValueError('Unexpected captioned short-table structure')
                converted=converted.replace('\\begin{longtable}[]','\\begin{tabular}')
                converted=converted.replace('\\endhead\n','')
                converted=converted.replace('\\bottomrule\\noalign{}\n\\endlastfoot\n','')
                converted=converted.replace('\\end{longtable}','\\bottomrule\\noalign{}\n\\end{tabular}')
                if '\\begin{tabular}' not in converted:raise ValueError('Short table conversion failed')
                short_tables+=1
                return '\n'.join([r'\begin{center}',r'\begin{minipage}{\linewidth}',r'\centering',converted.rstrip(),r'\end{minipage}',r'\end{center}',''])
            text=re.sub(table_pattern,keep_table,text)
        intermediate=R/f'{kind}_typeset_{version}.md';intermediate.write_text(text,encoding='utf8',newline='\n')
        output=R/f'{kind}_refined_{version}.pdf'
        command=[str(PANDOC),str(intermediate),'--standalone','--pdf-engine='+str(ENGINE),'-H',str(header),
            '-V','mainfont=Arial','-V','CJKmainfont=Microsoft YaHei','-V','geometry:margin=15mm',
            '-V','papersize=a4','-V','fontsize=10pt','-o',str(output)]
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=180)
        record=dict(kind=kind,source=name,source_sha256=digest(src),intermediate=str(intermediate.relative_to(ROOT)),
            intermediate_sha256=digest(intermediate),output=str(output.relative_to(ROOT)),returncode=result.returncode,
            stdout=result.stdout,stderr=result.stderr,kept_plot_caption_pairs=plots,kept_short_tables=short_tables,command=command)
        if result.returncode==0:record['output_sha256']=digest(output)
        records.append(record)
        (R/f'render_{version}.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
        if result.returncode!=0 or 'Missing character' in result.stderr:raise RuntimeError(record)
    print(json.dumps([dict(kind=x['kind'],returncode=x['returncode'],output=x['output'],warnings=x['stderr']) for x in records],ensure_ascii=False,indent=2))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--version',default='v2');typeset(parser.parse_args().version)
