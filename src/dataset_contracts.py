"""Local F02 metadata boundaries; dataset/model inputs are always read-only."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path, PurePosixPath

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / 'configs/dataset_manifest.schema.json'
PROTECTED_ROOTS = tuple(ROOT / name for name in ('data', 'dataset', 'models', 'checkpoints'))


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError('Nonfinite JSON number')


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('Nonfinite JSON number')
    return number


def read_json(path: Path, max_bytes: int = 64 * 1024 * 1024):
    path = Path(path)
    if path.stat().st_size > max_bytes:
        raise ValueError('JSON input exceeds size limit')
    return json.loads(path.read_text('utf-8-sig'), object_pairs_hook=_unique_object,
                      parse_constant=_reject_constant, parse_float=_finite_float)


def manifest_digest(manifest: dict) -> str:
    data = json.dumps(manifest, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def artifact_path(root: Path, record: dict) -> Path:
    root = Path(root).resolve()
    path = record.get('path') if isinstance(record, dict) else None
    if (not isinstance(path, str) or not path or any(c in path for c in ('\\', ':'))
            or any(ord(c) < 32 or ord(c) == 127 for c in path)):
        raise ValueError('Invalid artifact path')
    if PurePosixPath(path).is_absolute() or any(part in ('', '.', '..') for part in path.split('/')):
        raise ValueError('Artifact path must be relative without traversal')
    target = root.joinpath(*path.split('/')).resolve()
    if not target.is_relative_to(root):
        raise ValueError('Artifact escapes declared root')
    return target


def artifact_record(path: Path, root: Path) -> dict:
    root = Path(root).resolve()
    path = Path(path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Artifact is missing or outside its root')
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'path': path.relative_to(root).as_posix(), 'size_bytes': path.stat().st_size,
            'sha256': digest}


def assert_safe_output(path: Path) -> Path:
    target = Path(path).resolve()
    if any(target.is_relative_to(p.resolve()) for p in PROTECTED_ROOTS):
        raise ValueError('Output cannot modify dataset or model directories')
    return target


def write_json_new(path: Path, value) -> None:
    target = assert_safe_output(path)
    data = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('x', encoding='utf-8') as stream:
        stream.write(data + '\n')


def validate_manifest(manifest: dict, dataset_root: Path, verify_files: bool = True) -> None:
    schema = read_json(SCHEMA_PATH)
    validator = Draft202012Validator(schema)
    error = next(validator.iter_errors(manifest), None)
    if error is not None:
        raise ValueError('Dataset manifest schema mismatch at ' + '/'.join(map(str, error.absolute_path)))
    manifest_digest(manifest)  # Also rejects nonfinite values inside metadata.
    identifiers = [manifest['dataset_id'], manifest['dataset_version']]
    for sample in manifest['samples']:
        identifiers.extend(sample[key] for key in ('sample_id', 'group_id', 'page_id'))
        if sample['source_doc_id'] is not None:
            identifiers.append(sample['source_doc_id'])
    if any(not value.strip() or value != value.strip()
           or any(ord(c) < 32 or ord(c) == 127 for c in value) for value in identifiers):
        raise ValueError('Dataset identifiers must be nonblank without control characters')
    ids = [sample['sample_id'] for sample in manifest['samples']]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate sample IDs')
    checked = {}
    for sample in manifest['samples']:
        if sample['source_verified'] and not sample['source_evidence'].strip():
            raise ValueError('Verified source requires nonblank evidence')
        if sample['rights']['status'] == 'approved' and not sample['rights']['evidence'].strip():
            raise ValueError('Approved rights require nonblank evidence')
        for record in (sample['image'], sample.get('reference')):
            if record is None:
                continue
            target = artifact_path(dataset_root, record)
            if verify_files:
                if not target.is_file():
                    raise ValueError('Dataset artifact missing')
                if target not in checked:
                    checked[target] = artifact_record(target, dataset_root)
                measured = checked[target]
                if any(measured[key] != record[key] for key in ('size_bytes', 'sha256')):
                    raise ValueError('Dataset artifact hash or size mismatch')
    id_set = set(ids)
    for edge in manifest['duplicate_edges']:
        if edge['a'] not in id_set or edge['b'] not in id_set or edge['a'] == edge['b']:
            raise ValueError('Duplicate edge must reference two distinct existing sample IDs')
    receipts = manifest.get('metadata', {}).get('source_artifacts', [])
    if not isinstance(receipts, list):
        raise ValueError('Source metadata receipts must be a list')
    receipt_schema = {**schema['$defs']['artifact'], '$defs': schema['$defs'],
                      'properties': {**schema['$defs']['artifact']['properties'],
                                     'size_bytes': {'type': 'integer', 'minimum': 0}}}
    receipt_validator = Draft202012Validator(receipt_schema)
    for record in receipts:
        if not receipt_validator.is_valid(record):
            raise ValueError('Source metadata receipt schema mismatch')
        path = artifact_path(dataset_root, record)
        if verify_files:
            if not path.is_file():
                raise ValueError('Source metadata artifact missing')
            measured = artifact_record(path, dataset_root)
            if any(measured[key] != record[key] for key in ('size_bytes', 'sha256')):
                raise ValueError('Source metadata changed after inventory')
