"""Line detection adapter around src/ocr_pipeline.py (unchanged): deskew, then detect_lines on the deskewed image."""
from __future__ import annotations

import cv2
import numpy as np


def find_lines(img_bgr: np.ndarray, color_ref: np.ndarray | None = None):
    """Return (deskewed image, 3x3 matrix original->deskewed, [(x0, y0, x1, y1), ...] in deskewed pixels)."""
    from ocr_pipeline import _ink, deskew, detect_lines, estimate_skew
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY) if img_bgr.ndim == 3 else img_bgr
    degrees = float(estimate_skew(_ink(gray)))
    matrix = np.eye(3)
    if abs(degrees) >= 0.15:                      # ocr_pipeline.deskew leaves smaller angles untouched
        before = img_bgr.shape[:2]
        img_bgr = deskew(img_bgr, degrees)
        if color_ref is not None:
            color_ref = deskew(color_ref, degrees)
        matrix = _deskew_matrix(before, img_bgr.shape[:2], degrees)
    boxes = [tuple(int(v) for v in box) for box in detect_lines(img_bgr, color_ref=color_ref)]
    return img_bgr, matrix, boxes, degrees


def _deskew_matrix(before_hw, after_hw, degrees):
    """Same affine as ocr_pipeline.deskew (rotation about the centre, same canvas), as 3x3."""
    h, w = before_hw
    nh, nw = after_hw
    M = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1.0)
    M[0, 2] += (nw - w) / 2
    M[1, 2] += (nh - h) / 2
    return np.vstack([M, [0, 0, 1]])
