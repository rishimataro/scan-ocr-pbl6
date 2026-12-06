"""Straighten a curved text line inside its crop before VietOCR reads it (T092). Geometry only, no model.

On a curled page the detector's quad around a bent line is taller than the text; VietOCR scales every crop to a
fixed height, so the letters come out small and bent. Here:
  1. ink = dark pixels (Otsu on the grey crop); per column, the centre row of the ink;
  2. a smooth centre curve: robust (reweighted least squares) quadratic fit of those centres over x;
  3. if the curve sags less than max(MIN_SAG_PX, MIN_SAG * text height) the crop is returned unchanged;
  4. otherwise every column is shifted vertically so the curve becomes one row (no scaling: letter shapes and
     heights are kept), then the crop is cut to the ink rows + PAD x text height.
"""
from __future__ import annotations

import numpy as np

MIN_SAG = 0.25        # share of the text height
MIN_SAG_PX = 3.0
PAD = 0.2             # share of the text height kept above and below the ink after straightening
MIN_INK_COLUMNS = 20


def _ink(img) -> np.ndarray:
    import cv2
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    if int(gray.max()) - int(gray.min()) < 40:
        return np.zeros(gray.shape, bool)
    _, mask = cv2.threshold(cv2.GaussianBlur(gray, (3, 3), 0), 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return mask > 0


def _fit(columns, centres, width, degree=2):
    x = (columns - (width - 1) / 2) / max(width - 1, 1)
    design = np.vander(x, degree + 1)
    weight = np.ones_like(centres)
    for _ in range(6):
        coef = np.linalg.lstsq(design * weight[:, None], centres * weight, rcond=None)[0]
        resid = centres - design @ coef
        spread = 1.5 * np.median(np.abs(resid)) + 1.0
        weight = 1.0 / np.maximum(1.0, np.abs(resid) / spread)
    xs = (np.arange(width) - (width - 1) / 2) / max(width - 1, 1)
    return np.vander(xs, degree + 1) @ coef


def _measure(img):
    """(smooth centre row per column or None, text height in px)."""
    ink = _ink(img)
    counts = ink.sum(axis=0)
    columns = np.nonzero(counts)[0]
    if len(columns) < MIN_INK_COLUMNS:
        return None, 0.0
    rows = np.arange(ink.shape[0], dtype=np.float64)[:, None]
    centres = (ink[:, columns] * rows).sum(axis=0) / counts[columns]
    curve = _fit(columns.astype(np.float64), centres, ink.shape[1])
    # text height: rows holding the bulk of the ink once each column is centred on the curve
    offsets = (np.nonzero(ink)[0] - curve[np.nonzero(ink)[1]])
    lo, hi = np.percentile(offsets, [2, 98])
    return curve, float(hi - lo)


def ink_centre_curve(img) -> np.ndarray:
    """Smooth ink-centre row for every column (empty array when the crop holds too little ink)."""
    curve, _ = _measure(img)
    return np.array([]) if curve is None else curve


def straighten_line(img):
    """Return (image, info). info['bent'] tells whether the crop was changed; 'sag' and 'text_h' in px."""
    import cv2
    curve, text_h = _measure(img)
    if curve is None or text_h <= 0:
        return img, {'bent': False}
    sag = float(curve.max() - curve.min())
    info = {'bent': False, 'sag': round(sag, 1), 'text_h': round(text_h, 1)}
    if sag < max(MIN_SAG_PX, MIN_SAG * text_h):
        return img, info
    h, w = img.shape[:2]
    ref = float(curve.mean())
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    map_y = (yy + (curve - ref)[None, :]).astype(np.float32)
    flat = cv2.remap(img, xx, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    ink_rows = np.nonzero(_ink(flat).sum(axis=1))[0]
    if len(ink_rows) == 0:
        return img, info
    pad = PAD * text_h + 2
    top = int(max(0, np.floor(min(ink_rows[0], ref - text_h) - pad)))
    bottom = int(min(h, np.ceil(max(ink_rows[-1], ref + text_h) + pad) + 1))
    info['bent'] = True
    return np.ascontiguousarray(flat[top:bottom]), info
