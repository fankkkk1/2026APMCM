"""Remove inherited/template and Word-profile metadata after the final save."""
import argparse
import hashlib
import io
import json
import os
import zipfile
from datetime import datetime,timezone
from pathlib import Path
from lxml import etree
from docx import Document

def sha(b):return hashlib.sha256(b).hexdigest()
def anonymize(path):
    original=path.read_bytes();out=io.BytesIO();changes=[]
    with zipfile.ZipFile(io.BytesIO(original)) as zin:
        body=etree.fromstring(zin.read('word/document.xml'))
        if body.xpath('//*[local-name()="dataBinding"]'):raise ValueError('Bound custom data requires separate review')
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                name=info.filename;data=zin.read(name)
                if name.startswith('customXml/') or name=='docProps/custom.xml':
                    changes.append({'part':name,'change':'removed unrelated inherited custom metadata'});continue
                if name in ['docProps/core.xml','docProps/app.xml','word/settings.xml','[Content_Types].xml'] or name.endswith('.rels'):
                    root=etree.fromstring(data);n=0
                    if name=='docProps/core.xml':
                        for x in root:
                            if etree.QName(x).localname in ['creator','lastModifiedBy','description','keywords']:
                                x.text='';n+=1
                            if etree.QName(x).localname in ['created','modified']:
                                x.text=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ');n+=1
                    elif name=='docProps/app.xml':
                        for x in root:
                            if etree.QName(x).localname in ['Company','Manager','Template','HyperlinkBase']:
                                x.text='';n+=1
                    elif name=='word/settings.xml':
                        for x in list(root):
                            if etree.QName(x).localname in ['docVars','rsids','docId']:
                                root.remove(x);n+=1
                    elif name=='[Content_Types].xml':
                        for x in list(root):
                            if (x.get('PartName') or '').startswith('/customXml/') or x.get('PartName')=='/docProps/custom.xml':
                                root.remove(x);n+=1
                    else:
                        for x in list(root):
                            if (x.get('Type') or '').endswith('/customXml') or (x.get('Type') or '').endswith('/custom-properties'):
                                root.remove(x);n+=1
                    if n:
                        data=etree.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
                        changes.append({'part':name,'edited_metadata_nodes':n})
                zout.writestr(info,data)
    final=out.getvalue()
    with zipfile.ZipFile(io.BytesIO(final)) as z:
        if z.read('word/document.xml')!=zipfile.ZipFile(io.BytesIO(original)).read('word/document.xml'):
            raise AssertionError('Visible native document content changed')
        r=etree.fromstring(z.read('docProps/core.xml'))
        if any((x.text or '').strip() for x in r if etree.QName(x).localname in ['creator','lastModifiedBy','description','keywords']):
            raise AssertionError('Personal core metadata remains')
        if 'docProps/custom.xml' in z.namelist() or any(n.startswith('customXml/') for n in z.namelist()):raise AssertionError('Custom metadata remains')
    Document(io.BytesIO(final))
    temp=path.with_suffix('.anonymous.tmp.docx');temp.write_bytes(final);os.replace(temp,path)
    receipt=dict(status='PASS',before_sha256=sha(original),after_sha256=sha(final),native_document_xml_unchanged=True,
        changes=changes,scope='Metadata only; no personal values copied into this report. Run after Word field update and before read-only PDF export.')
    path.with_suffix('.anonymity.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print(json.dumps({k:receipt[k] for k in ['status','after_sha256','native_document_xml_unchanged']}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('docx',type=Path);a=p.parse_args();anonymize(a.docx.resolve())
