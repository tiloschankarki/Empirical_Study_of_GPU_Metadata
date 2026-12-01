"""Portable archival verification and metric reproduction; never trains/downloads.

Only the explicitly selected workspace/report destination is written. Frozen
payloads, historical paths, authorizations and scientific seals are never edited.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import sys


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def safe_relative(name):
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name:
        raise ValueError('Unsafe archive path: ' + name)
    return p


def load(path):
    return json.loads(Path(path).read_bytes())


def verify_package(package):
    package = Path(package).resolve()
    checked = set()
    for line in (package / 'SHA256SUMS.txt').read_text().splitlines():
        expected, name = line.split('  ', 1)
        safe_relative(name)
        assert name not in checked, 'Repeated manifest entry'
        checked.add(name)
        assert sha(package / name) == expected, 'Package checksum mismatch: ' + name
    actual = {p.relative_to(package).as_posix() for p in package.rglob('*') if p.is_file()}
    assert actual == checked | {'SHA256SUMS.txt'}, 'Package inventory discrepancy'
    inventory = load(package / 'FILE_INVENTORY.json')
    for record in inventory['files']:
        safe_relative(record['path'])
        blob = package / 'objects' / record['sha256']
        assert blob.is_file() and blob.stat().st_size == record['bytes']
        # Each unique object's hash is already checked by the package manifest.
        assert 'objects/' + record['sha256'] in checked
    assert len({r['path'].casefold() for r in inventory['files']}) == len(inventory['files'])
    return inventory


def materialize(package, workspace):
    inventory = verify_package(package)
    workspace = Path(workspace).resolve()
    workspace.mkdir(parents=True, exist_ok=False)
    for record in inventory['files']:
        dst = workspace / record['path']
        dst.parent.mkdir(parents=True, exist_ok=True)
        # Copies deliberately isolate an editable reconstruction from immutable blobs.
        shutil.copyfile(Path(package) / 'objects' / record['sha256'], dst)
        assert sha(dst) == record['sha256'], 'Reconstruction checksum mismatch'
    return workspace


def verify_sums(root):
    n = 0
    for line in (root / 'SHA256SUMS.txt').read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        expected, name = line.split('  ', 1)
        safe_relative(name)
        assert sha(root / name) == expected, 'Historical checksum mismatch: ' + name
        n += 1
    return n


def unit(path):
    result = load(Path(path) / 'manifest.json')
    unsealed = dict(result)
    seal = unsealed.pop('seal')
    assert result['status'] == 'complete' and digest(unsealed) == seal
    for name, expected in result['artifacts'].items():
        assert PurePosixPath(name).name == name
        assert sha(Path(path) / name) == expected, 'Unit artifact mismatch: ' + str(path / name)
    return result


def scientific_structure(workspace):
    w = Path(workspace)
    checkpoint = w / 'checkpoint'
    run = w / 'completed_run'
    science = run / 'science'
    p = load(checkpoint / 'config/protocol.yaml')
    assert sha(checkpoint / 'config/protocol.yaml') == '4908e86e7526c8ecc298facd46089ac94fd4dec5094eee47af24987237653e61'
    assert sha(checkpoint / 'docs/protocol.md') == '7c58289899902417fe9cdba0bac93309d231eb7248b1b077414e1efd02b3d71c'
    assert digest(p) == 'a8d8a96556b2868067db7af63e04201c7da0c509afc4c101fdc5638d09b6d2ea'
    assert verify_sums(checkpoint) == verify_sums(w / 'october6/extracted') == 109
    assert verify_sums(w / 'october6/upload') == 4
    engineering = load(checkpoint / 'reports/engineering-change-manifest.json')
    for name, expected in engineering['file_sha256'].items():
        assert sha(checkpoint / name) == expected
    code_files = {f.relative_to(checkpoint).as_posix(): sha(f)
        for folder in ('asi_pipeline', 'scripts') for f in sorted((checkpoint / folder).glob('*.py'))}
    code = {'sha256': digest(code_files), 'files': code_files}
    auth = load(run / 'authorization.json')
    auth_hash = sha(run / 'authorization.json')
    assert auth['protocol_sha256'] == sha(checkpoint / 'config/protocol.yaml')
    assert auth['full_execution_authorized'] is True
    gate = load(run / 'feasibility/manifest.json')
    assert gate['status'] == 'PASSED' and gate['code'] == code
    assert all(gate['workers'][r]['monitor']['status'] == 'PASSED'
        and gate['workers'][r]['resources']['status'] == 'complete' for r in ('m0', 'm1'))
    data = checkpoint / 'windows_run/canonical'
    dm = load(data / 'manifest.json')
    sm = load(data / 'split-manifest.json')
    audit_path = checkpoint / 'windows_run/audit/population-split-audit.json'
    audit = load(audit_path)
    assert dm['counts'] == sm['counts'] == audit['counts']
    assert dm['counts']['rows'] == 4709624 and dm['counts']['workloads'] == 473265
    assert dm['counts']['null_workloads'] == dm['counts']['overlapping_workloads'] == 0
    assert dm['protocol_sha256'] == gate['protocol_sha256'] == sha(checkpoint / 'config/protocol.yaml')
    assert sha(data / 'manifest.json') == gate['dataset_manifest_sha256']
    assert sha(data / 'split-manifest.json') == dm['split_manifest_sha256']
    assert sha(audit_path) == sm['independent_split_audit_sha256']
    assert sha(audit_path.parent / 'split-map.parquet') == audit['split_map_sha256']
    for f in dm['files']:
        assert sha(data / f['path']) == f['sha256'] and (data / f['path']).stat().st_size == f['bytes']
    frozen = unit(science / 'selection-freeze')
    finished = unit(science / 'complete')
    expected_global_binding = {'protocol_sha256': sha(checkpoint / 'config/protocol.yaml'),
        'dataset_manifest_sha256': sha(data / 'manifest.json'), 'code': code}
    assert frozen['binding'] == finished['binding'] == expected_global_binding
    expected_units = [dict(population=pop, comparison='+'.join(pair['m0']), seed=seed, role=role)
        for pop in ('broad', 'finite') for pair in p['paired_ablations']
        for seed in p['model']['seeds'] for role in ('m0', 'm1')]
    assert len(frozen['record']['selections']) == 36
    assert [x['unit'] for x in frozen['record']['selections']] == expected_units
    assert len(finished['record']['reports']) == 18
    candidates = selections = predictions = evaluations = sealed = 0
    for f in science.rglob('manifest.json'):
        if 'seal' in load(f):
            unit(f.parent)
            sealed += 1
    assert sealed == 524
    for u in expected_units:
        folder = science / 'models' / u['population'] / u['comparison'] / str(u['seed']) / u['role']
        selection = unit(folder / 'selection')
        binding = selection['binding']
        assert binding['authorization_sha256'] == auth_hash
        assert binding['code'] == code
        assert binding['dataset_manifest_sha256'] == sha(data / 'manifest.json')
        assert binding['protocol_sha256'] == sha(checkpoint / 'config/protocol.yaml')
        assert binding['versions']['python'] == '3.12.10'
        assert binding['versions']['lightgbm'] == '4.7.0'
        features = [c for g in u['comparison'].split('+') for c in p['feature_groups'][g]]
        if u['role'] == 'm1':
            features += p['feature_groups']['O']
        assert binding['features'] == features and not set(features) & set(p['blacklisted_predictors'])
        assert 'workload_id' not in features and 'row_ordinal' not in features
        selected = selection['record']
        records = selected['records']
        assert len(records) == 12 and selected['test_used_for_selection'] is False
        assert selected['selected_candidate'] == min(records, key=lambda x: (x['validation_log_mae'], x['candidate_id']))
        for result, c in zip(records, p['model']['hyperparameter_grid']):
            assert result['candidate_id'] == c['candidate_id']
            parameters = {**p['model']['parameters'], **{k: v for k, v in c.items() if k != 'candidate_id'},
                'seed': u['seed'], 'bagging_seed': u['seed'], 'feature_fraction_seed': u['seed'], 'data_random_seed': u['seed']}
            assert result['parameters'] == parameters
            candidate = unit(folder / 'candidates' / f"{c['candidate_id']:02d}")
            assert candidate['binding'] == {**binding, 'candidate': c, 'candidate_id': c['candidate_id']}
            assert candidate['record']['result'] == result
            candidates += 1
        entry = {'unit': u, 'selection_sha256': sha(folder / 'selection/manifest.json')}
        assert entry in frozen['record']['selections']
        assert selection['timestamp_utc'] <= frozen['timestamp_utc']
        test = unit(folder / 'test')
        assert test['binding'] == {**binding, 'selection_manifest_sha256': entry['selection_sha256']}
        assert test['timestamp_utc'] >= frozen['timestamp_utc']
        assert test['binding']['selection_manifest_sha256'] == entry['selection_sha256']
        assert test['binding']['authorization_sha256'] == auth_hash
        legacy = load(folder / 'manifest.json')
        assert legacy == test['record']
        assert sha(folder / 'predictions.parquet') == sha(folder / 'test/predictions.parquet') == legacy['predictions_sha256']
        assert sha(folder / 'model.txt') == sha(folder / 'selection/model.txt') == legacy['model_sha256']
        assert sha(folder / 'encoding.json') == sha(folder / 'selection/encoding.json') == legacy['encoding_sha256']
        selections += 1
        predictions += 1
    for f in (science / 'evaluations').rglob('evaluation.json'):
        e = load(f)
        unit(f.parent)
        pr = e['provenance']
        modelroot = science / 'models' / pr['population'] / pr['comparison'] / str(pr['model_seed'])
        for role in ('m0', 'm1'):
            assert sha(modelroot / role / 'manifest.json') == pr[role + '_manifest_sha256']
        assert len(e['tail']) == 8
        b = e['bootstrap']
        assert b['replicates'] == b['absolute_valid_replicates'] == b['relative_valid_replicates'] == 1000
        assert b['seed'] == 20260927 and b['unit'] == 'workload_id'
        assert sha(f.parent / b['artifact']) == b['artifact_sha256']
        stored = [x['report'] for x in finished['record']['reports'] if x['report']['provenance'] == pr]
        assert stored == [e]
        evaluations += 1
    assert (candidates, selections, predictions, evaluations) == (432, 36, 36, 18)
    supervisors = list((science / 'monitor').glob('*/manifest.json'))
    assert len(supervisors) == 72 and all(load(f)['status'] == 'PASSED' for f in supervisors)
    return dict(sealed_units=sealed, candidates=candidates, selections=selections,
        test_predictions=predictions, paired_evaluations=evaluations, global_freeze_before_test=True,
        relative_path_resolution=True, historical_absolute_paths_used_for_access=False)


def close_values(actual, expected, where='root'):
    if isinstance(expected, dict):
        assert set(actual) == set(expected), 'Key mismatch: ' + where
        for k in expected:
            close_values(actual[k], expected[k], where + '.' + str(k))
    elif isinstance(expected, list):
        assert len(actual) == len(expected), 'Length mismatch: ' + where
        for i, (a, e) in enumerate(zip(actual, expected)):
            close_values(a, e, where + '[' + str(i) + ']')
    elif isinstance(expected, float):
        assert math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12), 'Numeric mismatch: ' + where
    else:
        assert actual == expected, 'Value mismatch: ' + where


def reproduce(workspace):
    w = Path(workspace)
    checkpoint = w / 'checkpoint'
    sys.path.insert(0, str(checkpoint))
    import numpy as np
    import pandas as pd
    import pyarrow.parquet as pq
    from asi_pipeline.primary_data import EXPECTED, inspect_primary, verify_assignments
    from asi_pipeline.metrics import pair_predictions, paired_report
    p = load(checkpoint / 'config/protocol.yaml')
    data = checkpoint / 'windows_run/canonical/data/primary.parquet'
    counts = inspect_primary(data, EXPECTED)
    verify_assignments(data, p, checkpoint / 'windows_run/audit/split-map.parquet')
    assert counts == load(checkpoint / 'windows_run/canonical/split-manifest.json')['counts']
    results = []
    science = w / 'completed_run/science'
    for f in sorted((science / 'evaluations').rglob('evaluation.json')):
        e = load(f)
        pr = e['provenance']
        m = science / 'models' / pr['population'] / pr['comparison'] / str(pr['model_seed'])
        a, b = (pd.read_parquet(m / r / 'test/predictions.parquet') for r in ('m0', 'm1'))
        paired = pair_predictions(a, b)
        assert hashlib.sha256(np.asarray(paired.row_ordinal, dtype='<i8').tobytes()).hexdigest() == pr['test_row_hash']
        fresh = paired_report(paired, p, 'workload_disjoint')
        for key in ('overall', 'lifecycle', 'tail', 'finite'):
            close_values(fresh[key], e[key], str(f) + ':' + key)
        samples = fresh['bootstrap'].pop('samples')
        old = dict(e['bootstrap'])
        old.pop('artifact'); old.pop('artifact_sha256')
        close_values(fresh['bootstrap'], old, str(f) + ':bootstrap intervals')
        stored = pd.read_parquet(f.parent / 'bootstrap.parquet')
        assert pq.ParquetFile(f.parent / 'bootstrap.parquet').metadata.num_rows == 1000
        close_values(pd.DataFrame(samples).to_dict('records'), stored.to_dict('records'), str(f) + ':bootstrap samples')
        results.append(dict(population=pr['population'], comparison=pr['comparison'], seed=pr['model_seed'], status='PASS'))
        print('Reproduced', pr['population'], pr['comparison'], pr['model_seed'], flush=True)
    assert len(results) == 18
    return dict(status='PASS', rows=counts, evaluations=results, tolerance=dict(relative=1e-12, absolute=1e-12),
        fitting_performed=False, bootstrap_samples_recomputed=True, original_artifacts_modified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['verify', 'materialize', 'reproduce'])
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--workspace', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    inventory = verify_package(args.package)
    if args.phase == 'verify' and args.workspace is None:
        result = dict(status='PASS', logical_files=len(inventory['files']), note='Package hashes verified; use --workspace for sealed-unit and count checks')
    else:
        if args.workspace is None:
            parser.error('--workspace is required')
        if args.phase in ('materialize', 'verify'):
            materialize(args.package, args.workspace)
        result = scientific_structure(args.workspace)
        if args.phase == 'reproduce':
            result['metric_reproduction'] = reproduce(args.workspace)
        result['status'] = 'PASS'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x', encoding='utf-8') as out:
            json.dump(result, out, indent=2)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
