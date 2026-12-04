"""T032: pick low_confidence_threshold on N2 VALIDATION crops only (never test).

A line "needs review" when its CER (page-ocr-v1 normalisation) is above --bad-cer. The threshold flags lines with
confidence < t and is chosen to maximise F1 for catching those lines. Result is exploratory (val, not independent).
Writes a new JSON under outputs/f03; it does not edit configs/f03_profile.json.
"""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from benchmark_metrics import SCORER_VERSION, edit_counts, normalize_text  # noqa: E402
from dataset_contracts import write_json_new  # noqa: E402

LABELS = ROOT / 'data/n2_ocr_lines/labels'
VARIANTS = ('scan', 'esp_raw', 'esp_1a')


def val_items():
    items = []
    for variant in VARIANTS:
        for line in (LABELS / f'val_{variant}.txt').read_text(encoding='utf-8').splitlines():
            if line.strip():
                path, text = line.split('\t', 1)
                items.append((variant, ROOT / 'data/n2_ocr_lines' / path, text))
    return items


def line_cer(reference: str, prediction: str) -> float:
    ref, pred = normalize_text(reference), normalize_text(prediction)
    counts = edit_counts(ref, pred)
    return counts['distance'] / max(1, counts['reference_units'])


def choose_threshold(rows, bad_cer):
    """rows: [(confidence, cer)]. Return best {threshold, precision, recall, f1, flagged_rate}."""
    scored = [(c, e > bad_cer) for c, e in rows if c is not None]
    positives = sum(bad for _, bad in scored)
    best = {'threshold': None, 'precision': 0.0, 'recall': 0.0, 'f1': 0.0, 'flagged_rate': 0.0}
    for threshold in sorted({round(c, 4) for c, _ in scored} | {1.0}):
        flagged = [bad for c, bad in scored if c < threshold]
        true_pos = sum(flagged)
        precision = true_pos / len(flagged) if flagged else 0.0
        recall = true_pos / positives if positives else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        if f1 > best['f1']:
            best = {'threshold': threshold, 'precision': round(precision, 4), 'recall': round(recall, 4),
                    'f1': round(f1, 4), 'flagged_rate': round(len(flagged) / len(scored), 4)}
    return {**best, 'n_lines': len(scored), 'n_bad': positives}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', default='val', choices=('val',))
    parser.add_argument('--bad-cer', type=float, default=0.1)
    parser.add_argument('--fast', action='store_true', help='use greedy_decode (only after T019 passes)')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args(argv)
    target = args.report.resolve()
    if not target.is_relative_to((ROOT / 'outputs/f03').resolve()) or target.exists():
        print(json.dumps({'passed': False, 'error': 'Report must be a new file under outputs/f03'}))
        return 1
    from PIL import Image
    from scan_service.adapters.recognizer import Recognizer
    items = val_items()
    if args.limit:
        items = items[:: max(1, len(items) // args.limit)][: args.limit]
    recognizer = Recognizer(args.device)
    started = time.perf_counter()
    rows, per_variant = [], {}
    for start in range(0, len(items), 32):
        chunk = items[start:start + 32]
        images = []
        for _, path, _ in chunk:
            with Image.open(path) as image:
                images.append(image.convert('RGB'))
        for (variant, path, text), (prediction, confidence) in zip(chunk, recognizer.predict(images, fast=args.fast)):
            error = line_cer(text, prediction)
            rows.append((confidence, error))
            per_variant.setdefault(variant, []).append(error)
    result = choose_threshold(rows, args.bad_cer)
    report = {'label': 'exploratory', 'split': 'n2_ocr_lines/val', 'n_crops': len(items), 'bad_line_cer': args.bad_cer,
              'scorer': SCORER_VERSION, 'decode': 'greedy_decode' if args.fast else 'vietocr.translate',
              'model_sha256': recognizer.checkpoint_sha256, 'device': args.device,
              'hardware': {'machine': platform.machine(), 'processor': platform.processor(), 'python': platform.python_version()},
              'seconds': round(time.perf_counter() - started, 1), 'selection': result,
              'mean_line_cer_by_variant': {k: round(sum(v) / len(v), 4) for k, v in per_variant.items()}}
    write_json_new(args.report, report)
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
