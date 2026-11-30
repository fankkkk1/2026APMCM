"""Native Word/OMML manuscript with original MATLAB PDF Forms and PNGs."""
import json
import hashlib
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[2]


def main(resume_from=1):
    sys.stdout.reconfigure(encoding='utf8',errors='replace')
    sys.stderr.reconfigure(encoding='utf8',errors='replace')
    gate=json.loads((HERE/'qa/P2.json').read_text(encoding='utf8'))
    assert gate['status']=='PASS' and gate['authoritative_sha256']
    for relative,expected in gate['authoritative_sha256'].items():
        assert hashlib.sha256((HERE/relative).read_bytes()).hexdigest()==expected,relative
    docx=HERE/'Bapmcm26308942.docx';pdf=HERE/'Bapmcm26308942.pdf';src=HERE/'src'
    commands=[
        [src/'paper_content.py','--name',docx.name],
        [src/'update_word_fields.py',docx],
        [src/'anonymize_docx.py',docx],
        [src/'export_docx_high_quality.py',docx,HERE/'Bapmcm26308942_word_export.pdf'],
        [src/'embed_matlab_figures.py',HERE/'Bapmcm26308942_word_export.pdf',pdf,HERE/'Bapmcm26308942_structure.json'],
        [src/'validate_manuscript.py',docx,pdf],
        [Path('C:/Users/DELL/.codex/skills/math-modeling/tools/docx/scripts/office/validate.py'),docx]]
    records=[] if resume_from==1 else json.loads((HERE/'evidence/export_commands.json').read_text(encoding='utf8'))[:resume_from-1]
    assert len(records)==resume_from-1 and all(r['returncode']==0 for r in records)
    for n,args in enumerate(commands,1):
        if n<resume_from:continue
        cmd=[sys.executable,'-B','-u',*map(str,args)]
        r=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace',
            env={**os.environ,'PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'})
        (HERE/'logs'/f'export_step_{n}.log').write_text(r.stdout,encoding='utf8')
        records.append(dict(command=cmd,returncode=r.returncode))
        (HERE/'evidence/export_commands.json').write_text(json.dumps(records,indent=2),encoding='utf8')
        print('stage',n,args[0].name,'exit',r.returncode,r.stdout[-1800:],flush=True)
        if r.returncode:raise SystemExit(r.returncode)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--resume-from',type=int,choices=range(1,8),default=1)
    main(a.parse_args().resume_from)
