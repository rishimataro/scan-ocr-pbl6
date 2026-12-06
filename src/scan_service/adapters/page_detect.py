"""Automatic page crop from the colour of the paper (T090, SC-003). Used only when the user gave no corners.

src/dewarp.find_page_quad (edges + Otsu) often returns the whole frame on a cluttered desk. Here:
  1. downscale to `WORK` px; the paper is bright and unsaturated, measured in the centre of the photo
     (the user frames the page there): mask = sat < max(35, s_paper + 22) and val > 0.72 * v_paper;
  2. close/open, keep the component that covers most of the central window, fill its holes;
  3. quad = approxPolyDP of the hull (eps raised until 4 points), each side refitted with a Huber line on the
     contour points along it, corners = intersections of neighbouring lines;
  4. trust gate: the quad must be mostly paper (`fill` >= MIN_FILL) and big enough (>= MIN_AREA of the photo);
     otherwise None and the caller keeps its old behaviour.

Exploratory numbers (13 demo photos vs hand corners, outputs/f03/us3_2026-12-06/BAO_CAO_CAT_TRANG.md):
mean IoU 0.802 vs 0.545 for find_page_quad. Thresholds were tuned on those 13 photos (overfitting risk).
"""
from __future__ import annotations

import numpy as np

WORK = 800
MIN_FILL = 0.90
MIN_AREA = 0.10


def order_corners(quad) -> np.ndarray:
    """tl, tr, br, bl: sort by angle about the centroid, start at the smallest x + y."""
    q = np.asarray(quad, np.float32).reshape(4, 2)
    c = q.mean(0)
    q = q[np.argsort(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]))]
    return np.roll(q, -int(np.argmin(q.sum(1))), axis=0)


def paper_mask(small: np.ndarray) -> np.ndarray:
    import cv2
    hsv = cv2.cvtColor(cv2.GaussianBlur(small, (5, 5), 0), cv2.COLOR_BGR2HSV)
    sat, val = hsv[..., 1].astype(np.float32), hsv[..., 2].astype(np.float32)
    h, w = sat.shape
    centre = (slice(int(h * .35), int(h * .65)), slice(int(w * .35), int(w * .65)))
    low = sat[centre] < 45
    if low.sum() > 50:
        v_paper, s_paper = np.percentile(val[centre][low], 75), np.percentile(sat[centre][low], 50)
    else:
        v_paper, s_paper = np.percentile(val, 80), 15.0
    return ((sat < max(35.0, s_paper + 22)) & (val > 0.72 * v_paper)).astype(np.uint8) * 255


def central_blob(mask: np.ndarray):
    """The component covering most of the central window, holes filled; None if absent or too small."""
    import cv2
    h, w = mask.shape
    m = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((11, 11), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return None
    window = lab[int(h * .3):int(h * .7), int(w * .3):int(w * .7)]
    counts = np.bincount(window.ravel(), minlength=n)
    counts[0] = 0
    k = int(np.argmax(counts))
    if counts[k] == 0 or stats[k, cv2.CC_STAT_AREA] < MIN_AREA * m.size:
        return None
    contours, _ = cv2.findContours((lab == k).astype(np.uint8) * 255, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    filled = np.zeros_like(m)
    cv2.drawContours(filled, contours, -1, 255, -1)
    return filled


def _intersect(p1, d1, p2, d2, fallback):
    try:
        s = np.linalg.solve(np.array([d1, -d2]).T, p2 - p1)
    except np.linalg.LinAlgError:
        return fallback
    return p1 + s[0] * d1


def quad_from_blob(blob: np.ndarray) -> np.ndarray:
    import cv2
    contours, _ = cv2.findContours(blob, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contour = max(contours, key=cv2.contourArea)
    hull = cv2.convexHull(contour)
    perimeter = cv2.arcLength(hull, True)
    for eps in np.linspace(0.01, 0.1, 19):
        approx = cv2.approxPolyDP(hull, eps * perimeter, True)
        if len(approx) <= 4:
            break
    if len(approx) != 4:
        return order_corners(cv2.boxPoints(cv2.minAreaRect(hull)))
    q = order_corners(approx.reshape(4, 2))
    pts = contour.reshape(-1, 2).astype(np.float32)
    lines = []
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        length = float(np.linalg.norm(b - a))
        u = (b - a) / length
        rel = pts - a
        t, dist = rel @ u, np.abs(rel @ np.array([-u[1], u[0]]))
        near = pts[(t > 0.1 * length) & (t < 0.9 * length) & (dist < 0.04 * length + 3)]
        if len(near) < 10:
            lines.append((a, u))
            continue
        vx, vy, x0, y0 = cv2.fitLine(near, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append((np.array([x0, y0]), np.array([vx, vy])))
    out = np.float32([_intersect(*lines[i - 1], *lines[i], q[i]) for i in range(4)])
    return order_corners(out) if cv2.contourArea(out) > 0.5 * cv2.contourArea(q) else q


def detect_page(img_bgr: np.ndarray):
    """Return (quad in source pixels tl,tr,br,bl or None, info). info has 'fill', 'area' or a 'reason'."""
    import cv2
    h, w = img_bgr.shape[:2]
    scale = WORK / max(h, w)
    small = cv2.resize(img_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else img_bgr
    scale = min(scale, 1.0)
    blob = central_blob(paper_mask(small))
    if blob is None:
        return None, {'reason': 'no_paper'}
    quad = quad_from_blob(blob)
    qmask = np.zeros_like(blob)
    cv2.fillPoly(qmask, [np.int32(np.round(quad))], 255)
    quad_area = max(int(np.count_nonzero(qmask)), 1)
    fill = float(np.count_nonzero(qmask & blob)) / quad_area
    area = quad_area / blob.size
    info = {'fill': round(fill, 3), 'area': round(area, 3)}
    if fill < MIN_FILL:
        info['reason'] = 'not_one_sheet'
        return None, info
    if area < MIN_AREA:
        info['reason'] = 'too_small'
        return None, info
    return order_corners(quad / scale), info
