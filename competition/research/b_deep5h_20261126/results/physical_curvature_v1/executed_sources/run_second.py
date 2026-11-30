"""Run the bound ABC experiments with explicit failures; no silent retries."""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime,timezone
from common import ROOT,STAGE,save,digest

JOBS={
 "representations":[
  ["q3_representation.py","evaluate","--output","representation_v1"],
  ["q3_representation.py","jitter","--output","wavelength_jitter_v1"],
 ],
 "signals":[
  ["q1_gain.py","compare","--output","gain_compare_v1"],
  ["q1_gain.py","natural","--output","gain_natural_v1"],
  ["q2_curvature.py","sensitivity","--output","physical_curvature_v1"],
  ["q2_curvature.py","gaps","--output","physical_gaps_v1"],
 ],
}


def main(batch):
    for gate in ["M1_delta2","P1_delta2"]:
        r=json.loads((STAGE/f"qa/{gate}.json").read_text(encoding="utf8"))
        if r["status"]!="PASS":raise RuntimeError(gate+" did not pass")
        for row in r.get("source_snapshots",[]):
            if digest(ROOT/row["path"])!=row["sha256"]:raise ValueError("Bound source drift: "+row["path"])
    records=[];failed=[]
    for job in JOBS[batch]:
        label=job[job.index("--output")+1];script=STAGE/"src"/job[0]
        command=[sys.executable,"-B","-X","utf8",str(script),*job[1:]]
        logpath=STAGE/"logs"/(label+".log")
        if logpath.exists():raise FileExistsError(logpath)
        clock=time.perf_counter();stamp=datetime.now(timezone.utc).isoformat()
        print(dict(event="start",batch=batch,label=label,utc=stamp),flush=True)
        with logpath.open("w",encoding="utf8") as log:
            result=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        row=dict(label=label,command=command,started_utc=stamp,finished_utc=datetime.now(timezone.utc).isoformat(),
            returncode=result.returncode,seconds=time.perf_counter()-clock,
            source_sha256=digest(script),log_path=str(logpath.relative_to(ROOT)),log_sha256=digest(logpath))
        records.append(row);save(STAGE/f"logs/second_batch_{batch}.json",records)
        print(dict(event="finish",**row),flush=True)
        if result.returncode:failed.append(label)
    if failed:raise RuntimeError("Unresolved failed studies, logs retained: "+repr(failed))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("batch",choices=JOBS);a=p.parse_args();main(a.batch)
