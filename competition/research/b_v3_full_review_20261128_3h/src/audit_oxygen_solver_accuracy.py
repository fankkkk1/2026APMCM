"""Independent bounded numerical refinement of the saved Q2 objective.

This is a solver-accuracy diagnostic, not a replacement oxygen model or a
measurement of physical flow error. Published parameters and files are inputs.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import time

import numpy as np
import pandas as pd
from scipy.interpolate import BSpline
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
BASE = ROOT / 'competition/logs/repro/b_full10_20261126/oxygen_replay_v1'
OUT = HERE / 'checks/oxygen_independent_solver.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    started = time.perf_counter()
    diagnostics = pd.read_csv(BASE / 'diagnostics.csv')
    index = json.loads((ROOT / 'competition/data/derived/B_2026_updated_20261126/index.json').read_text(encoding='utf8'))
    results = []
    for entry in index:
        source = BASE / ('oxygen_spline_' + entry['heat'] + '.npz')
        before = sha(source)
        with np.load(ROOT / entry['path']) as z:
            t, c = z['time_s'], z['oxygen_m3']
        with np.load(source) as z:
            knots, coef, degree = z['knots'], z['coefficients'], int(z['degree'])
        pars = diagnostics.loc[diagnostics.heat == entry['heat']].iloc[0]
        scale = max(.01, float(np.median(np.diff(c)[np.diff(c) > 0])))
        qscale = scale / .5
        beta = coef / qscale
        basis = BSpline(knots, np.eye(len(beta)), degree, axis=0, extrapolate=False)
        primitive = basis.antiderivative()
        a = (primitive(t) - primitive(t[0])) / .5
        y = (c - c[0]) / scale
        d = np.diff(np.eye(len(beta)), n=2, axis=0)
        penalty = float(pars.penalty)
        delta = 1.345

        def objective(b):
            r, v = a @ b - y, d @ b
            rho = np.where(abs(r) <= delta, .5*r*r, delta*(abs(r)-.5*delta))
            f = float(rho.mean() + .5*penalty*np.mean(v*v))
            g = a.T @ np.clip(r, -delta, delta) / len(t) + penalty*(d.T @ v)/len(d)
            return f, g

        old, grad = objective(beta)
        direction = np.linspace(-1., 1., len(beta)); direction /= np.linalg.norm(direction)
        eps = 1e-5
        numeric = (objective(beta+eps*direction)[0] - objective(beta-eps*direction)[0])/(2*eps)
        derivative_error = abs(numeric - grad @ direction)
        checkpoint = time.perf_counter()

        def callback(_):
            if time.perf_counter() - checkpoint > 45.:
                raise StopIteration

        fitted = minimize(objective, beta, method='L-BFGS-B', jac=True,
                          bounds=[(0., None)]*len(beta), callback=callback,
                          options=dict(maxiter=4000, maxfun=8000, ftol=1e-14,
                                       gtol=1e-9, maxls=40))
        new, grad_new = objective(fitted.x)
        projected = np.where(fitted.x > 1e-8, grad_new, np.minimum(grad_new, 0.))
        cc_old = c[0] + scale*(a @ beta)
        cc_new = c[0] + scale*(a @ fitted.x)
        dense = np.linspace(t[0], t[-1], 10*len(t))
        q_change = qscale*(basis(dense) @ (fitted.x-beta))
        assert sha(source) == before
        result = dict(heat=entry['heat'], source=str(source.relative_to(ROOT)),
                      source_sha256=before, independent_solver='scipy L-BFGS-B',
                      solver_success=bool(fitted.success), solver_status=int(fitted.status),
                      solver_message=str(fitted.message), iterations=int(fitted.nit),
                      function_evaluations=int(fitted.nfev), elapsed_s=time.perf_counter()-checkpoint,
                      directional_derivative_absolute_error=float(derivative_error),
                      original_objective=old, diagnostic_objective=new,
                      objective_decrease=old-new,
                      maximum_counter_curve_change_m3=float(np.max(abs(cc_new-cc_old))),
                      maximum_dense_flow_change_m3_s=float(np.max(abs(q_change))),
                      original_counter_fit_RMSE_m3=float(np.sqrt(np.mean((cc_old-c)**2))),
                      diagnostic_counter_fit_RMSE_m3=float(np.sqrt(np.mean((cc_new-c)**2))),
                      projected_gradient_max=float(np.max(abs(projected))),
                      minimum_diagnostic_coefficient=float(fitted.x.min()))
        results.append(result)
        record = dict(status='IN_PROGRESS' if len(results)<len(index) else 'COMPLETE_DIAGNOSTIC',
                      created_utc=datetime.now(timezone.utc).isoformat(), rows=results,
                      source_sha256=sha(__file__), elapsed_s=time.perf_counter()-started,
                      scientific_boundary='No delivered curve, parameter, prediction or manuscript was changed. This checks numerical sensitivity of the fixed finite-basis objective; it does not establish physical flow accuracy or exact global optimality.')
        OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf8')
        print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    with threadpool_limits(limits=2):
        main()
