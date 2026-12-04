"""Fit the quality-flag thresholds (FR-003, T046) on DocLayNet *validation* pages only.

Protocol (exploratory; synthetic degradations, not phone photos):
- Pages: `data/DocLayNet/Val Set/HR/*.png`, sorted by name. First half = fit, second half = held-out check.
- Variants per page, each with a fixed seed from (page name, variant):
  clean; blur, lowlight, shading, noise, jpeg at strength s ~ U(0.5, 1) via `src/degrade.py`;
  `exposed` = page x U(0.70, 0.85) (a phone photo's grey paper); `glare` = `exposed` plus a saturating Gaussian spot.
- For each flag, positives are its own variant(s) (blur: blur; dark: lowlight; glare: glare) and negatives are every
  other variant. The threshold maximises Youden's J (TPR - FPR) on the fit half; the report gives both halves.
The test split is never read.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import zlib
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src')]

from degrade import degrade  # noqa: E402
from scan_service.adapters.quality import features  # noqa: E402

VAL = ROOT / 'data/DocLayNet/Val Set/HR'
VARIANTS = ('clean', 'blur', 'lowlight', 'shading', 'noise', 'jpeg', 'exposed', 'glare')
RULES = {  # flag: (feature, direction, positive variants)
    'blur': ('sharpness', 'below', {'blur'}),
    'dark': ('p95', 'below', {'lowlight'}),
    'glare': ('glare_frac', 'above', {'glare'}),
}


def rng_for(*parts):
    return np.random.default_rng(zlib.crc32('|'.join(map(str, parts)).encode()))


def make_variant(rgb: np.ndarray, name: str, variant: str) -> np.ndarray:
    rng = rng_for(name, variant)
    if variant == 'clean':
        return rgb
    if variant in ('blur', 'lowlight', 'shading', 'noise', 'jpeg'):
        return degrade(rgb, {variant: float(rng.uniform(0.5, 1.0))}, rng)
    x = rgb.astype(np.float32) / 255 * rng.uniform(0.70, 0.85)
    if variant == 'glare':
        h, w = x.shape[:2]
        cy, cx = rng.uniform(0.2, 0.8) * h, rng.uniform(0.2, 0.8) * w
        sigma = rng.uniform(0.06, 0.15) * max(h, w)
        yy, xx = np.mgrid[0:h, 0:w]
        spot = np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * sigma ** 2)).astype(np.float32)
        x = x + rng.uniform(0.6, 1.0) * spot[..., None]
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


def best_threshold(values, labels, direction):
    values, labels = np.asarray(values, float), np.asarray(labels, bool)
    uniq = np.unique(values)
    candidates = (uniq[:-1] + uniq[1:]) / 2 if len(uniq) > 1 else uniq
    best = None
    for t in candidates:
        pred = values < t if direction == 'below' else values > t
        tpr, fpr = pred[labels].mean(), pred[~labels].mean()
        if best is None or tpr - fpr > best[0]:
            best = (tpr - fpr, float(t))
    return best[1]


def rates(values, labels, direction, t):
    values, labels = np.asarray(values, float), np.asarray(labels, bool)
    pred = values < t if direction == 'below' else values > t
    return {'tpr': round(float(pred[labels].mean()), 4), 'fpr': round(float(pred[~labels].mean()), 4),
            'positives': int(labels.sum()), 'negatives': int((~labels).sum())}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--split', choices=('val',), default='val')
    ap.add_argument('--limit', type=int, default=0, help='0 = all validation pages')
    ap.add_argument('--proxy-long-side', type=int, default=1024)
    ap.add_argument('--report', type=Path, default=ROOT / f'outputs/f03/quality_calibration_{dt.date.today()}.json')
    args = ap.parse_args(argv)
    pages = sorted(VAL.glob('*.png'))
    if args.limit:
        pages = pages[:args.limit]
    half = len(pages) // 2
    rows = []
    for index, path in enumerate(pages):
        rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
        for variant in VARIANTS:
            img = cv2.cvtColor(make_variant(rgb, path.name, variant), cv2.COLOR_RGB2BGR)
            rows.append({'page': path.name, 'part': 'fit' if index < half else 'holdout', 'variant': variant,
                         **features(img, args.proxy_long_side)})
    thresholds, result = {}, {}
    names = {'blur': 'blur_sharpness_below', 'dark': 'dark_p95_below', 'glare': 'glare_frac_above'}
    for flag, (feat, direction, positive) in RULES.items():
        part = {p: ([r[feat] for r in rows if r['part'] == p], [r['variant'] in positive for r in rows if r['part'] == p])
                for p in ('fit', 'holdout')}
        t = best_threshold(*part['fit'], direction)
        thresholds[names[flag]] = round(t, 5)
        result[flag] = {'feature': feat, 'direction': direction, 'threshold': round(t, 5),
                        'fit': rates(*part['fit'], direction, t), 'holdout': rates(*part['holdout'], direction, t)}
    clean_flagged = {}
    for p in ('fit', 'holdout'):
        clean = [r for r in rows if r['part'] == p and r['variant'] == 'clean']
        clean_flagged[p] = round(sum(1 for r in clean if (r['sharpness'] < thresholds['blur_sharpness_below']
                                                          or r['p95'] < thresholds['dark_p95_below']
                                                          or r['glare_frac'] > thresholds['glare_frac_above']))
                                 / max(len(clean), 1), 4)
    out = {'classification': 'exploratory', 'split': 'val', 'source': str(VAL.relative_to(ROOT)).replace('\\', '/'),
           'pages': len(pages), 'fit_pages': half, 'holdout_pages': len(pages) - half, 'variants': list(VARIANTS),
           'proxy_long_side': args.proxy_long_side, 'thresholds': thresholds, 'flags': result,
           'clean_pages_flagged_rate': clean_flagged,
           'note': 'Synthetic degradations on rendered pages; refit on real phone captures before reporting.',
           'created': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with open(args.report, 'x', encoding='utf-8') as handle:     # never overwrite evidence
        json.dump(out, handle, ensure_ascii=False, indent=2)
    print(json.dumps({'thresholds': thresholds, 'flags': result, 'clean_pages_flagged_rate': clean_flagged}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
