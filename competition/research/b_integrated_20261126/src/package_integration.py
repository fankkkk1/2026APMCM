"""Freeze only the new author delivery, leaving independent QA outside the set."""
import json
from datetime import datetime,timezone
from pathlib import Path
from common import ROOT,STAGE,digest,save

if __name__=='__main__':
    paths=[STAGE/'题目分析报告.md',STAGE/'术语表格.md',STAGE/'模型与结果使用说明.md',
        STAGE/'results/复现清单.json',STAGE/'logs/model_contract_accepted_v7.md',
        STAGE/'results/reports/B_integrated_solution_integrated_v3.pdf',
        STAGE/'results/reports/B_integrated_notation_notation_contract_v2.pdf']
    for directory in ['src','results/full_v1','results/summary_v1']:
        paths.extend(p for p in (STAGE/directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for version in ['integrated_v3','notation_contract_v2']:
        paths.extend(p for p in (STAGE/'logs').glob('*'+version+'*') if p.is_file())
    artifacts=[dict(path=str(p.relative_to(STAGE)),sha256=digest(p),bytes=p.stat().st_size)
               for p in sorted(set(paths))]
    manifest=STAGE/'integration_manifest.json'
    if manifest.exists():raise FileExistsError('Delivery already frozen')
    save(manifest,dict(schema_version=1,record_type='integrated_delivery_freeze',
        created_utc=datetime.now(timezone.utc).isoformat(),
        scope='Incremental integration; Q1/Q2 inherited evidence, new bounded Q3 computation; no new scientific figures',
        acceptance='Independent QA receipts in qa bind their own scopes and are not included in this freeze',
        artifacts=artifacts,
        inherited_manifests=[dict(path=str(p.relative_to(ROOT)),sha256=digest(p)) for p in [
            ROOT/'competition/results/b_full10_20261126/delivery_manifest.json',
            ROOT/'competition/research/b_deep5h_20261126/research_manifest.json']]))
    print(json.dumps(dict(path=str(manifest.relative_to(ROOT)),sha256=digest(manifest),files=len(artifacts))),flush=True)
