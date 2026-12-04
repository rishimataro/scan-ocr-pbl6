"""Blind two-person transcription queues and auditable full-population gold.

Human identity/independence are explicit attestations, not machine-verifiable
facts. Keep the two review files private to their respective reviewers until
submission. A queue contains image references, never predictions or pseudo-GT.
"""
from __future__ import annotations

import csv
from pathlib import Path

from benchmark_metrics import NORMALIZATION_VERSION, normalize_text
from dataset_contracts import (artifact_path, artifact_record, assert_safe_output, manifest_digest,
                               read_json, validate_manifest, write_json_new)

GUIDELINE_VERSION = 'full-page-text-v1'
GUIDELINE = (
    'Transcribe all visible text with accents, case, punctuation and digits. '
    'Include headers, footers, page numbers and visible figure text; preserve '
    'human reading order, use table row-major anchor order. Empty cells belong '
    'to structure evaluation, not invented text. No ignore/exclusion regions. '
    'Mark blank explicitly; illegible or unresolved pages block finalization. '
    'independent=true attests independent reading without predictions or the '
    'other review. guideline_ack=full-page-text-v1 acknowledges these rules. '
    'This text annotation does not supply polygons, table topology or IR GT.'
    ' For line_recognition samples, transcribe only the visible crop; a reviewed '
    'line never becomes full-page GT.'
)
FIELDS = ['sample_id', 'image_path', 'image_sha256', 'reviewer_id', 'status',
          'transcription', 'reason', 'independent', 'guideline_ack']


def _safe_output(path, dataset_root=None):
    """Avoid raw/model assets even when called outside the CLI."""
    target = assert_safe_output(path)
    if dataset_root is not None and target.is_relative_to(Path(dataset_root).resolve()):
        raise ValueError('Derived metadata output must be outside the read-only dataset root')
    return target


def _population(manifest):
    return {'schema_version': '1.0.0', 'manifest_digest': manifest_digest(manifest),
            'guideline_version': GUIDELINE_VERSION, 'guideline': GUIDELINE,
            'normalization_version': NORMALIZATION_VERSION,
            'population': [{'sample_id': sample['sample_id'],
                            'image_path': sample['image']['path'],
                            'image_sha256': sample['image']['sha256']}
                           for sample in manifest['samples']]}


def _queue_delivery(population):
    return {**population, 'coordinator_only': ['manifest.json', 'population.json'],
            'distribution_rule': 'Deliver each reviewer only their own CSV, guidelines and image references; '
                                 'never share the whole coordinator bundle or the other review.',
            'reviewer_deliverables': {
                role: {'review_csv': name, 'files': [name, 'reviewer_guidelines.txt'],
                       'images': population['population']}
                for role, name in [('A', 'review_a.csv'), ('B', 'review_b.csv')]}}


