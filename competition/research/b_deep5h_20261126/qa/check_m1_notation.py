"""Ancillary, local-only M1 algebra and selected-notation QA; no model fitting."""
from pathlib import Path
import hashlib
import json
import math
import re
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[4]
QA = Path(__file__).resolve().parent
REPORT = QA.parent / "题目分析报告.md"
TERMS = QA.parent / "术语表格.md"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

report = REPORT.read_text(encoding="utf-8")
block = re.search(r"\\\[\s*(u\(v\).*?)\\\]", report, flags=re.S).group(1).strip()
assert "F′(z)=F(z+δ)" in report
assert "D_h²=(1/4)Σ_j" in report
assert "S∖{j,l}" in report
assert "混合后统一max(0,·)" in report

def counter(t):
    return 2.0 * t + 0.01 * t * t

def inverse(c):
    return (-2.0 + math.sqrt(4.0 + 0.04 * c)) / 0.02

def response(c):
    return math.sin(c / 15.0) + 0.001 * c * c

errors = []
inverse_errors = []
for v in [20.0 + 0.5 * i for i in range(121)]:
    for delta in [-2.5, 2.5]:
        k, tau0 = 5.0, 3.0
        z = counter(v - tau0) - k
        zp = counter(v - tau0) - (k + delta)
        errors.append(abs(response(z) - response(zp + delta)))
        inverse_errors.append(abs(counter(inverse(z)) - z))
assert max(errors) <= 1e-12
assert max(inverse_errors) <= 1e-11

tex = r"""\documentclass[11pt]{article}
\usepackage[margin=0.75in]{geometry}
\usepackage{amsmath,amssymb}
\pagestyle{empty}
\begin{document}
\begin{center}\textbf{M1 selected-notation QA}\end{center}
\noindent Contract audit only. This page is not a competition figure or a research result.
\smallskip
\noindent Q2: exact display extracted from the current report.
\[
""" + block + r"""
\]
\noindent Signed translation and the common-domain equality:
\[
k'=k+\delta,\quad F'(z)=F(z+\delta),\quad
F'\{C(v-\tau_0)-k'\}=F\{C(v-\tau_0)-k\}.
\]
\noindent Q1: normalized notation for the explicitly defined injection and masks.
\[
I'=\operatorname{round}(mI),\quad 100\le I\le16000,
\quad m\in\{0.25,0.5,1.5,2.5,4\},\quad I'\le64000.
\]
\[
\operatorname{Rec}_{\mathrm{repair}}=\frac{|D'\cap A|}{|A|},\qquad
\operatorname{Rec}_{\mathrm{incremental}}=
\frac{|D'\cap(A\setminus D)|}{|A\setminus D|}.
\]
\[
\operatorname{RMSE}_A=
\sqrt{\frac{1}{|A|}\sum_{i\in A}(\widetilde I_i-I_i)^2},\qquad
\operatorname{relative}L_2=
\frac{\sqrt{\sum_{i\in A}(\widetilde I_i-I_i)^2}}
{\sqrt{\sum_{i\in A}I_i^2}}.
\]
\noindent Q3: normalized notation for expert support and mixture.
\[
W_h(C)=\{i:|C_{hi}-C|\le100\},\quad |W_h|\ge10,\qquad
s_j=\max\{\operatorname{IQR}_j(Z_{\mathrm{train}}),0.05\}.
\]
\[
D_h^2=\frac14\sum_{j=1}^4
\left[\frac{z_j-m_{hj}(C)}{s_j}\right]^2,\qquad
K_h=\mathbf1_{\{|W_h|\ge10\}}\exp\left[-\frac{D_h^2}{2\ell^2}\right],
\quad w_h=\frac{K_h}{\sum_r K_r}.
\]
\[
p=\max\left\{0,(1-\beta)b+\beta\sum_h w_hp_h\right\}.
\]
\noindent All unsupported sources: use the same pooled prediction; infinite bandwidth:
equal supported-source weights. All fits and summaries exclude the held heat.
\smallskip

\noindent Nested residual ledger, with outer training heats $S$, inner held heat $j$,
and residual target heat $l$:
\[
A=S\setminus\{j\},\qquad
b_l\text{ trained on }S\setminus\{j,l\},\qquad
r_l=y_l-b_l(C_l),\qquad p=\max\{0,b+\alpha\widehat r\}.
\]
\end{document}
"""
texpath = QA / "M1_notation_qa.tex"
texpath.write_text(tex, encoding="utf-8")
result = subprocess.run([
    "E:/texlive/2023/bin/windows/xelatex.exe", "-no-shell-escape",
    "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={QA}",
    str(texpath),
], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
(QA / "M1_notation_compile.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
assert result.returncode == 0, result.stdout[-2000:]
assert not re.search(r"Overfull|Missing character|LaTeX Warning|Font Warning", result.stdout)
import pymupdf
pdfpath = QA / "M1_notation_qa.pdf"
with pymupdf.open(pdfpath) as pdf:
    assert len(pdf) == 1, len(pdf)
    pdf[0].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).save(QA / "M1_notation_qa.png")
checks = {
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "scope": "Selected notation render and synthetic algebra check only; no model implementation, fitting, competition figure, or real-data numeric result.",
    "inputs": {str(REPORT.relative_to(ROOT)): sha(REPORT), str(TERMS.relative_to(ROOT)): sha(TERMS)},
    "translation_comparisons": len(errors),
    "maximum_translation_difference": max(errors),
    "maximum_inverse_roundtrip_difference": max(inverse_errors),
    "xelatex_exit_code": result.returncode,
    "compile_warning_matches": [],
    "rendered_pages": 1,
    "pdf_sha256": sha(pdfpath),
    "visual_acceptance": "Pending actual image inspection by reviewer; compilation alone is not visual acceptance."
}
(QA / "M1_notation_checks.json").write_text(json.dumps(checks, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
print(json.dumps(checks, indent=2, ensure_ascii=False))
