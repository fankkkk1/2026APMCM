"""Retrieve primary public metadata/pages only; never upload manuscript data."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import quote
import hashlib
import json
import requests

HERE=Path(__file__).resolve().parents[1]
DOIS=['10.1177/03019233241273473','10.1177/03019233251382772',
      '10.1038/s41598-023-41751-9','10.3390/app16063059']


def main():
    rows=[]
    prior=HERE/'sources/primary_literature_registry.json'
    if prior.exists():
        rows=json.loads(prior.read_text(encoding='utf-8'))
    prior_rows={r['doi']:r for r in rows}
    rows=[]
    for doi in DOIS:
        record=dict(doi=doi,retrieved_utc=datetime.now(timezone.utc).isoformat())
        stem=doi.replace('/','_')
        url='https://api.crossref.org/works/'+quote(doi,safe='/')
        path=HERE/'sources'/(stem+'_crossref.json')
        try:
            if path.exists():
                meta=json.loads(path.read_text(encoding='utf-8'))
                record.update(metadata_url=url,metadata_status='cached_success')
            else:
                r=requests.get(url,timeout=12)
                record.update(metadata_url=url,metadata_status=r.status_code)
                r.raise_for_status()
                meta=r.json()['message']
                path.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
        except (requests.RequestException,ValueError) as exc:
            record['metadata_error']=str(exc)
            rows.append(record)
            prior.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
            print(doi,record['metadata_error'],flush=True)
            continue
        record.update(title=meta.get('title'),authors=meta.get('author'),journal=meta.get('container-title'),
                      published=meta.get('published'),published_online=meta.get('published-online'),
                      published_print=meta.get('published-print'),volume=meta.get('volume'),issue=meta.get('issue'),page=meta.get('page'),
                      metadata_path=str(path.relative_to(HERE)),metadata_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        publisher='https://journals.sagepub.com/doi/'+doi if doi.startswith('10.1177/') else (
                  'https://www.nature.com/articles/'+doi.split('/')[1] if doi.startswith('10.1038/') else 'https://www.mdpi.com/2076-3417/16/6/3059')
        try:
            if doi.startswith('10.1177/'):
                record.update(publisher_url=publisher,publisher_status='not_retried',
                              publisher_access_limit='Sage returned HTTP 403 on the first DOI in the preceding attempt. No full-text reading is claimed.')
                rows.append(record)
                prior.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
                print(doi,record.get('title'),record['publisher_status'],flush=True)
                continue
            r=requests.get(publisher,timeout=12)
            record.update(publisher_url=publisher,publisher_status=r.status_code,final_url=r.url)
            if r.status_code==200:
                path=HERE/'sources'/(stem+'_publisher.html');path.write_bytes(r.content)
                record.update(publisher_path=str(path.relative_to(HERE)),publisher_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        except requests.RequestException as exc:
            record['publisher_error']=str(exc)
        rows.append(record)
        prior.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
        print(doi,record.get('title'),record.get('publisher_status',record.get('publisher_error')),flush=True)
    (HERE/'sources/primary_literature_registry.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
