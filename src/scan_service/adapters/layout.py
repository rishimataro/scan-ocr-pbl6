"""Headings, two-column bands and figures from line geometry and the page image (US3 slice b, T085).

No layout model: PP-DocLayout-M is not approved for download (T059-T062). Everything here is a heuristic
and the IR marks its results `estimated`. Conservative on purpose: a missed heading or column band leaves
the old plain paragraphs, a false one rearranges the user's text.
"""
from __future__ import annotations


import cv2
import numpy as np

HEADING_RATIO = 1.3               # text height / body text height for a level-2 heading
TITLE_RATIO = 1.6                 # ... and for level 1
HEADING_MAX_LINES = 3
HEADING_MAX_CHARS = 160
SPLIT_MAX_CHARS = 80              # split_by_height: the taller line is at most this long
COLUMN_MIN_LINES = 5              # lines on each side of the gutter inside the band
COLUMN_MIN_CHARS = 20             # median characters per column line (a label/value form has short lines)
FIGURE_MIN_SIDE = 0.08            # share of page width and height
FIGURE_MIN_FILL = 0.35            # share of the figure box that is non-paper after closing
FIGURE_MAX_TEXT = 0.35            # share of the figure box covered by text lines (stamp text may overlap a photo)


def text_height(poly, bbox) -> float:
    """Height of the text line: the short side of the polygon's minimum-area rectangle. A tilted or curved
    line inflates its axis-aligned box, so the box is used only when there is no polygon."""
    if poly is not None and len(poly) >= 3:
        # a band of length L and thickness t: area = L*t, perimeter = 2(L+t); exact for a rectangle and still
        # right for a bent line, where the minimum-area rectangle (and the box) would swell with the bend
        contour = np.asarray(poly, np.float32).reshape(-1, 1, 2)
        area, half = abs(cv2.contourArea(contour)), cv2.arcLength(contour, True) / 2
        disc = half * half - 4 * area
        if area > 0 and disc >= 0:
            return float((half - np.sqrt(disc)) / 2)
    return float(bbox[3] - bbox[1])


def text_axis(poly, bbox) -> list:
    """[x_left, y_left, x_right, y_right]: the line's centre line from its left end to its right end. On curled
    paper a line rises or falls across the page and its box is much taller than the text; the axis keeps the
    slope. Point order does not matter: the ends are the means of the two leftmost and two rightmost points.
    Without a polygon (or for a standing box) it is the box's horizontal centre line."""
    if poly is not None and len(poly) >= 4:
        pts = np.asarray(poly, np.float64)
        pts = pts[np.argsort(pts[:, 0], kind='stable')]
        left, right = pts[:2].mean(axis=0), pts[-2:].mean(axis=0)
        if right[0] - left[0] > 2 * abs(right[1] - left[1]):
            return [round(float(v), 1) for v in (left[0], left[1], right[0], right[1])]
        if bbox is None:
            xs, ys = pts[:, 0], pts[:, 1]
            bbox = [xs.min(), ys.min(), xs.max(), ys.max()]
    cy = (float(bbox[1]) + float(bbox[3])) / 2
    return [float(bbox[0]), cy, float(bbox[2]), cy]


def body_height(lines) -> float | None:
    """Median height of lines that look like body text (at least 20 characters)."""
    heights = [l['height'] for l in lines if l.get('height') and len(l['text']) >= 20]
    if len(heights) < 3:
        heights = [l['height'] for l in lines if l.get('height')]
    return float(np.median(heights)) if heights else None


def heading_level(group, body, width=None, neighbours=None) -> int | None:
    """1 or 2 for a short block of clearly taller text, else None. With the page width, the block must also
    be centred on the page or written mostly in capitals: a taller value in a form ("Thành phố Đà Nẵng") or a
    line swollen by a stamp is not a heading."""
    if not body or not group or len(group) > HEADING_MAX_LINES:
        return None
    text = ' '.join(l['text'] for l in group)
    letters = sum(ch.isalpha() for ch in text)
    if len(text) > HEADING_MAX_CHARS or letters < 4 or letters < 0.5 * len(text.replace(' ', '')):
        return None
    if any(not l.get('height') for l in group):
        return None
    if width:
        x0, x1 = min(l['bbox'][0] for l in group), max(l['bbox'][2] for l in group)
        centred = abs((x0 + x1) / 2 - width / 2) <= 0.08 * width
        alpha = [ch for ch in text if ch.isalpha()]
        capitals = sum(ch.isupper() for ch in alpha) >= 0.8 * len(alpha)
        if not (centred or capitals):
            return None
    if neighbours:
        # detector boxes swollen by a bend or a stamp overlap the next line; a real heading has clear space
        gy0, gy1 = min(l['bbox'][1] for l in group), max(l['bbox'][3] for l in group)
        gx0, gx1 = min(l['bbox'][0] for l in group), max(l['bbox'][2] for l in group)
        for other in neighbours:
            if any(other is l for l in group) or other['bbox'][2] <= gx0 or other['bbox'][0] >= gx1:
                continue
            if min(gy1, other['bbox'][3]) - max(gy0, other['bbox'][1]) > 0.2 * (gy1 - gy0):
                return None
    ratio = float(np.median([l['height'] for l in group])) / body
    if ratio >= TITLE_RATIO:
        return 1
    if ratio >= HEADING_RATIO:
        return 2
    return None


