"""Ancillary matrix-algebra contract QA, not the author's E implementation."""
from pathlib import Path
import json,hashlib,subprocess,re
import numpy as np
import pymupdf

qa=Path(__file__).resolve().parent
source=qa.parent/'低秩缺口对照增量合同.md'
expected='ad6fc3fb4c51c63cd5dd2d00955c2dd23af1c2b2b31402bdbc20ceeb316d49c8'
assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
A=np.array([[1.,0.],[1.,1.],[1.,3.]])
B=np.array([[1.,2.],[2.,1.],[1.,1.],[3.,1.]])
observed=A@B.T
hidden1=np.array([[1.,.5],[1.,2.5]])@B.T
hidden2=np.array([[1.,1.5],[1.,2.2]])@B.T
one,two=np.vstack([observed,hidden1]),np.vstack([observed,hidden2])
assert np.linalg.matrix_rank(one)==np.linalg.matrix_rank(two)==2
assert np.array_equal(one[:3],two[:3]) and not np.array_equal(hidden1,hidden2)
W=np.array([[.5,.5,0.],[0.,.25,.75]])
u,s,vt=np.linalg.svd(observed,full_matrices=False)
left=(W@(u[:,:2]*s[:2]))@vt[:2]
right=(W@observed)@(vt[:2].T@vt[:2])
assert np.max(abs(left-right))<1e-12
assert np.max(abs(left-hidden1))<1e-12
rng=np.random.default_rng(20261126)
noisy=rng.uniform(1,2,size=(6,4))
assert np.linalg.matrix_rank(noisy)==4
_,_,vt2=np.linalg.svd(noisy,full_matrices=False)
pred=noisy[:2]@(vt2[:2].T@vt2[:2])
complete=np.vstack([noisy,pred])
assert np.linalg.matrix_rank(complete)==4
rank1=np.array([[-1.,1.],[1.,-1.]])
assert np.linalg.matrix_rank(rank1)==1 and np.linalg.matrix_rank(np.clip(rank1,0,65535))==2
checks={'scope':'Synthetic matrix-algebra counterexamples and identities only; no author E program, real gap result or scientific figure.',
 'contract_sha256':expected,'same_observed_rows_distinct_rank2_completions':True,
 'projection_identity_max_abs_difference':float(np.max(abs(left-right))),
 'linear_factor_reconstruction_max_abs_difference':float(np.max(abs(left-hidden1))),
 'observed_rank_for_incompatible_rank2_example':4,'retained_original_completed_rank':4,
 'clipping_can_raise_rank':True}
tex=r'''\documentclass[11pt]{article}
\usepackage[margin=0.85in]{geometry}
\usepackage{amsmath,amssymb}
\pagestyle{empty}
\begin{document}
\begin{center}\textbf{E contract: selected algebra and notation QA}\end{center}
\noindent Missing-axis orientation and dimensions:
\[
Z_O\in\mathbb R^{m\times n},\quad Z_O=U\Sigma V^\top,\quad
U_r\in\mathbb R^{m\times r},\quad V_r\in\mathbb R^{n\times r},\quad
W\in\mathbb R^{d\times m}.
\]
\noindent $W$ linearly interpolates only retained rows at their actual coordinates.
The pre-clipping hidden prediction obeys
\[
\widehat Z_H=(WU_r\Sigma_r)V_r^\top
=(WZ_O)(V_rV_r^\top).
\]
\noindent This is an implementation identity, not physical validation. Retaining original
observed rows does not make the full reconstructed matrix rank $r$:
\[
\operatorname{rank}\begin{pmatrix}Z_O\\\widehat Z_H\end{pmatrix}
\ge\operatorname{rank}(Z_O).
\]
\noindent If $\operatorname{rank}(Z_O)>r$, exact rank-$\le r$ completion is infeasible.
For compatible nonzero loadings, changing hidden factors can give distinct
completions with identical observed rows. Linear-factor interpolation adds an assumption.

\medskip
\noindent With outer hidden block $H$ and current inner block $J_j$,
\[
O_j=\{0,\ldots,N-1\}\setminus(H\cup J_j),\qquad
\ell_j(r)=\frac{\|\widehat Z_{J_j}^{(-H,-J_j,r)}-Z_{J_j}\|_F}{\|Z_{J_j}\|_F}.
\]
\[
r_*\in\arg\min_{r\in\{2,4,8,16\}}\frac{\ell_1(r)+\ell_2(r)}2.
\]
\noindent Ties within $10^{-12}$ choose smaller $r$. Final outer prediction uses all
rows except $H$, restoring the inner validation blocks. For each fit, its hidden
values do not enter SVD or interpolation inputs. Inner held targets enter only
their declared validation loss; outer $H$ never enters rank selection.

\medskip
\noindent Relative-$L_2$ zero denominators and empty uncapped scoring sets are missing,
not zero loss. Two valid predeclared inner losses are required. Clipping is only
to the recorded $[0,65535]$ range and does not estimate a natural capped peak.
\end{document}
'''
path=qa/'M1_deltaE_notation.tex';path.write_text(tex,encoding='utf8')
run=subprocess.run(['E:/texlive/2023/bin/windows/xelatex.exe','-no-shell-escape','-interaction=nonstopmode','-halt-on-error',f'-output-directory={qa}',str(path)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=60)
(qa/'M1_deltaE_notation_compile.txt').write_text(run.stdout+run.stderr,encoding='utf8')
assert run.returncode==0,run.stdout[-1000:]
assert not re.search(r'Overfull|Missing character|LaTeX Warning|Font Warning',run.stdout)
pdf=qa/'M1_deltaE_notation.pdf'
with pymupdf.open(pdf) as doc:
 assert len(doc)==1
 doc[0].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).save(qa/'M1_deltaE_notation.png')
checks.update(compile_exit_code=0,notation_pages=1,pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),visual_acceptance='Pending actual PNG inspection.')
(qa/'M1_deltaE_algebra_checks.json').write_text(json.dumps(checks,indent=2)+'\n',encoding='utf8')
print(json.dumps(checks,indent=2))
