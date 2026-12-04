"""Server-side image quality check (FR-003, T046): blur, dark, glare.

Features follow AI_SPEC 9.3 (computed on a proxy image, long edge `proxy_long_side`):
- `sharpness`: mean |Laplacian| / mean gradient on the strongest 3% edges, i.e. roughly 1 / edge width. It does not
  depend on contrast (a dark but sharp page is not "blurred") nor on how much text the page has.
- `p05`, `p50`, `p95`: luminance percentiles in [0, 1]; `p95` is roughly the paper brightness.
- `glare_frac`: min(core, halo), where core = share of the background that is near-white AND clearly brighter than the
  page's own paper level, and halo = share that is brighter than paper but not yet white. A clean scan (paper already
  white) has no core; a sharp white box on tinted paper has no halo.

Flags use thresholds from `configs/f03_profile.json` -> `quality.thresholds`, fitted on validation pages by
`scripts/calibrate_quality.py`. These are no-reference signals: they never stand in for OCR accuracy (AI_SPEC 9.3).
"""
from __future__ import annotations

import cv2
import numpy as np

FLAGS = ('blur', 'dark', 'glare')
SEVERITY = {0: 'clean', 1: 'mild', 2: 'moderate', 3: 'severe'}
WHITE, GLARE_EXCESS = 245 / 255, 20 / 255


def _proxy_gray(img_bgr: np.ndarray, long_side: int) -> np.ndarray:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY) if img_bgr.ndim == 3 else img_bgr
    scale = long_side / max(gray.shape[:2])
    if scale < 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return gray.astype(np.float32) / 255


def features(img_bgr: np.ndarray, proxy_long_side: int = 1024) -> dict:
    g = _proxy_gray(img_bgr, proxy_long_side)
    p05, p50, p95 = (float(v) for v in np.percentile(g, (5, 50, 95)))
    contrast = max(p95 - p05, 1e-3)
    # sharpness ~ 1 / edge width: |Laplacian| relative to gradient on the strongest 3% edges (contrast-free)
    lap = np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3))
    grad = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    edges = grad > np.percentile(grad, 97)
    sharpness = float(lap[edges].mean() / (grad[edges].mean() + 1e-6)) if edges.any() else 0.0
    # background: closing removes dark strokes; light blur keeps glare halos but not text
    k = max(3, int(round(max(g.shape) / 40)) | 1)
    background = cv2.GaussianBlur(cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8)), (0, 0), k / 4)
    paper = float(np.median(background))
    brighter = background - paper >= GLARE_EXCESS
    core = float((brighter & (background >= WHITE)).mean())
    halo = float((brighter & (background < WHITE)).mean())
    # a glare spot has a saturated core AND a gradual halo; a printed white box on tinted paper has no halo
    glare = min(core, halo)
    return {'sharpness': round(sharpness, 5), 'p05': round(p05, 5), 'p50': round(p50, 5), 'p95': round(p95, 5),
            'contrast': round(contrast, 5), 'paper': round(paper, 5), 'glare_core': round(core, 5),
            'glare_halo': round(halo, 5), 'glare_frac': round(glare, 5)}


def flags_for(feats: dict, thresholds: dict) -> list:
    out = []
    if feats['sharpness'] < thresholds['blur_sharpness_below']:
        out.append('blur')
    if feats['p95'] < thresholds['dark_p95_below']:
        out.append('dark')
    if feats['glare_frac'] > thresholds['glare_frac_above']:
        out.append('glare')
    return out


def assess(img_bgr: np.ndarray, config: dict) -> dict:
    """Return the record stored in document_pages.prepare_json.quality (data-model.md)."""
    thresholds = config.get('thresholds')
    if not thresholds:
        raise ValueError('quality.thresholds chưa được hiệu chỉnh (scripts/calibrate_quality.py).')
    feats = features(img_bgr, int(config.get('proxy_long_side', 1024)))
    flags = flags_for(feats, thresholds)
    record = {'status': 'ready', 'features': feats, 'flags': flags, 'severity': SEVERITY[len(flags)],
              'score': round(1 - len(flags) / len(FLAGS), 4)}
    record.update({name: name in flags for name in FLAGS})
    return record


def report(page_id: str, record: dict | None) -> dict:
    """Quality schema of openapi.yaml (operation 6)."""
    if not record:
        return {'page_id': page_id, 'status': 'pending', 'features': {}, 'flags': [], 'severity': 'unknown'}
    return {'page_id': page_id, 'status': record.get('status', 'ready'), 'features': dict(record.get('features', {})),
            'flags': list(record.get('flags', [])), 'severity': record.get('severity', 'unknown')}
