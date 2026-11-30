"""Readable baseline for profiling a synthetic nearest-centroid calculation."""
import argparse
import cProfile
import hashlib
import io
import json
from pathlib import Path
import pstats

import numpy as np


def nearest_rowwise(points,centroids):
    if points.ndim!=2 or centroids.ndim!=2 or points.shape[1]!=centroids.shape[1] or len(centroids)==0:
        raise ValueError("Expected points[N,D] and nonempty centroids[K,D]")
    if not np.isfinite(points).all() or not np.isfinite(centroids).all():
        raise ValueError("Nonfinite input")
    indices=np.empty(len(points),dtype=np.int64)
    distances=np.empty(len(points))
    for i,point in enumerate(points):
        delta=centroids-point
        squared=np.sum(delta*delta,axis=1)
        j=int(np.argmin(squared))
        indices[i]=j
        distances[i]=squared[j]
    return indices,distances


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args()
    if args.output_dir.exists(): raise FileExistsError(args.output_dir)
    args.output_dir.mkdir(parents=True)
    rng=np.random.default_rng(20261123)
    points,centroids=rng.normal(size=(20000,12)),rng.normal(size=(30,12))
    data=args.output_dir/"input.npz"
    np.savez_compressed(data,points=points,centroids=centroids)
    profile=cProfile.Profile()
    indices,distances=profile.runcall(nearest_rowwise,points,centroids)
    profile.dump_stats(str(args.output_dir/"baseline.prof"))
    stream=io.StringIO()
    pstats.Stats(profile,stream=stream).strip_dirs().sort_stats("cumulative").print_stats(15)
    (args.output_dir/"baseline_profile.txt").write_text(stream.getvalue(),encoding="utf-8")
    np.savez_compressed(args.output_dir/"reference_output.npz",indices=indices,squared_distance=distances)
    result={"not_competition_evidence":True,"operation":"nearest synthetic centroid under squared Euclidean distance",
            "shape":{"points":list(points.shape),"centroids":list(centroids.shape)},"units":"dimensionless synthetic coordinates",
            "seed":20261123,"numpy_version":np.__version__,"input_sha256":hashlib.sha256(data.read_bytes()).hexdigest(),
            "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "profile_purpose":"find hot functions; profile duration is not a Python-vs-native benchmark"}
    (args.output_dir/"profile_record.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(stream.getvalue())


if __name__=="__main__": main()
