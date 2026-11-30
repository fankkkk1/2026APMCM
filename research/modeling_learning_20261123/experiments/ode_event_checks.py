"""A known-trajectory example separating output density from event detection."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp


def event(t,y):
    return np.sin(2*np.pi*y[0])  # dimensionless phase; period in state is1m.


def main():
    p=argparse.ArgumentParser();p.add_argument("--output-file",type=Path,required=True);args=p.parse_args()
    if args.output_file.exists():raise FileExistsError(args.output_file)
    expected=np.arange(.5,3.01,.5)
    definitions=[("coarse",3.,1e-6,1e-9,None),("coarse_tight_tolerance",3.,1e-12,1e-14,None),
                 ("coarse_dense_output",3.,1e-12,1e-14,np.linspace(.1,3.1,1001)),
                 ("step_limited",.1,1e-12,1e-14,None)]
    rows=[]
    for name,step,rtol,atol,requested in definitions:
        sol=solve_ivp(lambda t,y:np.ones_like(y),(.1,3.1),[.1],method="RK45",events=event,
                      first_step=step,max_step=step,rtol=rtol,atol=atol,t_eval=requested)
        if not sol.success:raise RuntimeError(f"{name}: {sol.message}")
        if sol.y.shape!=(1,len(sol.t)) or not np.isfinite(sol.y).all():raise ValueError("Output contract")
        roots=sol.t_events[0]
        rows.append({"case":name,"success":bool(sol.success),"status":int(sol.status),"message":sol.message,
                     "first_step_s":step,"max_step_s":step,"rtol":rtol,"atol_m":atol,
                     "requested_output_count":None if requested is None else len(requested),
                     "returned_output_count":len(sol.t),"nfev":sol.nfev,
                     "max_trajectory_error_m":float(np.max(np.abs(sol.y[0]-sol.t))),
                     "event_times_s":roots.tolist(),"event_count":len(roots),
                     "returned_mesh_scope":"accepted mesh when t_eval=None; requested interpolation grid otherwise"})
    assert all(r["max_trajectory_error_m"]<1e-12 for r in rows)
    assert all(r["event_count"]<len(expected) for r in rows[:3])
    assert len(rows[-1]["event_times_s"])==6
    np.testing.assert_allclose(rows[-1]["event_times_s"],expected,atol=1e-10,rtol=0)
    result={"not_competition_evidence":True,"status":"PASS","script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "model":"dy/dt=1m/s,y(0.1s)=0.1m; event=sin(2*pi*y/1m)","exact_trajectory":"y(t)=t numerically in chosen units",
            "expected_event_times_s":expected.tolist(),"cases":rows,
            "limits":"This known-frequency example; max_step0.1s is not a universal event-detection setting"}
    args.output_file.parent.mkdir(parents=True,exist_ok=True)
    args.output_file.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))


if __name__=="__main__":main()
