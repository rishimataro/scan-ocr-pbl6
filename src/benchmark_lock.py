"""Exclusive, receipt-verified P3 benchmark bundles (images stay read-only).

The lock is a local trust anchor, not a digital signature. Replacing both the
lock and artifacts cannot be detected without an independently trusted copy.
"""
from __future__ import annotations

from pathlib import Path
import re

from benchmark_metrics import NORMALIZATION_VERSION, SCORER_VERSION
from dataset_contracts import (artifact_path, artifact_record, manifest_digest,
                               read_json, validate_manifest, write_json_new)
from dataset_leakage import leakage_report
from ground_truth import _safe_output, verify_gold

DEDUP_SCOPE = ('Raw/pixel equality, 64-bit DCT pHash distance <=6 candidates, '
               'normalized NFC/casefold/whitespace full-page text equality; '
               'source/template/edition links require human provenance. '
               'No document minhash or semantic similarity detector.')
EVALUATION_CODE_FILES = (
    'src/benchmark_metrics.py', 'src/benchmark_lock.py', 'src/ground_truth.py',
    'src/dataset_contracts.py', 'src/dataset_leakage.py', 'src/dataset_inventory.py',
    'src/independent_benchmark.py', 'configs/dataset_manifest.schema.json',
    'configs/benchmark_predictions.schema.json',
)


def _evaluation_code_sha256():
    """Pin exact evaluator/schema bytes, including local uncommitted changes."""
    root = Path(__file__).resolve().parents[1]
    return {relative: artifact_record(root / relative, root)['sha256']
            for relative in sorted(EVALUATION_CODE_FILES)}


def _configuration(protocol, seed, replicates):
    if protocol != 'P3':
        raise ValueError('This full-page text benchmark supports only P3')
    if type(seed) is not int:
        raise ValueError('Bootstrap seed must be an integer')
    if type(replicates) is not int or not 2000 <= replicates <= 10000:
        raise ValueError('Bootstrap replicates must be an integer in 2000..10000')


def _experiment(value, required):
    if value is None and not required:
        return
    if not isinstance(value, dict) or set(value) != {'arms'}:
        raise ValueError('Real evaluation requires a preregistered experiment with arms')
    arms = value['arms']
    if not isinstance(arms, dict) or not arms:
        raise ValueError('Experiment must contain at least one arm')
    for arm_id, arm in arms.items():
        if not isinstance(arm_id, str) or not arm_id.strip():
            raise ValueError('Arm IDs must be nonempty strings')
        if not isinstance(arm, dict) or set(arm) != {'model_refs', 'config_sha256', 'code_revision'}:
            raise ValueError('Arm must pin model hashes, configuration hash and code revision')
        if not isinstance(arm['code_revision'], str) or not arm['code_revision'].strip():
            raise ValueError('Code revision must be nonempty')
        refs = arm['model_refs']
        if not isinstance(refs, dict) or not refs or any(not isinstance(k, str) or not k.strip() for k in refs):
            raise ValueError('Arm model references must name at least one model')
        if any(not isinstance(h, str) or not re.fullmatch('[0-9a-f]{64}', h)
               for h in [arm['config_sha256'], *refs.values()]):
            raise ValueError('Model and configuration pins must be SHA-256 hex digests')


