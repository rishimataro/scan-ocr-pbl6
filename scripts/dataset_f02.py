"""Local read-only dataset, annotation and supplied-prediction benchmark tools."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from dataset_contracts import assert_safe_output, read_json, validate_manifest, write_json_new
from dataset_inventory import inventory_n2, inventory_doclaynet, inventory_phone, select_split
from dataset_leakage import leakage_report
from ground_truth import prepare_reviews, finalize_reviews
from benchmark_lock import freeze_benchmark
from independent_benchmark import run_benchmark


def _destination(path, dataset_root):
    if path is None:
        return None
    target = assert_safe_output(path)
    if target.is_relative_to(Path(dataset_root).resolve()):
        raise ValueError('Derived output must be outside the dataset input root')
    if target.exists():
        raise FileExistsError('Derived output already exists; choose a new version/path')
    return target


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    inventory = commands.add_parser('inventory')
    inventory.add_argument('kind', choices=('n2', 'doclaynet', 'phone'))
    inventory.add_argument('--dataset-root', type=Path, required=True)
    inventory.add_argument('--out', type=Path, required=True)
    inventory.add_argument('--fingerprints', action='store_true', help='Bounded decode/pixel/pHash')
    phone = inventory.add_argument_group('phone', 'photo folder + documents.csv (F03 val/test, 2026-12-05)')
    phone.add_argument('--training-exposure', choices=('unknown', 'exposed', 'unexposed'), default='unknown')
    phone.add_argument('--split-salt', default='phone-v1')
    phone.add_argument('--test-fraction', type=float, default=0.5)
    phone.add_argument('--dataset-version', default='phone-v1')
    phone.add_argument('--only-split', choices=('val', 'test'),
                       help='Screen the whole set, then write only this split')
    for name in ('validate', 'leakage'):
        p = commands.add_parser(name)
        p.add_argument('--manifest', type=Path, required=True)
        p.add_argument('--dataset-root', type=Path, required=True)
        p.add_argument('--out', type=Path, required=name == 'leakage')
    prepare = commands.add_parser('prepare-reviews')
    prepare.add_argument('--manifest', type=Path, required=True)
    prepare.add_argument('--dataset-root', type=Path, required=True)
    prepare.add_argument('--bundle', type=Path, required=True)
    for name in ('finalize', 'freeze'):
        p = commands.add_parser(name)
        p.add_argument('--bundle', type=Path, required=True)
        p.add_argument('--dataset-root', type=Path, required=True)
        if name == 'finalize':
            p.add_argument('--adjudications', type=Path)
        else:
            p.add_argument('--experiment', type=Path)
            p.add_argument('--seed', type=int, default=42)
            p.add_argument('--replicates', type=int, default=2000)
    score = commands.add_parser('score')
    score.add_argument('--lock', type=Path, required=True)
    score.add_argument('--dataset-root', type=Path, required=True)
    score.add_argument('--predictions', type=Path, required=True)
    score.add_argument('--baseline', type=Path)
    score.add_argument('--out', type=Path, required=True)
    return parser


def execute(args):
    output = _destination(getattr(args, 'out', None), args.dataset_root)
    if args.command == 'inventory':
        if args.kind == 'phone':
            manifest = inventory_phone(args.dataset_root, dataset_version=args.dataset_version, salt=args.split_salt,
                                       test_fraction=args.test_fraction, training_exposure=args.training_exposure,
                                       fingerprint_images=args.fingerprints)
            if args.only_split:
                manifest = select_split(manifest, args.dataset_root, args.only_split)
        else:
            if args.only_split:
                raise ValueError('--only-split applies to phone inventories only')
            builder = inventory_n2 if args.kind == 'n2' else inventory_doclaynet
            manifest = builder(args.dataset_root, fingerprint_images=args.fingerprints)
        report = leakage_report(manifest)
        manifest = {**manifest, 'fingerprint_coverage': {
            **manifest.get('fingerprint_coverage', {}),
            'candidate_screening_complete': report['candidate_screening_complete']}}
        write_json_new(output, manifest)
        return {'status': 'INVENTORIED', 'sample_count': len(manifest['samples']),
                'independent_eligible': report['independent_eligible'], 'blockers': report['blockers']}, 0
    if args.command in ('validate', 'leakage'):
        manifest = read_json(args.manifest)
        validate_manifest(manifest, args.dataset_root, verify_files=True)
        if args.command == 'validate':
            report = {'status': 'VALIDATED_INVENTORY', 'sample_count': len(manifest['samples']),
                      'independent_eligibility_checked': False}
        else:
            report = leakage_report(manifest)
        if output:
            write_json_new(output, report)
        summary = {key: report[key] for key in ('status', 'sample_count', 'passed', 'independent_eligible',
                                               'blockers', 'candidate_screening_complete') if key in report}
        return summary, 2 if args.command == 'leakage' and not report['independent_eligible'] else 0
    if args.command == 'prepare-reviews':
        population = prepare_reviews(read_json(args.manifest), args.bundle, args.dataset_root)
        return {'status': 'PENDING_HUMAN_REVIEWS', 'reviewer_deliverables': population['reviewer_deliverables'],
                'coordinator_only': population['coordinator_only']}, 0
    if args.command == 'finalize':
        gold_path = _destination(args.bundle / 'gold.json', args.dataset_root)
        gold = finalize_reviews(read_json(args.bundle / 'manifest.json'), args.bundle,
                                 args.dataset_root, args.adjudications)
        write_json_new(gold_path, gold)
        return {'status': 'GOLD_RECONSTRUCTED_FROM_ATTESTATIONS', 'sample_count': len(gold['samples']),
                'annotation_scope': gold['annotation_scope']}, 0
    if args.command == 'freeze':
        lock_path = _destination(args.bundle / 'benchmark.lock.json', args.dataset_root)
        experiment = read_json(args.experiment) if args.experiment else None
        lock = freeze_benchmark(args.bundle / 'manifest.json', args.bundle / 'gold.json', args.dataset_root,
                                lock_path, seed=args.seed, replicates=args.replicates, experiment=experiment)
        return {'status': 'FROZEN', 'independent_real_eligible': lock['independent_real_eligible'],
                'population_size': len(lock['population'])}, 0
    report = run_benchmark(args.lock, args.dataset_root, args.predictions,
                            baseline_predictions_path=args.baseline)
    write_json_new(output, report)
    return {'status': 'SCORED_SUPPLIED_PREDICTIONS', 'classification': report['classification'],
            'micro_cer': report['metrics']['micro_cer'], 'coverage': report['metrics']['coverage'],
            'model_execution_verified': False, 'acceptance': report['acceptance']}, 0


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        result, code = execute(args)
    except (ValueError, TypeError, KeyError, OSError) as error:
        result, code = {'status': 'FAILED', 'error_type': type(error).__name__,
                        'message': 'Invalid JSON input' if isinstance(error, json.JSONDecodeError)
                        else str(error)[:400]}, 1
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    return code


if __name__ == '__main__':
    sys.exit(main())
