"""Replay accepted held-block validation in isolated final-version directories.

The retained numerical functions are called without their historical writers.
This checks reported validation evidence; it does not add new independent data.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'competition/research/b_deep5h_20261126/src'))
sys.path.insert(0,str(ROOT/'competition/src/b/full10'))

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    a=argparse.ArgumentParser();a.add_argument('--task',choices=['spectral_blocks','counter_gaps'],required=True)
    a.add_argument('--mode',choices=['minimal','full'],required=True);a.add_argument('--output',type=Path,required=True)
    args=a.parse_args();out=args.output.resolve();out.relative_to(HERE.resolve());out.mkdir(parents=True,exist_ok=False)
    source=ROOT/('competition/research/b_deep5h_20261126/src/q1_lowrank.py' if args.task=='spectral_blocks'
        else 'competition/src/b/full10/refinement_counter.py')
    spec=importlib.util.spec_from_file_location('final_'+args.task,source);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    before=sha(source);started=time.perf_counter()
    with threadpool_limits(limits=2):
        if args.task=='spectral_blocks':
            module.minimal(out) if args.mode=='minimal' else module.evaluate(out,pilot=False)
        else:
            module.smoke() if args.mode=='minimal' else module.evaluate(out)
    assert sha(source)==before
    receipt=dict(status='PASS',task=args.task,mode=args.mode,elapsed_s=time.perf_counter()-started,
        numerical_source=source.relative_to(ROOT).as_posix(),numerical_source_sha256=before,
        entry_sha256=sha(__file__),output=out.relative_to(ROOT).as_posix(),
        scope='Reproduction of original hidden-block validation; no parameter changes or independent observations.')
    (out/'final_replay_receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print(json.dumps(receipt),flush=True)

if __name__=='__main__':main()
