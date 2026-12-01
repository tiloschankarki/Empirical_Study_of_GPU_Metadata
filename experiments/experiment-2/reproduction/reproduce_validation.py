"""Verify saved-model predictions and shared-execution LogMAE."""
import argparse
import hashlib
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import json

SEEDS = ('20260927', '20261020')
ROLES = ('m0', 'm1')
KEYS = ['row_ordinal', 'workload_id']


def verify_inputs(root):
    manifest = Path(__file__).with_name('inputs.SHA256SUMS')
    for line in manifest.read_text().splitlines():
        expected, name = line.split('  ', 1)
        with (root / name).open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != expected:
            raise ValueError(f'Checksum mismatch for {name}')


def reproduce(root):
    verify_inputs(root)
    errors = {}
    report = {}
    for seed in SEEDS:
        folder = root / seed
        validation = pd.read_parquet(folder / 'validation.parquet').sort_values('row_ordinal')
        cached = pd.read_parquet(folder / 'predictions.parquet').sort_values('row_ordinal')
        pd.testing.assert_frame_equal(validation[KEYS].reset_index(drop=True),
                                      cached[KEYS].reset_index(drop=True))
        assert validation.row_ordinal.is_unique
        target = np.log1p(validation.duration_hours.to_numpy())
        frame = validation[KEYS + ['duration_hours']].copy()
        for role in ROLES:
            selected_dir = folder / role
            encoding = json.loads((selected_dir / 'encoding.json').read_text())
            model = lgb.Booster(model_file=str(selected_dir / 'model.txt'))
            features = pd.DataFrame(index=validation.index)
            for name in model.feature_name():
                values = validation[name]
                if name in encoding:
                    codes = {value: index for index, value in enumerate(encoding[name])}
                    features[name] = values.map(lambda value: None if pd.isna(value) else str(value)).map(codes).fillna(-1).astype('int32')
                else:
                    features[name] = values.astype('float64')
            prediction = model.predict(features, num_threads=2)
            np.testing.assert_allclose(prediction, cached[role].to_numpy(), rtol=0, atol=1e-12)
            frame[role] = np.abs(target - prediction)
        errors[seed] = frame
        overall = frame[list(ROLES)].mean().to_dict()
        equal = frame.groupby('workload_id', sort=False)[list(ROLES)].mean().mean().to_dict()
        report[seed] = dict(rows=len(frame), execution_logmae=overall,
                            equal_workload_logmae=equal,
                            execution_gain_percent=100 * (overall['m0'] - overall['m1']) / overall['m0'])

    shared = errors[SEEDS[0]].merge(errors[SEEDS[1]], on=KEYS, validate='one_to_one')
    np.testing.assert_array_equal(shared.duration_hours_x, shared.duration_hours_y)
    assert len(shared) == 100221
    report['shared_executions'] = len(shared)
    for seed, suffix in zip(SEEDS, ('x', 'y')):
        report[seed]['shared_logmae'] = {role: float(shared[f'{role}_{suffix}'].mean()) for role in ROLES}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path, help='Extracted experiment-2-validation.zip')
    print(json.dumps(reproduce(parser.parse_args().inputs), indent=2))