def prepare_reviews(manifest: dict, output_dir: Path, dataset_root: Path) -> dict:
    """Create an exclusive queue; re-runs preserve edits and reject drift.

    All artifacts except image references live in one derived bundle directory.
    Existing incomplete bundles fail closed; use a fresh directory to recover.
    """
    validate_manifest(manifest, dataset_root, verify_files=True)
    output_dir = _safe_output(output_dir, dataset_root)
    population = _population(manifest)
    if not population['population']:
        raise ValueError('Cannot prepare an empty review population')
    if output_dir.exists() and any(output_dir.iterdir()):
        if read_json(output_dir / 'population.json') != population:
            raise ValueError('Review population or manifest drift; use a new output directory')
        if read_json(output_dir / 'manifest.json') != manifest:
            raise ValueError('Manifest snapshot drift')
        for name in ('review_a.csv', 'review_b.csv', 'reviewer_guidelines.txt'):
            if not (output_dir / name).is_file():
                raise ValueError('Incomplete review bundle; use a new output directory')
        if (output_dir / 'reviewer_guidelines.txt').read_text('utf-8') != GUIDELINE + '\n':
            raise ValueError('Reviewer guideline drift')
        return _queue_delivery(population)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json_new(output_dir / 'manifest.json', manifest)
    write_json_new(output_dir / 'population.json', population)
    with (output_dir / 'reviewer_guidelines.txt').open('x', encoding='utf-8') as stream:
        stream.write(GUIDELINE + '\n')
    for name in ('review_a.csv', 'review_b.csv'):
        with (output_dir / name).open('x', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows({**row, 'reviewer_id': '', 'status': 'pending',
                              'transcription': '', 'reason': '', 'independent': '',
                              'guideline_ack': ''} for row in population['population'])
    return _queue_delivery(population)


def _read_reviews(path, population):
    expected = {row['sample_id']: row for row in population['population']}
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError('Unexpected review CSV columns')
        rows = list(reader)
    indexed = {}
    for row in rows:
        sample_id = row.get('sample_id')
        if sample_id not in expected or sample_id in indexed:
            raise ValueError('Unknown or duplicate review sample_id')
        if any(not isinstance(value, str) for value in row.values()):
            raise ValueError('Malformed CSV review row')
        for field, value in expected[sample_id].items():
            if row.get(field) != value:
                raise ValueError('Review sample/image identity changed')
        if not row['reviewer_id'].strip() or row['independent'].lower() != 'true':
            raise ValueError('Named independent reviewer attestation required')
        if row['guideline_ack'] != GUIDELINE_VERSION:
            raise ValueError('Full-page annotation guideline acknowledgement required')
        _validate_text(row)
        indexed[sample_id] = row
    if indexed.keys() != expected.keys():
        raise ValueError('Every population sample requires a review; no exclusions')
    if len({row['reviewer_id'].strip().casefold() for row in rows}) != 1:
        raise ValueError('Each blind review file must have one reviewer identity')
    return indexed


def _validate_text(row):
    if row.get('status') not in ('ok', 'blank'):
        raise ValueError('Pending/illegible reviews block gold finalization')
    text = normalize_text(row.get('transcription', ''))
    if row['status'] == 'ok' and not text:
        raise ValueError('Empty transcription must be explicitly marked blank')
    if row['status'] == 'blank' and (text or not row.get('reason', '').strip()):
        raise ValueError('Blank review requires empty text and explicit reason')
    return text


def _adjudications(path, expected_ids):
    if path is None:
        return {}
    records = read_json(path)
    if not isinstance(records, list):
        raise ValueError('Adjudications must be a JSON list')
    result = {}
    required = {'sample_id', 'adjudicator_id', 'status', 'transcription', 'reason', 'guideline_ack'}
    for row in records:
        if not isinstance(row, dict) or set(row) != required:
            raise ValueError('Invalid adjudication record fields')
        if any(not isinstance(value, str) for value in row.values()):
            raise ValueError('Adjudication values must be strings')
        sample_id = row['sample_id']
        if sample_id not in expected_ids or sample_id in result:
            raise ValueError('Unknown or duplicate adjudication sample_id')
        if not row['reason'].strip() or not row['adjudicator_id'].strip():
            raise ValueError('Named adjudicator and reason required')
        if row['guideline_ack'] != GUIDELINE_VERSION:
            raise ValueError('Adjudicator must acknowledge annotation guideline')
        _validate_text(row)
        result[sample_id] = row
    return result


def finalize_reviews(manifest: dict, reviews_dir: Path, dataset_root: Path,
                     adjudications: Path | None = None) -> dict:
    """Return gold only when every sample has two independent valid reviews.

    Caller persists the returned document exclusively as bundle/gold.json.
    Adjudications must already be a JSON list file inside the bundle directory.
    Receipts bind exact bytes and embedded raw records are checked on freeze/load.
    """
    validate_manifest(manifest, dataset_root, verify_files=True)
    reviews_dir = Path(reviews_dir).resolve()
    population = _population(manifest)
    if read_json(reviews_dir / 'population.json') != population:
        raise ValueError('Review population drift')
    if read_json(reviews_dir / 'manifest.json') != manifest:
        raise ValueError('Review manifest snapshot drift')
    if (reviews_dir / 'reviewer_guidelines.txt').read_text('utf-8') != GUIDELINE + '\n':
        raise ValueError('Reviewer guideline drift')
    paths = [reviews_dir / 'review_a.csv', reviews_dir / 'review_b.csv']
    first, second = [_read_reviews(path, population) for path in paths]
    if adjudications is not None:
        adjudications = Path(adjudications).resolve()
        if adjudications.parent != reviews_dir:
            raise ValueError('Adjudication receipt must reside in the review bundle')
    decisions = _adjudications(adjudications, first.keys())
    samples = [_resolve_sample(sample, first[sample['sample_id']],
                               second[sample['sample_id']], decisions.get(sample['sample_id']))
               for sample in manifest['samples']]
    full_page = all(sample['task'] == 'page_ocr' for sample in manifest['samples'])
    return {'schema_version': '1.0.0',
            'kind': 'double_reviewed_full_page_text' if full_page else 'double_reviewed_task_text',
            'manifest_digest': manifest_digest(manifest),
            'normalization_version': NORMALIZATION_VERSION,
            'annotation_scope': 'visible_full_page_text' if full_page else 'task_unit_text',
            'guideline_version': GUIDELINE_VERSION,
            'population': [sample['sample_id'] for sample in manifest['samples']], 'samples': samples,
            'review_receipts': [artifact_record(path, reviews_dir) for path in paths],
            'population_receipt': artifact_record(reviews_dir / 'population.json', reviews_dir),
            'guideline_receipt': artifact_record(reviews_dir / 'reviewer_guidelines.txt', reviews_dir),
            'adjudication_receipt': artifact_record(adjudications, reviews_dir) if adjudications else None}


def _resolve_sample(sample, first, second, decision):
    reviewers = [row['reviewer_id'].strip().casefold() for row in (first, second)]
    if reviewers[0] == reviewers[1]:
        raise ValueError('Two distinct reviewers are required')
    text_a, text_b = [normalize_text(row['transcription']) for row in (first, second)]
    agrees = text_a == text_b and first['status'] == second['status']
    if not agrees and decision is None:
        raise ValueError('Disagreement requires explicit adjudication')
    if decision:
        if decision['adjudicator_id'].strip().casefold() in reviewers:
            raise ValueError('Adjudicator must be distinct from both reviewers')
        text_raw = decision['transcription']
        text, status = normalize_text(text_raw), decision['status']
    else:
        text_raw = first['transcription']
        text, status = text_a, first['status']
    return {'sample_id': sample['sample_id'], 'task': sample['task'],
            'image_sha256': sample['image']['sha256'],
            'text': text, 'text_raw': text_raw, 'status': status, 'annotation_kind': 'manual',
            'annotation_status': 'adjudicated' if decision else 'double_reviewed',
            'reviews': [first, second], 'adjudication': decision}


def verify_gold(manifest: dict, gold: dict, bundle_root: Path, dataset_root: Path) -> None:
    """Reconstruct gold from receipts; flag-only hand-built gold is insufficient."""
    if not isinstance(gold, dict):
        raise ValueError('Gold must be an object')
    try:
        receipts = gold['review_receipts']
        if len(receipts) != 2:
            raise ValueError('Gold requires two review receipts')
        for receipt in [*receipts, gold['population_receipt'], gold['guideline_receipt']]:
            path = artifact_path(bundle_root, receipt)
            if artifact_record(path, bundle_root) != receipt:
                raise ValueError('Gold review receipt bytes changed')
        expected_names = ['review_a.csv', 'review_b.csv']
        if [r['path'] for r in receipts] != expected_names:
            raise ValueError('Unexpected review receipt paths')
        if gold['population_receipt']['path'] != 'population.json':
            raise ValueError('Unexpected population receipt path')
        if gold['guideline_receipt']['path'] != 'reviewer_guidelines.txt':
            raise ValueError('Unexpected guideline receipt path')
        adjudication = gold.get('adjudication_receipt')
        decision_path = artifact_path(bundle_root, adjudication) if adjudication else None
        if decision_path and artifact_record(decision_path, bundle_root) != adjudication:
            raise ValueError('Adjudication receipt changed')
        rebuilt = finalize_reviews(manifest, bundle_root, dataset_root, decision_path)
    except (KeyError, TypeError, OSError) as error:
        raise ValueError('Gold requires valid independently reviewed receipts') from error
    if gold != rebuilt:
        raise ValueError('Gold content differs from independent review receipts')
