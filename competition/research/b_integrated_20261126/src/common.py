"""Paths and evidence I/O for the isolated integrated solution; no fitting."""
import hashlib
import json
from pathlib import Path
import numpy as np

STAGE=Path(__file__).resolve().parents[1]
ROOT=STAGE.parents[2]


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def save(path,value):
    def encode(x):
        if isinstance(x,np.ndarray):return x.tolist()
        if isinstance(x,np.generic):return x.item()
        if isinstance(x,Path):return str(x)
        raise TypeError(type(x).__name__)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False,default=encode),encoding='utf8')
