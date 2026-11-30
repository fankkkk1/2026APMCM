"""Benchmark only after the saved row-wise cProfile run; no figure creation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import timeit
import tracemalloc

import numpy as np
import psutil

from distance_baseline import nearest_rowwise


def validate(points,centroids):
    if points.ndim!=2 or centroids.ndim!=2 or points.shape[1]!=centroids.shape[1] or len(centroids)==0:
        raise ValueError("Expected points[N,D] and centroids[K,D]")
    if not np.isfinite(points).all() or not np.isfinite(centroids).all(): raise ValueError("Nonfinite input")


def nearest_broadcast(points,centroids):
    validate(points,centroids)
    delta=points[:,None,:]-centroids[None,:,:]
    squared=np.sum(delta*delta,axis=2)
    index=np.argmin(squared,axis=1)
    return index,squared[np.arange(len(points)),index]


def nearest_chunked(points,centroids,batch):
    validate(points,centroids)
    index=np.empty(len(points),dtype=np.int64)
    values=np.empty(len(points))
    for start in range(0,len(points),batch):
        end=min(start+batch,len(points))
        delta=points[start:end,None,:]-centroids[None,:,:]
        squared=np.sum(delta*delta,axis=2)
        local=np.argmin(squared,axis=1)
        index[start:end]=local
        values[start:end]=squared[np.arange(end-start),local]
    return index,values


def worker(args):
    source=args.input_dir/"input.npz"
    reference=args.input_dir/"reference_output.npz"
    with np.load(source,allow_pickle=False) as data:
        points,centroids=data["points"],data["centroids"]
    with np.load(reference,allow_pickle=False) as ref:
        expected_indices,expected_values=ref["indices"],ref["squared_distance"]
    fn=nearest_rowwise if args.worker=="rowwise" else nearest_broadcast if args.worker=="broadcast" else lambda x,c:nearest_chunked(x,c,int(args.worker.split("_")[1]))
    indices,values=fn(points,centroids)
    if indices.shape!=expected_indices.shape or values.shape!=expected_values.shape or not np.isfinite(values).all():
        raise ValueError("Output contract")
    if not np.array_equal(indices,expected_indices) or not np.allclose(values,expected_values,atol=1e-12,rtol=1e-12):
        raise ValueError("Result changed")
    # Independent arithmetic for selected points, not a second call to the baseline.
    for i in [0,1,999,len(points)-1]:
        import math
        ds=[math.fsum((float(a)-float(b))**2 for a,b in zip(points[i],c)) for c in centroids]
        if indices[i]!=min(range(len(ds)),key=ds.__getitem__) or not math.isclose(values[i],ds[indices[i]],rel_tol=1e-12,abs_tol=1e-12):
            raise ValueError("Independent arithmetic check")
    timer=timeit.Timer(lambda:fn(points,centroids))
    timings=timer.repeat(repeat=7,number=1)
    tracemalloc.start()
    traced_before=tracemalloc.get_traced_memory()[0]
    fn(points,centroids)
    current,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    mem=psutil.Process().memory_info()._asdict()
    batch=len(points) if args.worker=="broadcast" else 1 if args.worker=="rowwise" else int(args.worker.split("_")[1])
    batch=min(batch,len(points))
    result={"method":args.worker,"status":"equivalent_on_saved_input","seconds_all":timings,
            "seconds_min":min(timings),"seconds_median":float(np.median(timings)),
            "timeit_gc":"disabled by timeit; same setup for every method","traced_peak_increment_bytes":peak-traced_before,
            "memory_scope":"tracemalloc-tracked allocations for one extra call; not guaranteed total native memory",
            "worker_memory_info":mem,"worker_memory_scope":"absolute process memory, includes imports, input, warmup and checks",
            "largest_delta_array_bytes":batch*len(centroids)*points.shape[1]*8,
            "input_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
            "max_abs_distance_difference":float(np.max(np.abs(values-expected_values))),"indices_equal":True,
            "versions":{"python":platform.python_version(),"numpy":np.__version__,"psutil":psutil.__version__}}
    print(json.dumps(result))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input-dir",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path)
    parser.add_argument("--worker",choices=["rowwise","broadcast","chunk_256","chunk_1024","chunk_8192"])
    args=parser.parse_args()
    if args.worker:
        worker(args)
        return
    if not args.output_dir or args.output_dir.exists(): raise ValueError("Fresh output directory required")
    args.output_dir.mkdir(parents=True)
    if not (args.input_dir/"baseline.prof").exists(): raise ValueError("Profile baseline first")
    records=[]
    for method in ["rowwise","broadcast","chunk_256","chunk_1024","chunk_8192"]:
        command=[sys.executable,str(Path(__file__).resolve()),"--input-dir",str(args.input_dir.resolve()),"--worker",method]
        run=subprocess.run(command,capture_output=True,text=True,check=False,timeout=300)
        (args.output_dir/f"{method}.stderr.txt").write_text(run.stderr,encoding="utf-8")
        if run.returncode!=0: raise RuntimeError(f"{method}: {run.stderr}")
        result=json.loads(run.stdout)
        records.append(result)
        (args.output_dir/f"{method}.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    result={"not_competition_evidence":True,"design":"one fixed synthetic input; isolated workers, same arithmetic and timeit settings",
            "status":"completed","script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "baseline_script_sha256":hashlib.sha256((Path(__file__).parent/"distance_baseline.py").read_bytes()).hexdigest(),
            "methods":records,"limitations":["local timings are descriptive, not universal speedups","tracemalloc is scoped, worker peak is not incremental operator memory","input scale and hardware matter"]}
    # Algebraically equivalent dot-product distance formula can lose accuracy at large common offsets.
    x,c=np.array([[1e8+1.0]]),np.array([[1e8],[1e8+2.0]])
    direct=((x[:,None,:]-c[None,:,:])**2).sum(axis=2)
    expanded=(x*x).sum(axis=1)[:,None]+(c*c).sum(axis=1)[None,:]-2*x@c.T
    result["large_offset_arithmetic_example"]={"direct_squared_distances":direct.tolist(),"expanded_squared_distances":expanded.tolist(),
                                              "equal":bool(np.array_equal(direct,expanded)),"limit":"single constructed input; expanded formula was not accepted as a general replacement"}
    (args.output_dir/"results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    for r in records:
        print(json.dumps({k:r[k] for k in ["method","seconds_min","seconds_median","traced_peak_increment_bytes","largest_delta_array_bytes"]}))
    print(json.dumps(result["large_offset_arithmetic_example"]))


if __name__=="__main__": main()
