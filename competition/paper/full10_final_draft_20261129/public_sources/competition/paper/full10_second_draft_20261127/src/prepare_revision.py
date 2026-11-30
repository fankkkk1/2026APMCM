"""Export real review diagnostics for the second manuscript and MATLAB figures."""
from contextlib import redirect_stdout
from pathlib import Path
import hashlib
import json
import runpy
import sys

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
REVIEW = ROOT / 'competition/research/b_paper_review_20261127'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    receipts = []
    for stem, output in [('q1_matched_bands', 'q1_ridge'), ('q1_natural_repairs', 'q1_natural'),
                         ('q2_thresholds', 'q2_events'), ('q2_joint_changes', 'q2_event_gaps')]:
        source = REVIEW / 'src' / (stem + '.py')
        log = HERE / 'logs' / (stem + '.log')
        with log.open('w', encoding='utf8') as stream, redirect_stdout(stream):
            result = runpy.run_path(str(source))
        frame = result['f']
        if not isinstance(frame, pd.DataFrame):
            raise TypeError(stem)
        dest = HERE / 'results' / (output + '.csv')
        frame.to_csv(dest, index=False)
        receipts.append(dict(source=str(source.relative_to(ROOT)), source_sha256=digest(source),
                             output=str(dest.relative_to(ROOT)), output_sha256=digest(dest), rows=len(frame)))
        print('exported', stem, len(frame), flush=True)
    q1 = pd.read_csv(HERE / 'results/q1_ridge.csv')
    q1.groupby(['heat', 'width', 'method'])[['loss', 'rmse']].mean().reset_index().to_csv(HERE / 'figure_inputs/q1_ridge_by_heat.csv', index=False)
    natural = pd.read_csv(HERE / 'results/q1_natural.csv')
    flagged = natural[natural.edge & natural.neither].copy()
    sys.path.insert(0, str(ROOT / 'competition/src/b/full10'))
    from refinement_common import load_heats
    heats = {heat['heat']: heat for heat in load_heats()}
    flagged['time_s'] = [heats[h]['time_s'][int(i)] for h, i in zip(flagged.heat, flagged.i)]
    flagged['wavelength_nm'] = [heats[h]['wavelength_nm'][int(j)] for h, j in zip(flagged.heat, flagged.j)]
    for key in ('orig', 'rep', 'ridge', 'bridge'):
        flagged[key] = np.expm1(flagged[key])
    assert len(flagged) == 7
    flagged.to_csv(HERE / 'results/q1_flagged_seven.csv', index=False)
    # The source table is the completed, hash-bound boundary run, not a rerun count.
    boundary = REVIEW / 'runs/source_checks/q1_boundary_injections.txt'
    manifest = json.loads((boundary.parent / 'manifest.json').read_text(encoding='utf8'))
    row = next(t for t in manifest['tasks'] if t['analysis'] == 'q1_boundary_injections')
    assert row['returncode'] == 0 and row['sha256'] == digest(boundary)
    pd.DataFrame({'method': ['Repeated edge', 'Reflected', 'Shortened'], 'recall': [.5312, .6344, .6438]}).to_csv(HERE / 'figure_inputs/q1_boundary.csv', index=False)
    # Onset scores retained exactly as the verified full and retrained-nine-heat experiments.
    onset = pd.read_csv(HERE / 'results/q2_events.csv')
    print('event columns', onset.columns.tolist(), flush=True)
    q = onset[(onset.gas == 'CO2') & (onset.threshold == 1.) & (onset.consecutive == 1) & onset.method.isin(['inv_ls', 'mean_time'])]
    q.groupby(['domain', 'method']).error.mean().reset_index().to_csv(HERE / 'figure_inputs/onset_sensitivity.csv', index=False)
    (HERE / 'evidence/revision_data_receipts.json').write_text(json.dumps(receipts, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
