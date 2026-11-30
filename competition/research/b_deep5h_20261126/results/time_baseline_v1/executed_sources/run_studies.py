"""Execute predeclared independent study batches, preserving every command/log."""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
from common import ROOT,STAGE,save,digest

JOBS={
 "predictions":[
  ["q3_nested.py","residual","--output","residual_v1","--horizons","0","20","60"],
  ["q3_nested.py","gating","--output","gating_v1","--horizons","0","20","60"],
  ["q3_ablation.py","fixed","--output","ablation_v1"],
  ["q3_ablation.py","nested","--output","feature_selection_v1","--horizons","0","20","60"],
  ["q3_ablation.py","domains","--output","domains_v1"],
 ],
 "signals":[
  ["q2_diagnostics.py","structural","--output","structural_v1"],
  ["q2_diagnostics.py","events","--output","events_v1"],
  ["q2_diagnostics.py","oxygen","--output","oxygen_sensitivity_v1"],
  ["q1_stress.py","injection","--output","injection_v1"],
  ["q1_stress.py","blocks","--output","spectral_blocks_v1"],
 ],
}


def main(batch):
    for gate in ["M1","P1"]:
        receipt=json.loads((STAGE/f"qa/{gate}.json").read_text(encoding="utf8"))
        if receipt["status"]!="PASS":raise RuntimeError(gate+" not passed")
    ledger=[]
    for job in JOBS[batch]:
        script=STAGE/"src"/job[0]
        label=job[job.index("--output")+1]
        path=STAGE/"logs"/(label+".log")
        if path.exists():raise FileExistsError(path)
        command=[sys.executable,"-B","-X","utf8",str(script),*job[1:]]
        started=datetime.now(timezone.utc).isoformat();clock=time.perf_counter()
        print(dict(event="start",batch=batch,label=label,utc=started),flush=True)
        with path.open("w",encoding="utf8") as log:
            result=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        row=dict(command=command,started_utc=started,finished_utc=datetime.now(timezone.utc).isoformat(),
            seconds=time.perf_counter()-clock,returncode=result.returncode,
            source_sha256=digest(script),log=path.relative_to(ROOT).as_posix(),log_sha256=digest(path))
        ledger.append(row);save(STAGE/f"logs/batch_{batch}.json",ledger)
        print(dict(event="finish",batch=batch,label=label,returncode=result.returncode,seconds=row["seconds"]),flush=True)
        if result.returncode:raise RuntimeError("Study failed: "+label)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("batch",choices=JOBS);a=p.parse_args();main(a.batch)