def _real_screening(manifest, gold, dataset_root):
    """Recompute real image fingerprints and screen gold text without writes."""
    from dataset_inventory import MAX_IMAGE_PIXELS, _image_record, _text_fingerprint

    count = len(manifest['samples'])
    coverage = manifest.get('fingerprint_coverage', {})
    for field in ('sample_count', 'raw_sha256', 'pixel_sha256', 'phash'):
        if type(coverage.get(field)) is not int or coverage[field] != count:
            raise ValueError('Real freeze requires complete measured image fingerprint coverage')
    expected = {'image_decode_enabled': True, 'pixel_mode': 'RGBA',
                'phash_algorithm': '32x32 grayscale DCT, 8x8 coefficients, DC excluded',
                'max_image_pixels': MAX_IMAGE_PIXELS, 'candidate_screening_complete': True}
    if any(coverage.get(field) != value for field, value in expected.items()):
        raise ValueError('Real freeze requires explicit complete fingerprint screening evidence')
    if coverage.get('candidate_screening_complete') is not True or coverage.get('image_decode_enabled') is not True:
        raise ValueError('Image decode and screening completion must be explicit boolean attestations')
    texts = {sample['sample_id']: sample['text'] for sample in gold['samples']}
    samples = []
    for sample in manifest['samples']:
        for record in (sample['image'], sample.get('reference')):
            if record is None:
                continue
            measured = _image_record(artifact_path(dataset_root, record), dataset_root, True)
            if any(record.get(field) != measured[field]
                   for field in ('pixel_sha256', 'phash', 'width', 'height')):
                raise ValueError('Real image/reference fingerprints are absent or differ from measured pixels')
        samples.append({**sample, 'text_fingerprint': _text_fingerprint(texts[sample['sample_id']])})
    for edge in manifest['duplicate_edges']:
        if edge['kind'] in ('phash', 'text') and edge['status'] in ('confirmed', 'rejected'):
            if not edge.get('evidence', '').strip():
                raise ValueError('Reviewed similarity decisions require persisted human evidence')
    return {**manifest, 'samples': samples}


def _eligibility(manifest, gold, dataset_root):
    synthetic = manifest['data_kind'] == 'synthetic' and manifest['purpose'] == 'fixture'
    real = manifest['data_kind'] == 'real' and manifest['purpose'] == 'independent_test'
    if not (synthetic or real):
        raise ValueError('Freeze requires independent real data or explicit synthetic fixtures')
    if manifest['training_exposure'] != 'unexposed':
        raise ValueError('Unknown or exposed data cannot be frozen as an independent benchmark')
    screening = _real_screening(manifest, gold, dataset_root) if real else manifest
    report = leakage_report(screening)
    if not report['passed']:
        raise ValueError('Leakage validation failed')
    if real and not report['independent_eligible']:
        raise ValueError('Dataset provenance/rights do not support an independent real benchmark')
    if any(edge['status'] == 'candidate' for edge in manifest['duplicate_edges']):
        raise ValueError('Unresolved duplicate candidates block freeze')
    if not manifest['samples']:
        raise ValueError('Empty benchmark population')
    for sample in manifest['samples']:
        if sample['split'] != 'test' or sample['task'] != 'page_ocr':
            raise ValueError('P3 requires only test full-page OCR samples')
        if not sample['source_verified'] or not sample['source_doc_id']:
            raise ValueError('Verified source documents required')
        rights = sample['rights']
        if rights['status'] != 'approved' or not rights['evidence']:
            raise ValueError('Approved rights with evidence required')
    population = [sample['sample_id'] for sample in manifest['samples']]
    if population != gold['population'] or population != [row['sample_id'] for row in gold['samples']]:
        raise ValueError('Every locked test page must be retained in order')
    return real, report


def _mapping(manifest, report):
    components = report['component_by_sample']
    return [{'sample_id': sample['sample_id'], 'source_doc_id': sample['source_doc_id'],
             'manifest_group_id': sample['group_id'], 'group_id': components[sample['sample_id']]}
            for sample in manifest['samples']]


