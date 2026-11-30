"""Native Word/OMML manuscript and lossless MATLAB-image PDF export."""
import json
import subprocess
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[2]


def main():
    assert json.loads((HERE/'qa/P2.json').read_text(encoding='utf8'))['status']=='PASS'
    docx=HERE/'Bapmcm26308942.docx';pdf=HERE/'Bapmcm26308942.pdf';src=HERE/'src'
    commands=[
        [src/'paper_content.py','--name',docx.name],
        [src/'update_word_fields.py',docx],
        [src/'anonymize_docx.py',docx],
        [src/'export_docx_high_quality.py',docx,HERE/'Bapmcm26308942_word_export.pdf'],
        [src/'preserve_pdf_figure_pixels.py',HERE/'Bapmcm26308942_word_export.pdf',pdf,HERE/'Bapmcm26308942_structure.json'],
        [src/'validate_manuscript.py',docx,pdf],
        [Path('C:/Users/DELL/.codex/skills/math-modeling/tools/docx/scripts/office/validate.py'),docx]]
    records=[]
    for n,args in enumerate(commands,1):
        cmd=[sys.executable,'-B','-u',*map(str,args)]
        r=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace')
        (HERE/'logs'/f'export_step_{n}.log').write_text(r.stdout,encoding='utf8')
        records.append(dict(command=cmd,returncode=r.returncode))
        (HERE/'evidence/export_commands.json').write_text(json.dumps(records,indent=2),encoding='utf8')
        print('stage',n,args[0].name,'exit',r.returncode,r.stdout[-1800:],flush=True)
        if r.returncode:raise SystemExit(r.returncode)


if __name__=='__main__':main()
