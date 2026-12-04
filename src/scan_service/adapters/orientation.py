"""Page orientation (spec edge case "trang xoay 90°/180°", T047). Never rotates when unsure.

Two steps, each with a margin fitted on validation pages by `scripts/calibrate_orientation.py`:
1. Axis: text lines make the ink projection onto rows much "peakier" than onto columns. `axis_score` is
   log(peakiness(rows) / peakiness(columns)); > +axis_margin means horizontal lines, < -axis_margin vertical.
2. Up or down: VietOCR (the deployed recogniser, unchanged) reads up to `sample_lines` of the widest lines as they are
   and rotated 180 degrees; `flip_score` = mean confidence upright - mean confidence flipped. > +flip_margin keeps the
   page, < -flip_margin turns it 180 degrees.
If either step falls inside its margin, the result is `confident=False`, rotation 0, and the caller adds the warning
`orientation_uncertain` (the user can still set the rotation by hand, operation 5).
Rotations are clockwise, as in geometry.rectify.
"""
from __future__ import annotations

import math

import cv2
import numpy as np

MIN_INK = 0.002          # below this share of ink pixels the page is treated as blank (nothing to orient)


def _rotate(img, rotation):
    if rotation == 0:
        return img
    code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[rotation]
    return cv2.rotate(img, code)


def _peakiness(profile: np.ndarray) -> float:
    from ocr_pipeline import _smooth
    p = _smooth(profile.astype(float), 1.5)
    mean = p.mean()
    return float(p.std() / mean) if mean > 0 else 0.0


def axis_score(img_bgr: np.ndarray, proxy_long_side: int = 1024):
    """log(row peakiness / column peakiness) of the ink mask, or None for a blank page."""
    from ocr_pipeline import _ink
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY) if img_bgr.ndim == 3 else img_bgr
    scale = proxy_long_side / max(gray.shape[:2])
    if scale < 1:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = _ink(gray)
    m = max(2, int(0.01 * min(ink.shape)))
    ink[:m] = 0
    ink[-m:] = 0
    ink[:, :m] = 0
    ink[:, -m:] = 0
    if ink.mean() < MIN_INK:
        return None
    rows, cols = _peakiness(ink.sum(1)), _peakiness(ink.sum(0))
    if rows <= 0 or cols <= 0:
        return None
    return float(math.log(rows / cols))


def sample_boxes(boxes, count: int):
    """The `count` widest line boxes (wide lines carry the most characters to score)."""
    return sorted(boxes, key=lambda b: b[2] - b[0], reverse=True)[:count]


def flip_score(img_bgr: np.ndarray, read_boxes, count: int = 5):
    """Mean VietOCR confidence on sample lines upright minus the same crops turned 180 degrees, or None."""
    from .lines import find_lines
    upright, _matrix, boxes, _deg = find_lines(img_bgr)
    boxes = sample_boxes(boxes, count)
    if not boxes:
        return None, 0
    h, w = upright.shape[:2]
    flipped = cv2.rotate(upright, cv2.ROTATE_180)
    flipped_boxes = [(w - x1, h - y1, w - x0, h - y0) for x0, y0, x1, y1 in boxes]

    def mean_conf(img, bxs):
        values = [c for _t, c in read_boxes(img, bxs) if c is not None]
        return float(np.mean(values)) if values else None
    up, down = mean_conf(upright, boxes), mean_conf(flipped, flipped_boxes)
    if up is None or down is None:
        return None, len(boxes)
    return up - down, len(boxes)


def detect(img_bgr: np.ndarray, config: dict, read_boxes=None) -> dict:
    """Return {'rotation', 'confident', 'axis_score', 'flip_score', 'lines', 'reason'} for `img_bgr` as given."""
    axis_margin = float(config['axis_margin'])
    flip_margin = float(config['flip_margin'])
    result = {'rotation': 0, 'confident': False, 'axis_score': None, 'flip_score': None, 'lines': 0, 'reason': ''}
    axis = axis_score(img_bgr, int(config.get('proxy_long_side', 1024)))
    result['axis_score'] = None if axis is None else round(axis, 4)
    if axis is None:
        result['reason'] = 'blank'
        return result
    if abs(axis) <= axis_margin:
        result['reason'] = 'axis_uncertain'
        return result
    base = 0 if axis > 0 else 90
    if read_boxes is None:
        result['reason'] = 'no_recognizer'
        return result
    candidate = _rotate(img_bgr, base)
    flip, count = flip_score(candidate, read_boxes, int(config.get('sample_lines', 5)))
    result['lines'] = count
    result['flip_score'] = None if flip is None else round(flip, 4)
    if flip is None:
        result['reason'] = 'no_lines'
        return result
    if abs(flip) <= flip_margin:
        result['reason'] = 'flip_uncertain'
        return result
    result.update(rotation=(base + (0 if flip > 0 else 180)) % 360, confident=True, reason='ok')
    return result