def freeze_benchmark(manifest_path: Path, gold_path: Path, dataset_root: Path,
                     lock_path: Path, protocol: str = 'P3', seed: int = 42,
                     replicates: int = 2000, experiment: dict | None = None) -> dict:
    """Validate and exclusively create a lock in the existing review bundle.

    Use prepare_reviews' manifest.json snapshot, gold.json written beside its
    receipts, and a new lock path in that same directory. Never write images.
    """
    _configuration(protocol, seed, replicates)
    manifest_path, gold_path = Path(manifest_path).resolve(), Path(gold_path).resolve()
    lock_path = _safe_output(lock_path, dataset_root)
    bundle = lock_path.parent
    if manifest_path.parent != bundle or gold_path.parent != bundle:
        raise ValueError('Manifest, gold, reviews and lock must share one derived bundle directory')
    if manifest_path.name != 'manifest.json' or gold_path.name != 'gold.json':
        raise ValueError('Use bundle/manifest.json and bundle/gold.json')
    if lock_path.exists():
        raise FileExistsError('A frozen benchmark lock cannot be overwritten')
    manifest, gold = read_json(manifest_path), read_json(gold_path)
    validate_manifest(manifest, dataset_root, verify_files=True)
    verify_gold(manifest, gold, bundle, dataset_root)
    independent, report = _eligibility(manifest, gold, dataset_root)
    _experiment(experiment, required=independent)
    lock = {'schema_version': '1.0.0', 'kind': 'frozen_benchmark',
            'manifest': artifact_record(manifest_path, bundle),
            'gold': artifact_record(gold_path, bundle),
            'manifest_digest': manifest_digest(manifest), 'gold_digest': manifest_digest(gold),
            'protocol': protocol, 'normalization_version': NORMALIZATION_VERSION,
            'scorer_version': SCORER_VERSION, 'seed': seed, 'replicates': replicates,
            'population': gold['population'], 'source_group_mapping': _mapping(manifest, report),
            'annotation_scope': 'visible_full_page_text', 'exclusions': [],
            'independent_real_eligible': independent, 'cer_goal_claim_eligible': independent,
            'preregistered_experiment': experiment,
            'dedup_scope': DEDUP_SCOPE,
            'evaluation_code_sha256': _evaluation_code_sha256(),
            'safety_note': 'Local SHA-256 integrity only; human attestations are not machine proof.'}
    write_json_new(lock_path, lock)
    return lock


def _checked_artifact(bundle, record):
    path = artifact_path(bundle, record)
    if artifact_record(path, bundle) != record:
        raise ValueError('Frozen artifact bytes changed')
    return path


def load_frozen_benchmark(lock_path: Path, dataset_root: Path) -> tuple[dict, dict, dict]:
    """Reverify every dependency, review decision, grouping and eligibility."""
    lock_path = Path(lock_path).resolve()
    bundle = lock_path.parent
    lock = read_json(lock_path)
    try:
        if lock['schema_version'] != '1.0.0' or lock['kind'] != 'frozen_benchmark':
            raise ValueError('Unsupported benchmark lock schema')
        _configuration(lock['protocol'], lock['seed'], lock['replicates'])
        if lock['normalization_version'] != NORMALIZATION_VERSION or lock['scorer_version'] != SCORER_VERSION:
            raise ValueError('Frozen normalization/scorer version differs from implementation')
        if lock['evaluation_code_sha256'] != _evaluation_code_sha256():
            raise ValueError('Frozen evaluation code or schema bytes changed')
        manifest_path = _checked_artifact(bundle, lock['manifest'])
        gold_path = _checked_artifact(bundle, lock['gold'])
        if manifest_path.name != 'manifest.json' or gold_path.name != 'gold.json':
            raise ValueError('Unexpected frozen artifact paths')
        if manifest_path.parent != bundle or gold_path.parent != bundle:
            raise ValueError('Frozen artifacts must reside directly in bundle')
        manifest, gold = read_json(manifest_path), read_json(gold_path)
        validate_manifest(manifest, dataset_root, verify_files=True)
        verify_gold(manifest, gold, bundle, dataset_root)
        independent, report = _eligibility(manifest, gold, dataset_root)
        _experiment(lock['preregistered_experiment'], required=independent)
        expected = {'manifest_digest': manifest_digest(manifest), 'gold_digest': manifest_digest(gold),
                    'population': gold['population'], 'source_group_mapping': _mapping(manifest, report),
                    'dedup_scope': DEDUP_SCOPE,
                    'annotation_scope': 'visible_full_page_text', 'exclusions': [],
                    'independent_real_eligible': independent, 'cer_goal_claim_eligible': independent}
        if any(lock.get(field) != value for field, value in expected.items()):
            raise ValueError('Frozen benchmark metadata changed')
    except (KeyError, TypeError, OSError) as error:
        raise ValueError('Malformed or unavailable frozen benchmark dependency') from error
    return manifest, gold, lock
