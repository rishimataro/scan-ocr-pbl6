"""Verify F01/F02 with explicit nontraining modules; never test discovery."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from dataset_contracts import write_json_new

F01_TESTS = ('test_smartdoc_prepare', 'test_vietocr_scan_data', 'test_vietocr_scan_eval',
             'test_vietocr_scan_inputs', 'test_vietocr_scan_notebook', 'test_vietocr_scan_store',
             'test_research_assets', 'test_f01_contracts', 'test_f01_environment', 'test_verify_f01')
F02_TESTS = ('test_dataset_contracts', 'test_dataset_inventory', 'test_dataset_phone', 'test_dataset_leakage',
             'test_ground_truth', 'test_benchmark_lock', 'test_benchmark_metrics',
             'test_independent_benchmark', 'test_dataset_f02_cli', 'test_verify_f02')
DENIED = {'test_train_restore_checkpoints', 'test_vietocr_scan_train', 'discover'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--f02-only', action='store_true')
    parser.add_argument('--list-tests', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    modules = F02_TESTS if args.f02_only else F01_TESTS + F02_TESTS
    if set(modules) & DENIED:
        raise ValueError('Training/discovery is forbidden in F02 verification')
    if args.report:
        target = args.report.resolve()
        if not target.is_relative_to((ROOT / 'outputs/f02').resolve()) or target.exists():
            print(json.dumps({'passed': False, 'error': 'Report must be a new file under outputs/f02'}))
            return 1
    if args.list_tests:
        print(json.dumps({'test_modules': modules, 'workflow_tests': [] if args.f02_only else ['test_smartdoc_workflow']}))
        return 0
    groups = [('tests', modules)]
    if not args.f02_only:
        groups.append(('notebooks', ('test_smartdoc_workflow',)))
    checks = {}
    for directory, names in groups:
        command = [sys.executable, '-B', '-X', 'utf8', '-m', 'unittest', '-v', *names]
        try:
            result = subprocess.run(command, cwd=ROOT / directory,
                                    env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'},
                                    capture_output=True, text=True, encoding='utf-8', timeout=600)
            checks[directory] = {'passed': result.returncode == 0, 'exit_code': result.returncode,
                                 'stdout': result.stdout, 'stderr': result.stderr}
        except (OSError, subprocess.TimeoutExpired) as error:
            checks[directory] = {'passed': False, 'error_type': type(error).__name__}
    report = {'passed': all(item['passed'] for item in checks.values()), 'test_modules': modules,
              'checks': checks, 'selection': 'explicit_nontraining_only',
              'real_independent_gold': 'NOT_SUPPLIED', 'real_model_benchmark_executed': False}
    if args.report:
        write_json_new(args.report, report)
    print(json.dumps(report, ensure_ascii=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
