"""Archive selected sources for inference, simulation and assessment learning."""
import json
from pathlib import Path
from collect_primary_sources import fetch

ROOT=Path(__file__).resolve().parent
SOURCES=[
 ("F01","simulation","Morris White Crowther simulation study methodology","https://pmc.ncbi.nlm.nih.gov/articles/PMC6492164/"),
 ("F02","forecasting","FPP3 transformations and bias adjustment","https://otexts.com/fpp3/transformations.html"),
 ("F03","forecasting","FPP3 regression prediction intervals","https://otexts.com/fpp3/regression.html"),
 ("G01","dimension_reduction","scikit-learn PCA API","https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.PCA.html"),
 ("G02","decision","pymcdm TOPSIS method API","https://pymcdm.readthedocs.io/en/master/pymcdm.methods.html"),
]


def main():
 records=[]
 for s in SOURCES:
  if list((ROOT/"sources").glob(s[0]+".*")): raise FileExistsError(s[0])
  r=fetch(s); records.append(r)
  print(json.dumps({k:r.get(k) for k in ["id","status","bytes","text_characters","error"]},ensure_ascii=False),flush=True)
 (ROOT/"block2_source_manifest.json").write_text(json.dumps({"sources":records},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__": main()
