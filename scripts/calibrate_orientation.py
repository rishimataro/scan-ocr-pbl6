"""Fit the orientation margins (T047) on DocLayNet *validation* pages only. Exploratory.

- Pages: `data/DocLayNet/Val Set/HR/*.png` sorted by name; first half = fit, second half = held-out check.
- Axis: every page at 0/90/180/270 degrees -> `axis_score` (cheap, no model).
- Flip: the first `--flip-pages` pages (half fit, half held-out) upright and turned 180 degrees -> `flip_score` with the
  deployed VietOCR (SHA-checked by DeployedVietOCR, decode = greedy_decode, proven equal to translate on 555/555 crops).
Margin rule (abstain rather than rotate wrongly): margin = max(largest |score| that has the WRONG sign on the fit
half, 1st percentile of |score| among right-sign fit samples). The report gives error and abstention on both halves.
The test split is never read.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src')]

from scan_service.adapters.orientation import _rotate, axis_score, flip_score  # noqa: E402

VAL = ROOT / 'data/DocLayNet/Val Set/HR'


def margin_for(scores, signs):
    scores, signs = np.asarray(scores, float), np.asarray(signs, float)
    right = scores * signs > 0
    wrong = np.abs(scores[~right]).max() if (~right).any() else 0.0
    p1 = np.percentile(np.abs(scores[right]), 1) if right.any() else 0.0
    return float(max(wrong, p1))


def evaluate(scores, signs, margin):
    scores, signs = np.asarray(scores, float), np.asarray(signs, float)
    decided = np.abs(scores) > margin
    errors = decided & (scores * signs <= 0)
    return {'n': int(len(scores)), 'abstain_rate': round(float(1 - decided.mean()), 4) if len(scores) else None,
            'errors': int(errors.sum()), 'min_abs_right': round(float(np.abs(scores[scores * signs > 0]).min()), 4)
            if (scores * signs > 0).any() else None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--split', choices=('val',), default='val')
    ap.add_argument('--flip-pages', type=int, default=40)
    ap.add_argument('--sample-lines', type=int, default=5)
    ap.add_argument('--device', default='cpu')
    ap.add_argument('--report', type=Path, default=ROOT / f'outputs/f03/orientation_calibration_{dt.date.today()}.json')
    args = ap.parse_args(argv)
    pages = sorted(VAL.glob('*.png'))
    half = len(pages) // 2
    axis = {'fit': ([], []), 'holdout': ([], [])}
    blank = 0
    for index, path in enumerate(pages):
        img = cv2.imread(str(path))
        part = 'fit' if index < half else 'holdout'
        for rotation in (0, 90, 180, 270):
            s = axis_score(_rotate(img, rotation))
            if s is None:
                blank += 1
                continue
            axis[part][0].append(s)
            axis[part][1].append(1 if rotation in (0, 180) else -1)
    axis_margin = margin_for(*axis['fit'])

    from scan_service.adapters.recognizer import Recognizer
    recognizer = Recognizer(args.device, fast_default=True)
    flip_pages = pages[:args.flip_pages // 2] + pages[half:half + args.flip_pages - args.flip_pages // 2]
    flip = {'fit': ([], []), 'holdout': ([], [])}
    started, no_lines = time.perf_counter(), 0
    for path in flip_pages:
        img = cv2.imread(str(path))
        part = 'fit' if pages.index(path) < half else 'holdout'
        for rotation, sign in ((0, 1), (180, -1)):
            s, _count = flip_score(_rotate(img, rotation), recognizer.read_boxes, args.sample_lines)
            if s is None:
                no_lines += 1
                continue
            flip[part][0].append(s)
            flip[part][1].append(sign)
        print(f'{path.name[:12]} done ({time.perf_counter() - started:.0f}s)', flush=True)
    flip_margin = margin_for(*flip['fit'])
    out = {
        'classification': 'exploratory', 'split': 'val', 'source': str(VAL.relative_to(ROOT)).replace('\\', '/'),
        'margin_rule': 'max(largest wrong-sign |score| on fit, 1st percentile of right-sign |score| on fit)',
        'axis': {'margin': round(axis_margin, 4), 'pages': len(pages), 'blank_samples': blank,
                 'fit': evaluate(*axis['fit'], axis_margin), 'holdout': evaluate(*axis['holdout'], axis_margin)},
        'flip': {'margin': round(flip_margin, 4), 'pages': len(flip_pages), 'sample_lines': args.sample_lines,
                 'no_line_samples': no_lines, 'recognizer_sha256': recognizer.checkpoint_sha256,
                 'decode': 'greedy_decode (equivalent to translate, outputs/f03/decode_equivalence_2026-12-04.json)',
                 'fit': evaluate(*flip['fit'], flip_margin), 'holdout': evaluate(*flip['holdout'], flip_margin),
                 'seconds': round(time.perf_counter() - started, 1), 'device': args.device},
        'note': 'DocLayNet pages are mostly English renders; refit on real Vietnamese phone captures before reporting.',
        'created': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with open(args.report, 'x', encoding='utf-8') as handle:     # never overwrite evidence
        json.dump(out, handle, ensure_ascii=False, indent=2)
    print(json.dumps({k: out[k] for k in ('axis', 'flip')}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
