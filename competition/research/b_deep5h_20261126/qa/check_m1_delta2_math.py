"""Ancillary analytic contract checks; no new research implementation/fitting."""
from pathlib import Path
import json
import numpy as np
from scipy.interpolate import BSpline
from numpy.polynomial.legendre import leggauss

QA=Path(__file__).resolve().parent
rows=[]
for h in [2.5,5.,10.,20.]:
    breaks=np.arange(0,100.+h/2,h)
    knots=np.r_[np.repeat(0.,4),breaks[1:-1],np.repeat(100.,4)]
    n=len(knots)-4
    basis=BSpline(knots,np.eye(n),3,axis=0)
    def gram(order):
        x,w=leggauss(order)
        out=np.zeros((n,n))
        for a,b in zip(breaks[:-1],breaks[1:]):
            q=(a+b)/2+(b-a)/2*x
            d=basis(q,nu=2)
            out += d.T @ (d*(w*(b-a)/2)[:,None])
        return out
    r2,r6=gram(2),gram(6)
    assert np.allclose(r2,r6,rtol=1e-12,atol=1e-14)
    greville=np.array([knots[j+1:j+4].mean() for j in range(n)])
    q=lambda t:5.+.02*t+.0005*t*t
    beta=np.linalg.solve(basis(greville),q(greville)/5.)
    assert beta.min()>0
    physical=float((5.*beta)@r2@(5.*beta))
    expected=100.*(.001**2)
    assert np.isclose(physical,expected,rtol=1e-8,atol=1e-12)
    left=float(.001*10.**3/2*(beta@r2@beta))
    right=.001*10.**3/(2*5.**2)*physical
    assert np.isclose(left,right,rtol=1e-8,atol=1e-12)
    rows.append(dict(spacing_s=h,basis_count=n,gram_max_abs_difference=float(abs(r2-r6).max()),same_quadratic_physical_roughness=physical,expected=expected,dimensionless_penalty=left))
edges=np.arange(350.,1007.,16.)
shifted=edges.copy();shifted[1:-1]+=8
assert len(edges)-1==41 and len(edges[1:-1])==40
assert shifted[1]-shifted[0]==24 and shifted[-1]-shifted[-2]==8
assert np.all(np.diff(shifted)>0) and shifted[0]==350 and shifted[-1]==1006
out={
 'scope':'Synthetic polynomial/basis algebra and dimensional-contract QA only. Not data-model validation, model selection, or a scientific figure.',
 'A_raw_support_radii_frames':{'M0':4,'M1_gain31_T9':19,'M2_gain31_T5':17,'M3_gain31_T31':30},
 'B_gram_and_scale_checks':rows,
 'C_edge_counts':{'bins':41,'internal_edges':40,'first_shifted_width_nm':24,'last_shifted_width_nm':8,'coverage_nm':[350,1006]},
 'D_phase_sign':'For hypothetical continuous first-order filters, matching phase of x(t) and y(t+H) gives H=delay+[atan(omega*Tg)-atan(omega*Tf)]/omega, tending to delay+Tg-Tf; not a general RMSE optimum or a literal discrete-EMA group-delay identity.'
}
(QA/'M1_delta2_math_checks.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
print(json.dumps(out,indent=2))
