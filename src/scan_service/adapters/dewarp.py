"""Page flattening with UVDoc in the geometry step (research R2, update 05/12/2026). Wraps src/dewarp.py unchanged.

Order (profile "geometry"):
  user corners  -> widen the quad by `user_corner_margin` (UVDoc needs some background around the page)
                -> perspective warp -> UVDoc -> rotation
  no corners    -> if `auto_corners` is "paper" and page_detect trusts its quad (T090): same as user corners,
                   corners_source "auto"; otherwise UVDoc on the whole photo -> rotation
  dewarp 'none' -> exactly geometry.rectify (perspective only, auto corners when none were given)

The returned 3x3 matrix keeps only the perspective/rotation part. UVDoc's grid is not a homography, so with
UVDoc the matrix is approximate; the pipeline adds the page warning `geometry_dewarp_nonlinear`.
"""
from __future__ import annotations

import numpy as np

from .geometry import _rotation_matrix, rectify


def expand_quad(quad, factor: float, width: int, height: int) -> np.ndarray:
    """Scale the 4 corners about their centroid by (1 + factor), clamped inside the image."""
    pts = np.asarray(quad, dtype=np.float64)
    centre = pts.mean(axis=0)
    out = centre + (pts - centre) * (1.0 + float(factor))
    out[:, 0] = out[:, 0].clip(0, width - 1)
    out[:, 1] = out[:, 1].clip(0, height - 1)
    return out


def load_model(path, device: str = 'cpu'):
    """Load UVDoc weights (torch.load weights_only=True inside src/dewarp.py). Hash-check with model_lock first."""
    from dewarp import load_uvdoc
    return load_uvdoc(str(path), device)


def _rotate(image, matrix, rotation):
    if not rotation:
        return image, matrix
    import cv2
    R = _rotation_matrix(rotation, image.shape[1], image.shape[0])
    code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[rotation]
    return cv2.rotate(image, code), R @ matrix


def auto_corners(img_bgr: np.ndarray, config: dict | None, info: dict | None = None):
    """The trusted paper quad when `auto_corners` is "paper", else None. Detector details go into `info`."""
    if (config or {}).get('auto_corners') != 'paper':
        return None
    from .page_detect import detect_page
    quad, detail = detect_page(img_bgr)
    if info is not None:
        info['auto'] = detail
    return quad


def prepare_page(img_bgr: np.ndarray, corners, rotation: int, config: dict | None, model=None, _uvdoc=None):
    """Return (image, H_source_to_output, info). `model` is the loaded UVDoc net (required for 'uvdoc').

    `_uvdoc` replaces src/dewarp.dewarp_uvdoc in unit tests only."""
    config = config or {}
    if config.get('dewarp', 'none') != 'uvdoc':
        image, matrix, info = rectify(img_bgr, corners, rotation, auto=corners is None)
        info['dewarp'] = 'none'
        return image, matrix, info
    if model is None:
        raise ValueError('UVDoc model is required when geometry.dewarp is "uvdoc".')
    if _uvdoc is None:
        from dewarp import dewarp_uvdoc as _uvdoc
    h, w = img_bgr.shape[:2]
    info = {'dewarp': 'uvdoc', 'corners_source': 'none', 'quad': None}
    source = 'user'
    if corners is None:
        corners = auto_corners(img_bgr, config, info)
        source = 'auto'
    if corners is not None:
        margin = float(config.get('user_corner_margin', 0.0))
        widened = expand_quad(corners, margin, w, h)
        image, matrix, _ = rectify(img_bgr, widened.tolist(), 0, auto=False)
        info.update(corners_source=source, margin=margin, quad=widened.round(2).tolist())
    else:
        image, matrix = img_bgr, np.eye(3)
    image = _uvdoc(image, model=model)
    image, matrix = _rotate(image, matrix, int(rotation))
    info['rotation'] = int(rotation)
    return np.ascontiguousarray(image), matrix / matrix[2, 2], info
