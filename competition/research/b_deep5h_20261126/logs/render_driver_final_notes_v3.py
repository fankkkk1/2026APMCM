import sys
sys.path.insert(0,'C:\\Users\\DELL\\Documents\\ChatGPT\\2026APMCM\\competition\\research\\b_deep5h_20261126\\src')
"""Typeset detailed analysis with the already validated Pandoc/XeLaTeX chain."""
from pathlib import Path
import argparse,re,json,subprocess
import pymupdf as fitz
from common import ROOT as PARENT_ROOT,STAGE,save,digest
ROOT=STAGE
LOG=STAGE/'logs'
PANDOC=PARENT_ROOT/'.venv/Lib/site-packages/pypandoc/files/pandoc.exe';ENGINE=Path('E:/texlive/2023/bin/windows/xelatex.exe');OUT=STAGE/'results/reports'

def render(version):
 records=[];header=LOG/'typeset_header.tex';header.write_text('\\usepackage{graphicx}\n\\usepackage{booktabs,array,calc}\n\\emergencystretch=2em\n',encoding='utf8')
 for name,stem in [('论文修订建议_中英对照.md', 'B_manuscript_revision_notes')]:
  source=ROOT/name;text=source.read_text(encoding='utf8');plots=0;tables=0
  if any(ord(c)<32 and c not in '\n\t' for c in text):raise ValueError('Unexpected control character in manuscript')
  def fig(match):
   nonlocal plots
   plots+=1;p=(ROOT/match.group(2)).as_posix();caption=match.group(3)
   if match.group(1)!=caption:raise ValueError('Figure alt/caption mismatch')
   for a,b in [('%',r'\%'),('&',r'\&'),('_',r'\_')]:caption=caption.replace(a,b)
   return '\n'.join([r'\begin{center}',r'\begin{minipage}{\linewidth}',r'\centering',r'\includegraphics[width=160mm]{'+p+'}',r'\par\smallskip',r'\raggedright\small '+caption,r'\end{minipage}',r'\end{center}'])
  text=re.sub(r'!\[([^\]]*)\]\(([^\n]+\.png)\)\{width=160mm\}\n\n([^\n]+)',fig,text)
  def table(match):
   nonlocal tables
   markdown=match.group(0);lines=markdown.strip().splitlines()
   if len(lines)-2>12:return markdown
   converted=subprocess.run([str(PANDOC),'--from=markdown','--to=latex','--wrap=none'],input=markdown,capture_output=True,text=True,encoding='utf8',check=True).stdout
   if '\\endfirsthead' in converted:raise ValueError('Unexpected short-table head')
   converted=converted.replace('\\begin{longtable}[]','\\begin{tabular}').replace('\\endhead\n','').replace('\\bottomrule\\noalign{}\n\\endlastfoot\n','').replace('\\end{longtable}','\\bottomrule\\noalign{}\n\\end{tabular}')
   if '\\begin{tabular}' not in converted:raise ValueError('Short-table conversion failed')
   tables+=1;return '\n'.join([r'\begin{center}',r'\begin{minipage}{\linewidth}',r'\centering',r'\small',converted.strip(),r'\end{minipage}',r'\end{center}',''])
  if True:text=re.sub(r'(?m)^\|[^\n]+\n\|[-: |]+\n(?:\|[^\n]+(?:\n|$))+',table,text)
  derived=LOG/(stem+'_'+version+'.md');derived.write_text(text,encoding='utf8')
  pdf=OUT/(stem+'_'+version+'.pdf');command=[str(PANDOC),str(derived),'--standalone','--pdf-engine='+str(ENGINE),'-H',str(header),'-V','mainfont=Calibri','-V','CJKmainfont=Microsoft YaHei','-V','geometry:margin=15mm','-V','papersize=a4','-V','fontsize=11pt','-o',str(pdf)]
  r=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=240)
  rec=dict(source=name,source_sha256=digest(source),derived=derived.relative_to(ROOT).as_posix(),derived_sha256=digest(derived),command=command,returncode=r.returncode,stdout=r.stdout,stderr=r.stderr,figures=plots,short_tables=tables)
  if r.returncode==0:
   rec['output']=pdf.relative_to(ROOT).as_posix();rec['output_sha256']=digest(pdf)
   with fitz.open(pdf) as d:rec['pages']=len(d)
  records.append(rec);save(LOG/('render_'+version+'.json'),records)
  if r.returncode!=0 or 'Missing character' in r.stderr:raise RuntimeError(rec)
 print(json.dumps([{k:v for k,v in r.items() if k not in ['command','stdout']} for r in records],ensure_ascii=False,indent=2),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--version',default='v1');a=p.parse_args();render(a.version)
