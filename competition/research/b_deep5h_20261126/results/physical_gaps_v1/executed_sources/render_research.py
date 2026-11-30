"""Mechanically adapt the already validated parent Pandoc/XeLaTeX renderer.

The exact adapted driver and substitutions are retained in research logs.
"""
import argparse
import json
import subprocess
import sys
from common import ROOT,STAGE,save,digest


def main(source,stem,version):
    original=ROOT/"competition/src/b/full10/render_report.py"
    text=original.read_text(encoding="utf8")
    replacements=[
      ("from refinement_common import ROOT,LOG,save,digest",
       "from common import ROOT as PARENT_ROOT,STAGE,save,digest\nROOT=STAGE\nLOG=STAGE/'logs'"),
      ("PANDOC=ROOT/", "PANDOC=PARENT_ROOT/"),
      ("OUT=ROOT/'competition/results/b_full10_20261126'", "OUT=STAGE/'results/reports'"),
      ("[('题目分析报告.md','B_full10_detailed_solution'),('术语表格.md','B_full10_notation')]",repr([(source,stem)])),
      ("if name=='题目分析报告.md':", "if True:"),
      ("'fontsize=10pt'", "'fontsize=11pt'"),
    ]
    checks=[]
    for old,new in replacements:
        count=text.count(old)
        if count!=1:raise ValueError("Renderer source changed: "+repr((old,count)))
        text=text.replace(old,new)
        checks.append(dict(old=old,new=new,count=count))
    driver=STAGE/f"logs/render_driver_{version}.py"
    # Driver loads common from the separately preserved research source directory.
    text="import sys\nsys.path.insert(0,"+repr(str(STAGE/'src'))+")\n"+text
    driver.write_text(text,encoding="utf8")
    (STAGE/"results/reports").mkdir(exist_ok=True)
    result=subprocess.run([sys.executable,"-B","-X","utf8",str(driver),"--version",version],cwd=ROOT,
                          capture_output=True,text=True,encoding="utf8",errors="replace")
    (STAGE/f"logs/render_command_{version}.log").write_text(result.stdout+result.stderr,encoding="utf8")
    save(STAGE/f"logs/render_adaptation_{version}.json",dict(
        original=str(original.relative_to(ROOT)),original_sha256=digest(original),
        driver=str(driver.relative_to(ROOT)),driver_sha256=digest(driver),replacements=checks,
        returncode=result.returncode,stdout=result.stdout,stderr=result.stderr))
    print(result.stdout,flush=True)
    if result.returncode:raise RuntimeError(result.stderr)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--stem",required=True)
    p.add_argument("--version",required=True);a=p.parse_args();main(a.source,a.stem,a.version)
