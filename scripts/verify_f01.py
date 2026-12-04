"""Verify F01 locally with an explicit nontraining test allowlist."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
SAFE_TESTS = ('test_smartdoc_prepare', 'test_vietocr_scan_data', 'test_vietocr_scan_eval',
              'test_vietocr_scan_inputs', 'test_vietocr_scan_notebook', 'test_vietocr_scan_store',
              'test_research_assets', 'test_f01_contracts', 'test_f01_environment', 'test_verify_f01')


def run(command: list[str], cwd: Path = ROOT) -> dict:
    try:
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', *command], cwd=cwd,
                                env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'},
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=240)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'passed': False, 'exit_code': 1, 'stdout': '', 'stderr': type(exc).__name__}
    return {'passed': result.returncode == 0, 'exit_code': result.returncode,
            'stdout': result.stdout, 'stderr': result.stderr}


def smoke() -> dict:
    """Trusted local binaries, synthetic inputs; no dataset/accuracy measurement."""
    sys.path.insert(0, str(ROOT / 'src'))
    from research_assets import verify_manifest
    canonical = json.loads((ROOT / 'configs/research_assets.json').read_text('utf-8'))
    if not verify_manifest(canonical, ROOT)['ok']:
        raise ValueError('Canonical artifact verification failed; no model loaded')
    import numpy as np
    import torch
    from PIL import Image
    from restore_model import load_model, restore_image
    from deployed_vietocr import DeployedVietOCR
    torch.set_num_threads(2)
    outputs = []
    for label, relative in [('original_m4', 'm4_nafnet_all'),
                            ('selected_m4_doclaynet', 'm4_doclaynet_selected')]:
        start = time.perf_counter()
        model = load_model(ROOT / f'models/retrain/{relative}/best.pt', 'cpu')
        with torch.inference_mode():
            tensor = model(torch.full((1, 3, 32, 64), 200 / 255, dtype=torch.float32))
        if tensor.shape != (1, 3, 32, 64) or not torch.isfinite(tensor).all():
            raise ValueError(f'Invalid restoration tensor before image conversion: {label}')
        image = restore_image(model, np.full((32, 64, 3), 200, np.uint8), 'cpu')
        if image.shape != (32, 64, 3) or image.dtype != np.uint8 or not np.isfinite(image).all():
            raise ValueError(f'Invalid restoration smoke output: {label}')
        outputs.append({'profile': label, 'shape': list(image.shape), 'dtype': str(image.dtype),
                        'finite': True, 'seconds': round(time.perf_counter() - start, 3)})
    start = time.perf_counter()
    predictor = DeployedVietOCR('cpu')
    predictions = predictor.predict_batch([Image.new('RGB', (128, 32), 'white')])
    if len(predictions) != 1 or not isinstance(predictions[0], str):
        raise ValueError('Invalid recognizer smoke output')
    outputs.append({'profile': 'inherited_stage3_vietocr', 'count': 1,
                    'output_type': 'str', 'seconds': round(time.perf_counter() - start, 3)})
    return {'status': 'PASS', 'synthetic': True, 'device': 'cpu', 'outputs': outputs,
            'accuracy_measured': False}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=ROOT / 'configs/research_assets.json')
    parser.add_argument('--lock', type=Path, default=ROOT / 'requirements/locks/windows-cpu-py312.observed.txt')
    parser.add_argument('--no-tests', action='store_true', help='Only inspect foundation contracts/artifacts')
    parser.add_argument('--smoke', action='store_true', help='Explicitly run tiny synthetic CPU inference')
    parser.add_argument('--report', type=Path, help='New evidence file inside outputs/f01; never overwritten')
    args = parser.parse_args(argv)
    if args.report:
        target = args.report.resolve()
        if not target.is_relative_to((ROOT / 'outputs/f01').resolve()) or target.exists():
            print(json.dumps({'passed': False, 'error': 'Report must be a new file under outputs/f01'}))
            return 1
    checks = {
        'environment': run([str(ROOT / 'src/f01_environment.py'), '--lock', str(args.lock)]),
        'assets': run([str(ROOT / 'src/research_assets.py'), '--manifest', str(args.manifest), '--verify']),
        'contracts': run([str(ROOT / 'docs/requirements/contracts/validate_contracts.py')]),
        'notebook': run(['-m', 'unittest', '-q', 'test_vietocr_scan_notebook'], ROOT / 'tests'),
    }
    if not args.no_tests:
        checks['unit_tests'] = run(['-m', 'unittest', '-v', *SAFE_TESTS], ROOT / 'tests')
        checks['workflow_tests'] = run(['-m', 'unittest', '-v', 'test_smartdoc_workflow'], ROOT / 'notebooks')
    passed = all(check['passed'] for check in checks.values())
    model_smoke = {'status': 'NOT_EXECUTED'}
    if args.smoke:
        if not passed:
            model_smoke = {'status': 'BLOCKED', 'reason': 'Foundation checks failed; no model loaded'}
        else:
            try:
                model_smoke = smoke()
            except Exception as exc:
                model_smoke = {'status': 'FAIL', 'error_type': type(exc).__name__, 'message': str(exc)}
                passed = False
    report = {'passed': passed, 'at_utc': datetime.now(timezone.utc).isoformat(),
              'training': 'PROHIBITED', 'checks': checks, 'model_smoke': model_smoke,
              'licensed_page_smoke': {'status': 'BLOCKED', 'reason': 'No independently verified licensed real-page fixture'},
              'gpu': 'NOT_EXECUTED', 'clean_install': 'NOT_EXECUTED'}
    if args.report:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2, ensure_ascii=True)
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
