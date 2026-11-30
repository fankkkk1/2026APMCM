"""Prepare/verify a synthetic Python-MATLAB exchange contract. No figures."""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat, savemat


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(root):
    if root.exists(): raise FileExistsError(root)
    root.mkdir(parents=True)
    origin=int(dt.datetime(2026,11,23,tzinfo=dt.timezone.utc).timestamp())
    values=np.array([[1.,np.nan],[3.,4.],[5.,6.]])
    payload={"values_m":values,"valid_mask":np.isfinite(values),
             "matrix":np.arange(1,7,dtype=np.float64).reshape(3,2),
             "row_vector":np.array([[1.,2.,3.]]),"column_vector":np.array([[1.],[2.],[3.]]),
             "ids_int64":np.array([[2**53],[2**53+1]],dtype=np.int64),
             "labels":np.array([["001"],["002"]],dtype=object),
             "time_unix_s":np.array([[origin],[origin+3600],[origin+7200]],dtype=np.int64)}
    savemat(root/"exchange_input.mat",payload,format="5",do_compression=True,oned_as="column")
    one=np.array([1.,2.,3.])
    savemat(root/"oned_row.mat",{"vector":one},oned_as="row")
    savemat(root/"oned_column.mat",{"vector":one},oned_as="column")
    np.savez_compressed(root/"expected_input.npz",**{k:v for k,v in payload.items() if k!="labels"})
    contract={"not_competition_evidence":True,"axes":{"values_m":["observation","channel"],"matrix":["row","column"]},
              "units":{"values_m":"m","time_unix_s":"s since Unix epoch UTC"},"na_policy":"NaN allowed only where valid_mask is false",
              "ids":"identity values, int64; not continuous measurements or cross-language array indices",
              "timestamps_utc":[dt.datetime.fromtimestamp(int(v),dt.timezone.utc).isoformat() for v in payload["time_unix_s"].ravel()],
              "id_strings":[str(int(v)) for v in payload["ids_int64"].ravel()],"labels":["001","002"],
              "input_sha256":digest(root/"exchange_input.mat"),"python_source_sha256":digest(Path(__file__))}
    (root/"contract.json").write_text(json.dumps(contract,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"prepared":str(root),"input_sha256":contract["input_sha256"]}))


def verify(root):
    output=root/"python_verification.json"
    if output.exists(): raise FileExistsError(output)
    back=loadmat(root/"roundtrip_v7.mat",squeeze_me=False,mat_dtype=True)
    with np.load(root/"expected_input.npz",allow_pickle=False) as expected:
        for name in expected.files:
            a,b=expected[name],back[name]
            if a.shape!=b.shape or a.dtype!=b.dtype or not np.array_equal(a,b,equal_nan=True):
                raise ValueError(f"Changed meaning: {name} expected {a.shape}/{a.dtype}, got {b.shape}/{b.dtype}")
    if [str(x.item()) for x in back["labels"].ravel()] != ["001","002"]:
        raise ValueError("Leading zeros lost")
    row=loadmat(root/"oned_row.mat",squeeze_me=False)["vector"]
    col=loadmat(root/"oned_column.mat",squeeze_me=False)["vector"]
    squeezed_row=loadmat(root/"oned_row.mat",squeeze_me=True)["vector"]
    squeezed_col=loadmat(root/"oned_column.mat",squeeze_me=True)["vector"]
    assert row.shape==(1,3) and col.shape==(3,1)
    assert squeezed_row.shape==squeezed_col.shape==(3,)
    try:
        loadmat(root/"roundtrip_v73.mat")
    except NotImplementedError as error:
        v73={"status":"unsupported_by_loadmat_as_expected","exception_type":type(error).__name__}
    else:
        raise AssertionError("Recheck current v7.3 support rather than assuming the documented limitation")
    with (root/"matlab_results.json").open(encoding="utf-8") as f:
        matlab=json.load(f)
    assert matlab["status"]=="PASS"
    base=np.array([[2**53],[2**53+1]],dtype=np.int64)
    exact_unique=int(np.unique(base).size)
    double_unique=int(np.unique(base.astype(np.float64)).size)
    assert exact_unique==2 and double_unique==1
    result={"not_competition_evidence":True,"status":"PASS","roundtrip_arrays":8,
            "source_sha256":digest(Path(__file__)),"input_sha256":digest(root/"exchange_input.mat"),
            "roundtrip_v7_sha256":digest(root/"roundtrip_v7.mat"),"roundtrip_v73_sha256":digest(root/"roundtrip_v73.mat"),
            "vector_shapes":{"row":list(row.shape),"column":list(col.shape),"squeezed":list(squeezed_row.shape)},
            "integer_identity":{"int64_distinct":exact_unique,"after_float64_distinct":double_unique},
            "flatten_order":{"python_C":back["matrix"].ravel(order="C").tolist(),"matlab_colon_matches_python_F":back["matrix"].ravel(order="F").tolist()},
            "v73":v73,"matlab":matlab,"limits":"Only the specified numeric/cell/mask/time contract; no claim that arbitrary MATLAB objects round-trip"}
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["prepare","verify"])
    p.add_argument("--directory",type=Path,required=True)
    args=p.parse_args()
    (prepare if args.stage=="prepare" else verify)(args.directory)


if __name__=="__main__": main()
