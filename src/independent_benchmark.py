"""Score supplied P3 predictions against a receipt-verified benchmark lock.

This module executes no model and does not prove prediction provenance. A
successful fixture run is never a measured independent-real accuracy result.
"""
from __future__ import annotations

from collections import defaultdict
import math
from pathlib import Path
import statistics

from jsonschema import Draft202012Validator

from benchmark_lock import load_frozen_benchmark
from benchmark_metrics import bootstrap_cer, paired_delta_cer, score_pages
from dataset_contracts import ROOT, artifact_record, read_json


def _predictions(path, lock_path, lock):
    document = read_json(path)
    schema = read_json(ROOT / 'configs/benchmark_predictions.schema.json')
    error = next(Draft202012Validator(schema).iter_errors(document), None)
    if error:
        raise ValueError('Prediction input schema mismatch')
    if (document['manifest_digest'] != lock['manifest_digest']
            or document['lock_sha256'] != artifact_record(lock_path, lock_path.parent)['sha256']):
        raise ValueError('Predictions do not bind to this frozen population/lock')
    experiment = lock['preregistered_experiment']
    if experiment is not None:
        arm = experiment['arms'].get(document['arm_id'])
        if arm is None or any(document[key] != arm[key] for key in ('model_refs', 'config_sha256', 'code_revision')):
            raise ValueError('Prediction model/config/code does not match a preregistered arm')
    result, timings = {}, []
    for row in document['predictions']:
        identifier = row['sample_id']
        if identifier in result or identifier not in lock['population']:
            raise ValueError('Unknown or duplicate prediction sample ID')
        seconds = row['elapsed_seconds']
        if seconds is not None:
            if not math.isfinite(seconds):
                raise ValueError('Prediction timing must be finite')
            timings.append(seconds)
        if row['status'] == 'ok':
            if not isinstance(row['text'], str):
                raise ValueError('Successful prediction requires text, including explicit empty text')
            result[identifier] = row['text']
        else:
            if row['text'] not in (None, ''):
                raise ValueError('Failed page text must be empty; failure remains in denominator')
            result[identifier] = None
    return document, result, timings


def _strata(references, predictions, samples, lock):
    categories = defaultdict(list)
    for row, sample in zip(references, samples):
        for key, value in sample.get('strata', {}).items():
            categories[(key, value)].append(row)
    result = []
    for (key, value), rows in sorted(categories.items()):
        ids = {row['sample_id'] for row in rows}
        scores = score_pages(rows, {k: v for k, v in predictions.items() if k in ids})
        result.append({'dimension': key, 'value': value, 'metrics': scores,
                       'uncertainty': bootstrap_cer(scores['per_page'], lock['replicates'], lock['seed'])})
    return result


def run_benchmark(lock_path: Path, dataset_root: Path, predictions_path: Path,
                  baseline_predictions_path: Path | None = None) -> dict:
    """Reverify frozen data/GT before measuring every page's supplied raw text."""
    lock_path = Path(lock_path).resolve()
    manifest, gold, lock = load_frozen_benchmark(lock_path, dataset_root)
    document, predictions, timings = _predictions(Path(predictions_path), lock_path, lock)
    mapping = {row['sample_id']: row for row in lock['source_group_mapping']}
    references = [{'sample_id': row['sample_id'], 'text': row['text_raw'],
                   'source_doc_id': mapping[row['sample_id']]['source_doc_id'],
                   'group_id': mapping[row['sample_id']]['group_id']}
                  for row in gold['samples']]
    scores = score_pages(references, predictions)
    uncertainty = bootstrap_cer(scores['per_page'], lock['replicates'], lock['seed'])
    independent = bool(lock['independent_real_eligible'] and lock['cer_goal_claim_eligible'])
    cer, interval = scores['micro_cer'], uncertainty['ci95']
    paired = None
    if baseline_predictions_path is not None:
        _, baseline, _ = _predictions(Path(baseline_predictions_path), lock_path, lock)
        baseline_scores = score_pages(references, baseline)
        paired = paired_delta_cer(baseline_scores['per_page'], scores['per_page'],
                                   lock['replicates'], lock['seed'])
    return {
        'schema_version': '1.0.0', 'protocol': 'P3',
        'classification': 'independent_real_candidate' if independent else 'synthetic_fixture',
        'model_execution_verified': False, 'prediction_provenance': 'supplied_artifact_attestation',
        'run_id': document['run_id'], 'arm_id': document['arm_id'],
        'model_refs': document['model_refs'], 'config_sha256': document['config_sha256'],
        'code_revision': document['code_revision'],
        'lock_sha256': document['lock_sha256'], 'manifest_digest': lock['manifest_digest'],
        'predictions_sha256': artifact_record(Path(predictions_path).resolve(), Path(predictions_path).resolve().parent)['sha256'],
        'metrics': scores, 'uncertainty': uncertainty,
        'strata': _strata(references, predictions, manifest['samples'], lock),
        'paired_comparison': paired,
        'timing': {'source': 'supplied_not_measured', 'pages_with_timing': len(timings),
                   'pages_without_timing': len(references) - len(timings),
                   'p50_seconds': statistics.median(timings) if timings else None,
                   'p95_seconds': sorted(timings)[math.ceil(.95 * len(timings)) - 1] if timings else None},
        'acceptance': {'independent_real_claim_eligible': independent,
                       'point_cer_below_0_10': independent and cer is not None and cer < .1,
                       'upper_ci_below_0_10': independent and interval is not None and interval[1] < .1,
                       'target_pages_met': len(references) >= 200,
                       'target_sources_met': scores['source_doc_count'] >= 80,
                       'small_group_warning': scores['group_count'] < 10},
        'unsupported_metrics': {'detection_f1': 'DEFERRED', 'layout_ap': 'DEFERRED',
                                'reading_order': 'DEFERRED', 'table_grits': 'DEFERRED',
                                'document_fidelity': 'DEFERRED'},
        'limitations': ['Human source/rights/review independence are attestations, not machine proof.',
                        'Local hashes require a trusted lock; replacing lock and content is outside integrity-only detection.',
                        'This runner does not execute/verify model predictions or tune any model.'],
    }