def split_by_height(group, ratio=1.25):
    """Break a paragraph where the text size jumps (a heading followed closely by body text). Never inside one
    row (`row` from reading_order): a label and its value may be set in different sizes. The taller line must be
    heading-short (SPLIT_MAX_CHARS): a full body line swollen by a curl of the paper is not a heading."""
    out = [[group[0]]]
    for previous, line in zip(group, group[1:]):
        a, b = previous.get('height'), line.get('height')
        same_row = line.get('row') is not None and line.get('row') == previous.get('row')
        taller = previous if (a or 0) >= (b or 0) else line
        if a and b and max(a, b) / min(a, b) >= ratio and not same_row and len(taller['text']) <= SPLIT_MAX_CHARS:
            out.append([line])
        else:
            out[-1].append(line)
    return out


def find_columns(lines, width) -> dict | None:
    """One two-column band: {y0, y1, gutter, columns: [[x0,y0,x1,y1], [x0,y0,x1,y1]]} or None.

    A gutter is an x-range in the middle of the page that no narrow line crosses, with at least
    COLUMN_MIN_LINES lines on each side inside the vertical band where both sides have text and at most one
    full-width line crossing it. Column lines must be prose-like (median >= COLUMN_MIN_CHARS characters), so
    a two-block administrative header or a label/value form is not taken for columns.
    """
    narrow = [l for l in lines if (l['bbox'][2] - l['bbox'][0]) < 0.55 * width]
    if len(narrow) < 2 * COLUMN_MIN_LINES:
        return None
    cover = np.zeros(int(width) + 1, np.int32)
    for l in narrow:
        cover[max(0, int(l['bbox'][0])):min(int(width), int(l['bbox'][2])) + 1] += 1
    lo, hi = int(0.25 * width), int(0.75 * width)
    free = cover[lo:hi] == 0
    best = None
    start = None
    for x in range(len(free) + 1):
        if x < len(free) and free[x]:
            start = x if start is None else start
        elif start is not None:
            if x - start >= 0.015 * width and (best is None or x - start > best[1] - best[0]):
                best = (lo + start, lo + x)
            start = None
    if best is None:
        return None
    g0, g1 = best
    left = [l for l in narrow if l['bbox'][2] <= g0]
    right = [l for l in narrow if l['bbox'][0] >= g1]
    if len(left) < COLUMN_MIN_LINES or len(right) < COLUMN_MIN_LINES:
        return None
    y0 = max(min(l['bbox'][1] for l in left), min(l['bbox'][1] for l in right))
    y1 = min(max(l['bbox'][3] for l in left), max(l['bbox'][3] for l in right))
    inside = lambda l: y0 <= (l['bbox'][1] + l['bbox'][3]) / 2 <= y1
    left, right = [l for l in left if inside(l)], [l for l in right if inside(l)]
    if len(left) < COLUMN_MIN_LINES or len(right) < COLUMN_MIN_LINES:
        return None
    crossing = [l for l in lines if inside(l) and l['bbox'][0] < g0 and l['bbox'][2] > g1]
    if len(crossing) > 1:
        return None
    for side in (left, right):
        if np.median([len(l['text']) for l in side]) < COLUMN_MIN_CHARS:
            return None
    y0 = min(l['bbox'][1] for l in left + right)
    y1 = max(l['bbox'][3] for l in left + right)
    box = lambda side: [min(l['bbox'][0] for l in side), y0, max(l['bbox'][2] for l in side), y1]
    return {'y0': float(y0), 'y1': float(y1), 'gutter': float((g0 + g1) / 2), 'columns': [box(left), box(right)]}


def column_of(band, bbox) -> int | None:
    """0 / 1 for a box inside the band (by its centre), None outside."""
    if band is None:
        return None
    cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    if not band['y0'] <= cy <= band['y1']:
        return None
    return 0 if cx < band['gutter'] else 1


