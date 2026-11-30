"""Read the user-supplied replacement XLSB, preserve it, and compare every field.
No recalculation, macro execution, link update, or input saving is permitted.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil
import numpy as np
import win32com.client,pythoncom

ROOT=next(p for p in Path(__file__).resolve().parents if (p/"competition/config.json").is_file())
SOURCE=ROOT/"competition/data/raw/B_2026_updated_20261126/Attachment 1. Heat No. 6B03205.xlsb"
RAW=ROOT/"competition/paper/full10_first_draft_20261127/input_replay/raw"
OUT=ROOT/"competition/paper/full10_first_draft_20261127/input_replay/derived"
LOG=ROOT/"competition/paper/full10_first_draft_20261127/input_replay/log"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def main():
 RAW.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True);LOG.mkdir(parents=True,exist_ok=True)
 snapshot=RAW/'Attachment 1. Heat No. 6B03205.xlsb'
 if snapshot.exists():
  if sha(snapshot)!=sha(SOURCE):raise FileExistsError('The captured replacement input changed; create a new data version')
 else:shutil.copy2(SOURCE,snapshot)
 before=sha(SOURCE);pythoncom.CoInitialize();app=book=dummy=None
 try:
  app=win32com.client.DispatchEx('Excel.Application');app.Visible=False;app.DisplayAlerts=False;app.AskToUpdateLinks=False;app.AutomationSecurity=3
  dummy=app.Workbooks.Add();app.Calculation=-4135;app.CalculateBeforeSave=False
  book=app.Workbooks.Open(str(snapshot),UpdateLinks=0,ReadOnly=True)
  if book.Worksheets.Count!=1:raise ValueError('Unexpected number of worksheets')
  sheet=book.Worksheets(1);used=sheet.UsedRange;nr,nc=used.Rows.Count,used.Columns.Count
  if used.Row!=1 or used.Column!=1 or nc!=2051:raise ValueError(f'Unexpected used range {nr}x{nc}')
  header=list(sheet.Range(sheet.Cells(1,1),sheet.Cells(1,nc)).Value2[0]);wave=np.asarray(header[1:-3],dtype=float)
  a=np.empty((nr-1,nc),dtype=float)
  for first in range(2,nr+1,128):
   last=min(first+127,nr);a[first-2:last-1]=np.asarray(sheet.Range(sheet.Cells(first,1),sheet.Cells(last,nc)).Value2,dtype=float)
  name=str(sheet.Name);excel_version=str(app.Version)
 finally:
  if book is not None:book.Close(False)
  if dummy is not None:dummy.Close(False)
  if app is not None:app.Quit()
  pythoncom.CoUninitialize()
 if before!=sha(SOURCE) or before!=sha(snapshot):raise AssertionError('Source input changed')
 if not np.isfinite(a).all() or not np.isfinite(wave).all():raise ValueError('Nonfinite data')
 if np.any(a[:,1:]<0) or np.any(np.diff(wave)<=0):raise ValueError('Negative data or unordered wavelengths')
 if name!='6B03205' or not np.array_equal(a[:,0],np.arange(1,len(a)+1)):raise ValueError('Heat/sequence mismatch')
 arrays=dict(sequence=a[:,0],time_s=(a[:,0]-1)*.5,wavelength_nm=wave,intensity=a[:,1:-3],oxygen_m3=a[:,-3],co2_m3_s=a[:,-2],co_m3_s=a[:,-1])
 oldpath=ROOT/'competition/data/derived/B_2026/heat_6B03205.npz';diff={}
 with np.load(oldpath) as old:
  for key,v in arrays.items():
   same=old[key].shape==v.shape
   diff[key]=dict(old_shape=list(old[key].shape),new_shape=list(v.shape),same_shape=same,
    changed_elements=int(np.sum(old[key]!=v)) if same else None,max_abs_difference=float(np.max(np.abs(old[key]-v))) if same else None)
 p=OUT/'heat_6B03205.npz';np.savez_compressed(p,**arrays)
 idx=json.loads((ROOT/'competition/data/derived/B_2026/index.json').read_text(encoding='utf8'))
 for item in idx:
  if item['heat']=='6B03205':item.update(path=p.relative_to(ROOT).as_posix(),sha256=sha(p))
 save(OUT/'index.json',idx)
 stats={}
 for key in ['oxygen_m3','co2_m3_s','co_m3_s']:
  v=arrays[key];nz=np.flatnonzero(v!=0)
  stats[key]=dict(min=float(v.min()),max=float(v.max()),nonzero=int(np.count_nonzero(v)),unique=int(len(np.unique(v))),first10=v[:10].tolist(),last10=v[-10:].tolist(),first_nonzero_time_s=float(arrays['time_s'][nz[0]]) if len(nz) else None)
 result=dict(status='PASS',captured_at=datetime.now(timezone.utc).isoformat(),raw_source=str(SOURCE),raw_snapshot=snapshot.relative_to(ROOT).as_posix(),raw_sha256=before,
  script_sha256=sha(__file__),excel_version=excel_version,heat=name,rows=len(a),channels=len(wave),time_end_s=float(arrays['time_s'][-1]),header_first=header[0],header_last3=header[-3:],
  differences_from_prior=diff,statistics=stats,new_heat_npz=p.relative_to(ROOT).as_posix(),new_heat_npz_sha256=sha(p),index_path=(OUT/'index.json').relative_to(ROOT).as_posix(),all10_gas_labels_available=bool(np.any(arrays['co2_m3_s']) and np.any(arrays['co_m3_s'])))
 save(LOG/'input_update_audit.json',result);print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
