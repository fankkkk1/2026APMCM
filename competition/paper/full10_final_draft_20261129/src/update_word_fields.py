"""Refresh the real TOC and page fields in a separate existing Word process."""
from pathlib import Path
import json,sys
import pythoncom,win32com.client
source=Path(sys.argv[1]).resolve();app=doc=None
pythoncom.CoInitialize()
try:
 app=win32com.client.DispatchEx('Word.Application');app.Visible=False;app.DisplayAlerts=0;app.AutomationSecurity=3
 doc=app.Documents.Open(str(source),ConfirmConversions=False,ReadOnly=False,AddToRecentFiles=False)
 doc.Fields.Update()
 for toc in doc.TablesOfContents:toc.Update()
 doc.Repaginate()
 for section in doc.Sections:
  for header in section.Headers:
   if header.Exists:header.Range.Fields.Update()
  for footer in section.Footers:
   if footer.Exists:footer.Range.Fields.Update()
 doc.Repaginate()
 for toc in doc.TablesOfContents:toc.UpdatePageNumbers()
 for key in ['Author','Last Author','Comments','Keywords']:
  try:doc.BuiltInDocumentProperties(key).Value=''
  except Exception:pass
 doc.Save()
 print(json.dumps(dict(pages=doc.ComputeStatistics(2),tables_of_contents=doc.TablesOfContents.Count,word_version=app.Version)))
finally:
 if doc is not None:doc.Close(False)
 if app is not None:app.Quit()
 pythoncom.CoUninitialize()
