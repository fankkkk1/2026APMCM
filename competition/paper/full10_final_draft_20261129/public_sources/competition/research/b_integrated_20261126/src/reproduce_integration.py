"""Recreate the bounded integration computation in a new named directory."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--name',required=True);a=p.parse_args()
    if not a.name.replace('_','').isalnum():raise ValueError('Simple new name required')
    source=Path(__file__).resolve().parent
    for script,args in [('integrated_q3.py',['full','--output',a.name]),
                        ('summarize_integration.py',['--run',a.name,'--output',a.name+'_summary'])]:
        subprocess.run([sys.executable,'-B','-X','utf8',str(source/script),*args],cwd=ROOT,check=True)
