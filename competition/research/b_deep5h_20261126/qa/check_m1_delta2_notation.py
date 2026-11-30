"""Selected contract-equation rendering for QA, not a competition artifact."""
from pathlib import Path
import hashlib,json,re,subprocess
import pymupdf

qa=Path(__file__).resolve().parent
source=qa.parent/'第二批研究合同.md'
text=source.read_text(encoding='utf8')
expected='8d0f00f748f41285e72b5469fe4e31a8227ab84d54fff9b7393a4fdf0cc0914c'
assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
assert 'z_center*z_neighbor>0' in text and '|z_neighbor|≥3' in text
assert '24格' in text and '16格' not in text
assert '暂缓，不在本批M1/P1范围' in text
block=re.search(r'\\\[(.*?)\\\]',text,re.S).group(1).strip()
tex=r'''\documentclass[11pt]{article}
\usepackage[margin=0.8in]{geometry}
\usepackage{amsmath,amssymb}
\pagestyle{empty}
\begin{document}
\begin{center}\textbf{M1 delta 2: selected contract notation audit}\end{center}
\noindent Scope: A/B/C contract only. This is QA, not an empirical result or a scientific figure.

\noindent A: gain and composition of raw-data supports.
\[
L_{i\lambda}=\log(1+I_{i\lambda}),\quad
g_i=\operatorname{med}_{\lambda}\!\left[L_{i\lambda}-
\operatorname{med}_{t,31}(L)_{i\lambda}\right],\quad R=L-g.
\]
\[
r_{\rm raw}=15+r_R\in\{19,17,30\},\qquad
z_{\rm center}z_{\rm neighbor}>0,\quad|z_{\rm neighbor}|\ge3.
\]
\noindent Current observed caps are excluded from statistics and preserved. Evaluation
uses common injection nodes with 30 original frames of context on both sides.

\medskip
\noindent B: exact objective extracted from the revised contract.
\[
'''+block+r'''
\]
\[
q(t)=Q_s\sum_r\beta_rB_r(t),\quad
Q_s=5\ \mathrm{m^3\,s^{-1}},\quad T_s=10\ \mathrm s,\quad\beta_r\ge0.
\]
\[
\frac{\eta T_s^3}{2}\int\left(\sum_r\beta_rB_r''\right)^2dt
=\frac{\eta T_s^3}{2Q_s^2}\int(q'')^2dt.
\]
\noindent Since $B_r''$ is linear on each cubic-spline knot interval, its pairwise
product has degree two; two-point Gauss quadrature is exact on that interval.
The two objective terms are dimensionless. Inner fitting and scale construction
exclude both outer and current inner gaps.

\medskip
\noindent C: shape normalization for edge/quadrature variants.
\[
s^{(a)}_{ib}=\log\!\max\{\operatorname{med}_{t,5}B^{(a)}_{ib},1\}
-b^{(0)}_i,\qquad a\in\{\mathrm{edge},\mathrm{quad}\}.
\]
\noindent Here $b^{(0)}$ is the original-box brightness on the same input and wavelength
shift. Only the 82 filtered shape columns change; the other 11 columns agree with
the original 93 on that same input and shift.
\[
41\ \text{bins},\quad40\ \text{internal edges},\quad
[350,1006]\ \mathrm{nm},\quad(\Delta\lambda_1,\Delta\lambda_{41})=(24,8)\ \mathrm{nm}.
\]
\noindent D is explicitly deferred and is not accepted by this gate.
\end{document}
'''
path=qa/'M1_delta2_notation.tex'
path.write_text(tex,encoding='utf8')
run=subprocess.run(['E:/texlive/2023/bin/windows/xelatex.exe','-no-shell-escape','-interaction=nonstopmode','-halt-on-error',f'-output-directory={qa}',str(path)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=60)
(qa/'M1_delta2_notation_compile.txt').write_text(run.stdout+run.stderr,encoding='utf8')
assert run.returncode==0,run.stdout[-2000:]
assert not re.search(r'Overfull|Missing character|LaTeX Warning|Font Warning',run.stdout)
pdf=qa/'M1_delta2_notation.pdf'
with pymupdf.open(pdf) as doc:
 assert len(doc)==1
 doc[0].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).save(qa/'M1_delta2_notation.png')
result={'contract_sha256':expected,'pdf_sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'compile_exit_code':run.returncode,'warnings':[],'pages':1,'visual_acceptance':'Pending actual image inspection; selected-equation audit only.'}
(qa/'M1_delta2_notation_checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
print(json.dumps(result,indent=2))
