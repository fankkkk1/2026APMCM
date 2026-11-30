"""Compare captured raw XLSB cells to the exact NPZ model inputs, read-only.

No source workbook save, link update, recalculation or macro execution occurs.
The original parser is preserved; this audit independently compares all cells.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pythoncom
import win32com.client

HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[2]
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    a=argparse.ArgumentParser();a.add_argument('--mode',choices=['minimal','full'],required=True)
    a.add_argument('--output',type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.relative_to(HERE.resolve());out.mkdir(parents=True,exist_ok=False)
    audit=read(ROOT/'competition/logs/repro/b_preparation_20261126/data_audit.json')
    update=read(ROOT/'competition/logs/repro/b_full10_20261126/input_update_audit.json')
    index=read(ROOT/'competition/data/derived/B_2026_updated_20261126/index.json')
    items=index[:1] if args.mode=='minimal' else index;rows=[];started=time.perf_counter()
    app=book=dummy=None;pythoncom.CoInitialize()
    try:
        app=win32com.client.DispatchEx('Excel.Application');app.Visible=False;app.DisplayAlerts=False
        app.AskToUpdateLinks=False;app.AutomationSecurity=3
        dummy=app.Workbooks.Add();app.Calculation=-4135;app.CalculateBeforeSave=False
        for item in items:
            previous=next(h for h in audit['heats'] if h['heat']==item['heat'])
            path=ROOT/(update['raw_snapshot'] if item['attachment']==1 else previous['source'])
            expected=update['raw_sha256'] if item['attachment']==1 else previous['source_sha256']
            before=sha(path);assert before==expected
            cached=ROOT/item['path'];assert sha(cached)==item['sha256']
            with np.load(cached) as z:data={k:z[k] for k in z.files}
            book=app.Workbooks.Open(str(path),UpdateLinks=0,ReadOnly=True)
            try:
                assert book.Worksheets.Count==1
                sheet=book.Worksheets(1);used=sheet.UsedRange;nr,nc=used.Rows.Count,used.Columns.Count
                assert used.Row==1 and used.Column==1 and nc==2051
                assert str(sheet.Name)==item['heat'] and nr-1==len(data['time_s'])
                header=sheet.Range(sheet.Cells(1,1),sheet.Cells(1,nc)).Value2[0]
                np.testing.assert_array_equal(np.asarray(header[1:-3],float),data['wavelength_nm'])
                checked=0
                for first in range(2,nr+1,96):
                    last=min(first+95,nr);block=np.asarray(sheet.Range(sheet.Cells(first,1),sheet.Cells(last,nc)).Value2,dtype=float)
                    start=first-2;stop=last-1
                    expected_block=np.column_stack([data['sequence'][start:stop],data['intensity'][start:stop],
                        data['oxygen_m3'][start:stop],data['co2_m3_s'][start:stop],data['co_m3_s'][start:stop]])
                    np.testing.assert_array_equal(block,expected_block)
                    checked+=block.size
                np.testing.assert_array_equal((data['sequence']-1)*.5,data['time_s'])
                rows.append(dict(heat=item['heat'],attachment=item['attachment'],raw_path=path.relative_to(ROOT).as_posix(),
                    raw_sha256=before,npz_path=item['path'],npz_sha256=item['sha256'],all_numeric_cells_equal=True,
                    numeric_cells_checked=checked,spectral_channels=len(data['wavelength_nm']),frames=len(data['time_s'])))
            finally:
                book.Close(SaveChanges=False);book=None
            assert sha(path)==before
            print('Raw cells exact',item['heat'],checked,'elapsed',round(time.perf_counter()-started,1),flush=True)
    finally:
        if book is not None:book.Close(SaveChanges=False)
        if dummy is not None:dummy.Close(SaveChanges=False)
        if app is not None:app.Quit()
        pythoncom.CoUninitialize()
    report=dict(status='PASS',mode=args.mode,reader='Private existing Excel instance; read-only; macros/links/recalculation disabled',
        source_workbooks_unchanged=True,heats=rows,total_numeric_cells_checked=sum(x['numeric_cells_checked'] for x in rows),
        script_sha256=sha(__file__),elapsed_s=time.perf_counter()-started,scope='Input fidelity audit, not model validation.')
    (out/'run.json').write_text(json.dumps(report,indent=2),encoding='utf8');print('Raw workbook audit PASS',flush=True)

if __name__=='__main__':main()