FIGURE_MIN_STD = 20.0             # grey-level spread inside a picture (a shadow is smooth)
FIGURE_BLOB = 0.03                # a big ink patch spans this share of the page width both ways
FIGURE_MIN_BLOB_SHARE = 0.5       # share of a figure's ink that lies in big patches


def _paper_level(gray):
    """Paper brightness at every pixel: a quadratic surface fitted to the bright pixels of a small copy, so
    uneven light and shadows on the sheet are not taken for dark regions."""
    h, w = gray.shape
    scale = 96.0 / max(h, w)
    small = cv2.resize(gray, (max(8, int(w * scale)), max(8, int(h * scale))), interpolation=cv2.INTER_AREA)
    ys, xs = np.mgrid[0:small.shape[0], 0:small.shape[1]]
    keep = small >= np.percentile(small, 60)
    def terms(x, y):
        return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1)
    xn, yn = xs / small.shape[1], ys / small.shape[0]
    coef, *_ = np.linalg.lstsq(terms(xn[keep], yn[keep]).astype(np.float64), small[keep].astype(np.float64), rcond=None)
    fy, fx = np.mgrid[0:h, 0:w].astype(np.float32)
    return (terms(fx / w, fy / h) @ coef.astype(np.float32)).astype(np.float32)


def find_figures(img_bgr, line_boxes, exclude_boxes, debug=None) -> list:
    """Photos and pictures: large non-paper regions made of big ink patches, not text lines, not tables.
    A stamp ring or a signature is thin, a block of undetected text is many small glyphs, a shadow is smooth,
    so they stay out. -> [[x0, y0, x1, y1]] top to bottom. `debug`, a list, receives (box, reason) per
    rejected candidate."""
    h, w = img_bgr.shape[:2]
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    paper = _paper_level(gray)
    sat = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)[..., 1]
    mask = ((gray.astype(np.float32) < paper - 40) | (sat > 60)).astype(np.uint8)
    for x0, y0, x1, y1 in line_boxes:
        pad = 0.15 * (y1 - y0)
        mask[max(0, int(y0 - pad)):int(y1 + pad) + 1, max(0, int(x0 - pad)):int(x1 + pad) + 1] = 0
    for x0, y0, x1, y1 in exclude_boxes:
        mask[max(0, int(y0)):int(y1) + 1, max(0, int(x0)):int(x1) + 1] = 0
    # big patches: connected ink regions at least FIGURE_BLOB x FIGURE_BLOB of the page width (glyphs are smaller)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    side = FIGURE_BLOB * w
    big_ids = [i for i in range(1, count) if stats[i, 2] >= side and stats[i, 3] >= side and stats[i, 4] >= 0.2 * side * side]
    big = np.isin(labels, big_ids).astype(np.uint8)
    k = max(5, int(0.015 * w))
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    count, _labels, stats, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
    out = []

    def reject(box, reason):
        if debug is not None:
            debug.append(([int(v) for v in box], reason))
    for i in range(1, count):
        x, y, bw, bh, area = stats[i]
        box = [float(x), float(y), float(x + bw), float(y + bh)]
        if bw < FIGURE_MIN_SIDE * w or bh < FIGURE_MIN_SIDE * h:
            continue
        if area < FIGURE_MIN_FILL * bw * bh:
            reject(box, f'fill {area / (bw * bh):.2f}')
            continue
        ink = int(mask[y:y + bh, x:x + bw].sum())
        share = int(big[y:y + bh, x:x + bw].sum()) / max(1, ink)
        if share < FIGURE_MIN_BLOB_SHARE:
            reject(box, f'small glyphs, big-patch share {share:.2f}')
            continue
        text = sum(max(0.0, min(b[2], box[2]) - max(b[0], box[0])) * max(0.0, min(b[3], box[3]) - max(b[1], box[1]))
                   for b in line_boxes)
        if text > FIGURE_MAX_TEXT * bw * bh:
            reject(box, f'text {text / (bw * bh):.2f}')
            continue
        touches = int(x <= 2) + int(y <= 2) + int(x + bw >= w - 2) + int(y + bh >= h - 2)
        if touches >= 2:                          # a corner strip of desk or background around the sheet
            reject(box, 'touches two borders')
            continue
        region = gray[y:y + bh, x:x + bw].astype(np.float32)
        if float(np.std(region - paper[y:y + bh, x:x + bw])) < FIGURE_MIN_STD:
            reject(box, 'smooth')
            continue                              # smooth shading, not a picture
        out.append(box)
    return sorted(out, key=lambda b: b[1])


