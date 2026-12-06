"""Ruled-table detection for phone photos (US3 slice a, T082). CPU only, no layout model.

`layout_doc.find_tables` (not modified) collapses every ruling onto one global x or y, so slightly tilted or
curved pages and faint grey inner rulings lose most of the grid. Here each ruling is fitted as its own line,
y = a*x + b for horizontal and x = c*y + d for vertical rulings, so the grid follows the page.

Merged cells come from rulings that stop: if the vertical ruling between two slots carries no ink inside a
row, the two slots are one cell (colspan); the same along horizontal rulings gives rowspan.

Tables without rulings are not found here; that needs PP-DocLayout-M + SLANet_plus (T059-T062, not approved).
"""
from __future__ import annotations

import cv2
import numpy as np

MIN_RULE_FRACTION = 0.05          # shortest ruling kept, as a share of the page width
JOIN_TOL = 6.0                    # px: collinear pieces of one ruling
CROSS_TOL = 12.0                  # px: a horizontal ruling may stop this short of a vertical one
V_END_TOL = 8.0                   # px: a vertical ruling must reach the horizontal rulings it joins
SEPARATOR_INK = 0.5               # share of a slot border that must carry mask ink to count as a ruling
SEPARATOR_DARK = 0.6              # ... or this share must be darker than the paper on both sides
SEPARATOR_RAW = 0.75              # share of a slot border that must be unbroken raw ink (with SEPARATOR_INK)
DARK_DELTA = 12                   # grey levels: a faint ruling is at least this much darker than the paper
BEND_MIN_SPAN = 150.0             # px: a ruling at least this long may be fitted as a curve ...
BEND_MIN = 1.5                    # ... when the curve departs this many px from the straight fit ...
BEND_MAX = 0.08                   # ... and by less than this share of its length (more is not a ruling)


def _ink(gray):
    block = max(15, (min(gray.shape) // 40) | 1)
    return cv2.adaptiveThreshold(cv2.GaussianBlur(gray, (3, 3), 0), 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY_INV, block, 8)


def _masks(gray):
    """Long horizontal and vertical strokes. A small cross-direction dilation keeps a tilted 1-2 px rule whole."""
    ink = _ink(gray)
    h, w = ink.shape
    k = max(25, w // 40)
    horizontal = cv2.morphologyEx(cv2.dilate(ink, np.ones((3, 1), np.uint8)), cv2.MORPH_OPEN,
                                  cv2.getStructuringElement(cv2.MORPH_RECT, (k, 1)))
    vertical = cv2.morphologyEx(cv2.dilate(ink, np.ones((1, 3), np.uint8)), cv2.MORPH_OPEN,
                                cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15, k // 2))))
    horizontal = cv2.morphologyEx(horizontal, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k // 2, 1)))
    vertical = cv2.morphologyEx(vertical, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (1, k // 2)))
    return horizontal, vertical


def _fit(t, p, bend=True):
    """(slope, offset, bend, t0): position = slope*t + offset + bend*(t - t0)**2.

    A phone photo of a curled page is flattened only roughly (UVDoc), so long rulings stay bent: rows sag and
    columns bow. A straight fit then leaves the ink by 10-20 px at the ends and crosses the neighbouring
    ruling. The curve is kept only when it differs from the straight line by BEND_MIN px or more."""
    slope, offset = np.polyfit(t, p, 1)
    span = float(t.max() - t.min()) if len(t) else 0.0
    if bend and span >= BEND_MIN_SPAN and len(t) >= 30:
        t0 = float(np.mean(t))
        a, b, c = np.polyfit(t - t0, p, 2)
        sagitta = abs(a) * (span / 2) ** 2
        if BEND_MIN <= sagitta <= BEND_MAX * span:
            return float(b), float(c - b * t0), float(a), t0
    return float(slope), float(offset), 0.0, 0.0


def _bent(rule):
    """The ruling refitted as a curve when its pixels bend clearly, else the ruling unchanged."""
    curved = _rule(rule['t'], rule['p'], True, rule['lo'], rule['hi'])
    return curved if curved['bend'] else rule


def _rule(t, p, bend=False, lo=None, hi=None):
    """A fitted ruling; `line` is its straight fit, used to decide whether pieces belong together (a curve
    fitted on a short piece is noise, and its tangent runs off)."""
    slope, offset, curve, t0 = _fit(t, p, bend)
    line = _fit(t, p, False)[:2] if curve else (slope, offset)
    lo = float(t.min()) if lo is None else lo        # the ends of every pixel, not only of the kept sample
    hi = float(t.max()) if hi is None else hi
    return {'slope': slope, 'offset': offset, 'bend': curve, 't0': t0, 'lo': lo, 'hi': hi, 't': t, 'p': p,
            'line': line}


def _segments(mask, axis, min_len):
    """Fitted rulings: dict(slope, offset, bend, t0, lo, hi), position = _at(rule, t) for t in [lo, hi].
    axis 0: horizontal (t = x, position = y); axis 1: vertical (t = y, position = x)."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    out = []
    for index in range(1, count):
        x, y, w, h, _area = stats[index]
        if (w if axis == 0 else h) < min_len:
            continue
        ys, xs = np.nonzero(labels[y:y + h, x:x + w] == index)
        t, p = (xs + x, ys + y) if axis == 0 else (ys + y, xs + x)
        t, p = t.astype(float), p.astype(float)
        slope, offset = np.polyfit(t, p, 1)
        if abs(slope) > 0.1:                      # more than ~6 degrees: not a ruling of an upright page
            continue
        step = max(1, len(t) // 400)              # enough points to refit after joining
        rule = _rule(t, p)                        # fitted on every pixel, a sample kept for refits
        rule['t'], rule['p'] = t[::step], p[::step]
        out.append(rule)
    return [_bent(r) for r in _join(out)]


def _at(rule, t):
    """Position of the ruling at t. A curve is followed inside its range (curve_lo..curve_hi, by default the
    ruling's own lo..hi) and continued along its tangent outside it, so a bent piece does not run off."""
    bend = rule.get('bend', 0.0)
    if not bend:
        return rule['slope'] * t + rule['offset']
    lo, hi, t0 = rule.get('curve_lo', rule['lo']), rule.get('curve_hi', rule['hi']), rule['t0']
    if isinstance(t, np.ndarray):
        tc = np.clip(t, lo, hi)
    else:
        tc = min(max(t, lo), hi)
    base = rule['slope'] * tc + rule['offset'] + bend * (tc - t0) ** 2
    return base + (rule['slope'] + 2 * bend * (tc - t0)) * (t - tc)


def _length(rule):
    return rule['hi'] - rule['lo']


def _join(rules, tol=JOIN_TOL, curved=False):
    """Merge collinear pieces (a ruling broken by a merged cell or a faint stretch) into one ruling.
    The shorter piece's slope is unreliable, so the test uses the longer piece's line at the shorter's centre."""
    def line(rule, t):
        if curved:
            return _at(rule, t)
        slope, offset = rule.get('line', (rule['slope'], rule['offset']))
        return slope * t + offset
    rules = sorted(rules, key=_length, reverse=True)
    merged = []
    for rule in rules:
        mid = (rule['lo'] + rule['hi']) / 2
        for other in merged:
            if abs(line(other, mid) - line(rule, mid)) <= tol:
                t = np.concatenate([other['t'], rule['t']])
                p = np.concatenate([other['p'], rule['p']])
                lo, hi = min(other['lo'], rule['lo']), max(other['hi'], rule['hi'])
                other.clear()
                other.update(_rule(t, p, lo=lo, hi=hi))   # refit on every piece's pixels
                break
        else:
            merged.append(dict(rule))
    return merged


def _poly(rule):
    """(A, B) of the ruling as A*t**2 + B*t + C."""
    bend = rule.get('bend', 0.0)
    return bend, rule['slope'] - 2 * bend * rule.get('t0', 0.0)


def _straighten(rules, span):
    """Short pieces take the median slope of the long rulings of the same table (tilt is shared), keeping
    their own position at their centre; extrapolating a short piece's own slope across the table drifts."""
    long_ = [r['slope'] for r in rules if _length(r) >= 0.6 * span]
    if not long_:
        return rules
    slope = float(np.median(long_))
    out = []
    for r in rules:
        if _length(r) < 0.6 * span:
            mid = (r['lo'] + r['hi']) / 2
            r = {**r, 'slope': slope, 'offset': _at(r, mid) - slope * mid}
        out.append(r)
    return out


def _reshape(rules, span):
    """Short pieces take the shape (tilt and bend) of the long rulings of the same table beside them, blended
    by position, keeping their own position at their centre: on a curled page neighbouring rulings bend alike,
    while one median tilt leaves a short piece off its ink at the table's far side."""
    long_ = [r for r in rules if _length(r) >= 0.6 * span]
    if not long_:
        return rules
    out = []
    for r in rules:
        if _length(r) < 0.6 * span:
            mid = (r['lo'] + r['hi']) / 2
            here = _at(r, mid)
            near = sorted(long_, key=lambda o: _at(o, mid))
            pos = [_at(o, mid) for o in near]
            below = [o for o, q in zip(near, pos) if q <= here]
            above = [o for o, q in zip(near, pos) if q > here]
            if below and above:
                lo_r, hi_r = below[-1], above[0]
                q0, q1 = _at(lo_r, mid), _at(hi_r, mid)
                w = (here - q0) / (q1 - q0) if q1 > q0 else 0.5
                (a0, b0), (a1, b1) = _poly(lo_r), _poly(hi_r)
                a, b = a0 + w * (a1 - a0), b0 + w * (b1 - b0)
                reach = (min(lo_r.get('curve_lo', lo_r['lo']), hi_r.get('curve_lo', hi_r['lo'])),
                         max(lo_r.get('curve_hi', lo_r['hi']), hi_r.get('curve_hi', hi_r['hi'])))
            else:
                o = below[-1] if below else above[0]
                a, b = _poly(o)
                reach = (o.get('curve_lo', o['lo']), o.get('curve_hi', o['hi']))
            c = here - a * mid ** 2 - b * mid
            r = {**r, 'bend': a, 't0': mid, 'slope': b + 2 * a * mid, 'offset': c - a * mid ** 2,
                 'curve_lo': reach[0], 'curve_hi': reach[1]}
        out.append(r)
    return out


def _cross(h, v):
    """Intersection of horizontal y = h(x) and vertical x = v(y): the straight-line answer, then a few
    fixed-point steps for bent rulings (both slopes are small, so it converges at once)."""
    a, b, c, d = h['slope'], h['offset'], v['slope'], v['offset']
    x = (c * b + d) / (1 - c * a)
    if h.get('bend') or v.get('bend'):
        for _ in range(4):
            x = _at(v, _at(h, x))
    return x, _at(h, x)


def _touches(h, v):
    """Letter stems in a tight table row come close to both rulings but stop a few px short; rulings meet."""
    x, y = _cross(h, v)
    return h['lo'] - CROSS_TOL <= x <= h['hi'] + CROSS_TOL and v['lo'] - V_END_TOL <= y <= v['hi'] + V_END_TOL


def _spans(v, top, bottom):
    """A column ruling runs from the table's top border to its bottom border (ends within V_END_TOL)."""
    y_top, y_bottom = _cross(top, v)[1], _cross(bottom, v)[1]
    x_top, x_bottom = _cross(top, v)[0], _cross(bottom, v)[0]
    return (v['lo'] <= y_top + V_END_TOL and v['hi'] >= y_bottom - V_END_TOL
            and top['lo'] - CROSS_TOL <= x_top <= top['hi'] + CROSS_TOL
            and bottom['lo'] - CROSS_TOL <= x_bottom <= bottom['hi'] + CROSS_TOL)


def _ends_at(v, rows, y):
    """True when the vertical ruling's end y lies on one of the rows (within V_END_TOL)."""
    return any(abs(_cross(h, v)[1] - y) <= V_END_TOL and _touches(h, v) for h in rows)


HEADER_REACH = 3.5               # a header ruling sits at most this many body-row heights above the top border
HEADER_COLS = 0.6                # ... and this share of the column rulings reach it
DUP_SHARE = 0.35                 # rulings closer than this share of the median spacing are one ruling ...
DUP_MAX = 20.0                   # ... but never more than this many px apart
SOLID_SHARE = 0.8                # share of a row's stretch of a column ruling that must be ink
SOLID_ROWS = 0.5                 # share of its rows in which an inner column ruling must be solid
SOLID_SHIFT = 6                  # px: a straight fit of a ruling on a curved page may sit this far off the ink


def _median_gap(rules, t):
    pos = sorted(_at(r, t) for r in rules)
    gaps = [b - a for a, b in zip(pos[:-1], pos[1:]) if b - a > JOIN_TOL]
    return float(np.median(gaps)) if gaps else 0.0


def _dedupe(rules, t, curved=False):
    """Pieces of one ruling that a curved page shifted a few px apart (too far for _join) become one ruling,
    else they make a sliver row or column. The tolerance follows the table's own row/column spacing."""
    gap = _median_gap(rules, t)
    tol = min(DUP_MAX, DUP_SHARE * gap) if gap else JOIN_TOL
    return [_bent(r) for r in _join(rules, max(JOIN_TOL, tol), curved)] if tol > JOIN_TOL else rules


def _header_ruling(hs, free_h, top, rows, cols, left, right):
    """A full-width ruling above the top border that the outer column rulings reach: the table's real top
    border when the header row holds column groups (10/4/Chu under one heading). Their sub-column rulings
    start inside the header, so the border pair search ends the table under the header."""
    mid = (left + right) / 2
    row_pos = sorted(_at(h, mid) for h in rows)
    body = float(np.median(np.diff(row_pos))) if len(row_pos) > 1 else 0.0
    outer = [min(cols, key=lambda v: _at(v, _at(top, mid))), max(cols, key=lambda v: _at(v, _at(top, mid)))]
    best = None
    for i in free_h:
        h = hs[i]
        dist = _at(top, mid) - _at(h, mid)
        if not (0.6 * body <= dist <= HEADER_REACH * body):
            continue
        if h['lo'] > left + CROSS_TOL + 0.05 * (right - left) or h['hi'] < right - CROSS_TOL - 0.05 * (right - left):
            continue
        reach = [v for v in cols if _touches(h, v) and v['lo'] <= _cross(h, v)[1] + 2 * V_END_TOL]
        outer_reach = sum(any(v is o for v in reach) for o in outer)
        # both outer rulings, or most columns and one outer ruling (the other bent away on a curved page)
        if outer_reach == 2 or (outer_reach == 1 and len(reach) >= HEADER_COLS * len(cols)):
            if best is None or dist < best[0]:
                best = (dist, i)
    return None if best is None else best[1]


def _components(hs, vs):
    """Tables as (horizontal rulings, vertical rulings).

    Letter stems of digits lined up over several rows can join into a long vertical stroke, and a stamp or a
    signature can add stray strokes, so crossings alone are not enough:
    - border: the pair of horizontal rulings (top, bottom) with the most vertical-ruling length between them,
      at least two verticals running from top to bottom; a header ruling above it that the outer columns
      reach moves the top border up (_header_ruling);
    - rows: horizontal rulings between top and bottom that reach a column ruling (a faint inner ruling is
      often found only in part; the border test in _grid decides spans);
    - columns that exist only in some rows (split header, sub-columns): a vertical ruling whose both ends sit
      on rulings (an end past a border counts as on it: stems below a table join the ruling) and that reaches
      a border or runs solid through its rows (checked in _solid_columns), which letter stems do not.
    """
    hs = sorted(hs, key=lambda r: _at(r, (r['lo'] + r['hi']) / 2))
    free_h, free_v = set(range(len(hs))), set(range(len(vs)))
    out = []
    while True:
        best = None
        for a in sorted(free_h):
            for b in sorted(free_h):
                if b <= a:
                    continue
                cols = [j for j in free_v if _spans(vs[j], hs[a], hs[b])]
                gap = abs(_at(hs[b], 0.0) - _at(hs[a], 0.0))
                key = (len(cols) * gap, len(cols))
                if len(cols) >= 2 and (best is None or key > best[0]):
                    best = (key, a, b, cols)
        if best is None:
            return sorted(out, key=lambda t: _at(t[0][0], 0.0))
        _key, a, b, cols = best
        left = min(_at(vs[j], 0.0) for j in cols)
        right = max(_at(vs[j], 0.0) for j in cols)

        def rows_between(top, bottom):
            found = []
            for i in sorted(free_h):
                h = hs[i]
                mid_x = (h['lo'] + h['hi']) / 2
                inside = _at(hs[top], mid_x) - V_END_TOL <= _at(h, mid_x) <= _at(hs[bottom], mid_x) + V_END_TOL
                crossing = sum(_touches(h, vs[j]) for j in cols)
                if inside and crossing >= 1 and h['hi'] > left and h['lo'] < right:
                    found.append(i)
            return found
        rows = rows_between(a, b)
        while True:
            up = _header_ruling(hs, free_h - set(rows), hs[a], [hs[i] for i in rows], [vs[j] for j in cols],
                                left, right)
            if up is None:
                break
            a = up
            rows = rows_between(a, b)
        row_rules = [hs[i] for i in rows]
        for j in sorted(free_v - set(cols)):
            v = vs[j]
            x = _at(v, (v['lo'] + v['hi']) / 2)
            if not left < x < right:
                continue
            ys = sorted(_cross(h, v)[1] for h in row_rules if _touches(h, v) or h is hs[a] or h is hs[b])
            covered = any(y0 >= v['lo'] - V_END_TOL and y1 <= v['hi'] + V_END_TOL for y0, y1 in zip(ys[:-1], ys[1:]))
            if covered:
                cols.append(j)
        free_h -= set(rows) | {a, b}
        free_v -= set(cols)
        width = right - left
        height = abs(_at(hs[b], (left + right) / 2) - _at(hs[a], (left + right) / 2))
        mid_x, mid_y = (left + right) / 2, (_at(hs[a], (left + right) / 2) + _at(hs[b], (left + right) / 2)) / 2
        row_rules = [_clip(h, left - CROSS_TOL, right + CROSS_TOL) for h in row_rules]
        col_rules = [_clip(v, _cross(hs[a], v)[1] - V_END_TOL, _cross(hs[b], v)[1] + V_END_TOL)
                     for v in (vs[j] for j in cols)]
        row_rules = _straighten(_dedupe(_straighten(row_rules, width), mid_x), width)
        col_rules = _straighten(_dedupe(_straighten(col_rules, height), mid_y), height)
        row_rules = _reshape(_dedupe(_curved(row_rules, width), mid_x, curved=True), width)
        col_rules = _reshape(_dedupe(_curved(col_rules, height), mid_y, curved=True), height)
        out.append((row_rules, col_rules))


def _curved(rules, span):
    """The table's rulings refitted as curves on their own pixels, short pieces then taking the shape of the
    long rulings beside them. Only positions change: which rulings form the table was decided on straight
    fits, which join broken pieces more reliably."""
    return _reshape([_rule(r['t'], r['p'], True, r['lo'], r['hi']) for r in rules], span)


def _clip(rule, lo, hi):
    """The part of a ruling inside the table, refitted. Letter stems above or below a table join its column
    rulings in the morphology mask and tilt a fit over the whole stroke."""
    keep = (rule['t'] >= lo) & (rule['t'] <= hi)
    if keep.sum() < 10 or keep.all():
        return rule
    return _bent(_rule(rule['t'][keep], rule['p'][keep]))


def _pixels(img, xs, ys):
    """img values at rounded, clamped (x, y) (numpy rounds half to even, as round() does)."""
    h, w = img.shape[:2]
    return img[np.clip(np.rint(ys).astype(int), 0, h - 1), np.clip(np.rint(xs).astype(int), 0, w - 1)]


def _ink_share(mask, points):
    if not len(points):
        return 0.0
    pts = np.asarray(points, float)
    return float(np.mean(_pixels(mask, pts[:, 0], pts[:, 1]) > 0))


def _dark_share(gray, points, normal):
    """Share of points where the ruling position is darker than the paper on both sides (faint grey rules)."""
    if not len(points):
        return 0.0
    pts = np.asarray(points, float)
    nx, ny = normal

    def value(k):
        return _pixels(gray, pts[:, 0] + nx * k, pts[:, 1] + ny * k).astype(float)
    line = np.min([value(k) for k in range(-3, 4)], axis=0)
    before = (value(-8) + value(-7)) / 2              # median of two values
    after = (value(7) + value(8)) / 2
    return float(np.mean((before - line >= DARK_DELTA) & (after - line >= DARK_DELTA)))


def _shifted_share(mask, points, normal, step):
    nx, ny = normal
    return max(_ink_share(mask, [(x + nx * k, y + ny * k) for x, y in points])
               for k in range(-SOLID_SHIFT, SOLID_SHIFT + 1, step))


def _separated(mask, gray, points, normal, ink=None):
    """A ruling crosses the border between two slots. Searched within SOLID_SHIFT px across: a straight fit of
    a ruling made of shifted pieces (curved page) runs a few px off the ink. With the raw ink mask the stretch
    must also be mostly unbroken ink: the morphology mask closes the gap between a ruling's end and the letter
    stems of a group heading above it ("THANG DIEM" over 10/4/Chu), which is not a ruling."""
    if _dark_share(gray, points, normal) >= SEPARATOR_DARK:
        return True
    if _shifted_share(mask, points, normal, 2) < SEPARATOR_INK:
        return False
    return ink is None or _shifted_share(ink, points, normal, 1) >= SEPARATOR_RAW


def _solid_share(ink, v, y0, y1):
    """Share of a vertical ruling's stretch from y0 to y1 (ends left out) that is ink, at the best offset
    within SOLID_SHIFT px. `ink` is already widened by a few px across."""
    h, w = ink.shape
    ys = np.arange(y0 + 0.15 * (y1 - y0), y1 - 0.15 * (y1 - y0), 1.5)
    if len(ys) == 0:
        return 0.0
    xs = np.rint(_at(v, ys)).astype(int)
    rows = np.clip(np.rint(ys).astype(int), 0, h - 1)
    return max(float(np.mean(ink[rows, np.clip(xs + dx, 0, w - 1)] > 0)) for dx in range(-SOLID_SHIFT, SOLID_SHIFT + 1))


def _solid_columns(hs, vs, ink):
    """Inner column rulings must be drawn lines: solid through at least SOLID_ROWS of the rows they cover
    (and through two rows at least when it reaches neither border).
    Letter stems lined up down a page join into a long vertical stroke in the morphology mask, but along it
    the ink has gaps between text lines and inside cells."""
    keep = [vs[0]]
    for v in vs[1:-1]:
        spanned = solid = 0
        for h0, h1 in zip(hs[:-1], hs[1:]):
            y0, y1 = _cross(h0, v)[1], _cross(h1, v)[1]
            if not v['lo'] - V_END_TOL <= (y0 + y1) / 2 <= v['hi'] + V_END_TOL:
                continue
            spanned += 1
            solid += int(_solid_share(ink, v, y0, y1) >= SOLID_SHARE)
        # a ruling off both borders needs two solid rows: stacked letters of a narrow header cell
        # ("SO / TIN / CHI") line up within one row
        bordered = v['lo'] <= _cross(hs[0], v)[1] + V_END_TOL or v['hi'] >= _cross(hs[-1], v)[1] - V_END_TOL
        need = SOLID_ROWS * spanned if bordered else max(min(2, len(hs) - 1), SOLID_ROWS * spanned)
        if spanned and solid >= need:
            keep.append(v)
    return keep + [vs[-1]]


def _grid(hs, vs, hmask, vmask, gray, ink=None):
    mid_x = np.mean([(v['lo'] + v['hi']) / 2 for v in vs])
    hs = sorted(hs, key=lambda r: _at(r, mid_x))
    mid_y = np.mean([_at(h, mid_x) for h in hs])
    vs = sorted(vs, key=lambda r: _at(r, mid_y))
    if ink is not None and len(vs) > 2:
        vs = _solid_columns(hs, vs, ink)
    corners = [[_cross(h, v) for v in vs] for h in hs]
    rows, cols = len(hs) - 1, len(vs) - 1

    def border(p, q):                            # sample points strictly between two crossings
        return [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in np.linspace(0.2, 0.8, 13)]
    # open_right[r][c]: no ruling between slot (r, c) and (r, c+1); open_down[r][c]: none between (r, c), (r+1, c)
    open_right = [[not _separated(vmask, gray, border(corners[r][c + 1], corners[r + 1][c + 1]), (1, 0), ink)
                   for c in range(cols - 1)] for r in range(rows)]
    open_down = [[not _separated(hmask, gray, border(corners[r + 1][c], corners[r + 1][c + 1]), (0, 1), ink)
                  for c in range(cols)] for r in range(rows - 1)]
    owner = [[None] * cols for _ in range(rows)]
    cells, status = [], 'valid'
    for r in range(rows):
        for c in range(cols):
            if owner[r][c] is not None:
                continue
            colspan = 1
            while c + colspan < cols and open_right[r][c + colspan - 1] and owner[r][c + colspan] is None:
                colspan += 1
            rowspan = 1
            while (r + rowspan < rows and all(open_down[r + rowspan - 1][k] for k in range(c, c + colspan))
                   and all(owner[r + rowspan][k] is None for k in range(c, c + colspan))):
                rowspan += 1
            # a merged block must be a clean rectangle: no ruling inside it, no gap out of it
            inner_ok = all(open_right[rr][k] for rr in range(r, r + rowspan) for k in range(c, c + colspan - 1)) and \
                all(open_down[rr][k] for rr in range(r, r + rowspan - 1) for k in range(c, c + colspan))
            if not inner_ok:
                status, rowspan, colspan = 'needs_review', 1, 1
            for rr in range(r, r + rowspan):
                for k in range(c, c + colspan):
                    owner[rr][k] = len(cells)
            pts = [corners[r][c], corners[r][c + colspan], corners[r + rowspan][c], corners[r + rowspan][c + colspan]]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            cells.append({'row': r, 'col': c, 'rowspan': rowspan, 'colspan': colspan,
                          'bbox': [min(xs), min(ys), max(xs), max(ys)],
                          'quad': [list(corners[r][c]), list(corners[r][c + colspan]),
                                   list(corners[r + rowspan][c + colspan]), list(corners[r + rowspan][c])]})
    every = [p for row in corners for p in row]
    bbox = [min(p[0] for p in every), min(p[1] for p in every), max(p[0] for p in every), max(p[1] for p in every)]
    return {'bbox': bbox, 'rows': rows, 'cols': cols, 'status': status, 'cells': cells,
            'h_rules': hs, 'v_rules': vs, 'owner': owner}


def find_tables(img_bgr: np.ndarray) -> list:
    """Ruled tables, top to bottom: [{bbox, rows, cols, status, cells[{row, col, rowspan, colspan, bbox, quad}],
    h_rules, v_rules, owner}]. Coordinates are those of img_bgr."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY) if img_bgr.ndim == 3 else img_bgr
    hmask, vmask = _masks(gray)
    ink = cv2.dilate(_ink(gray), np.ones((1, 3), np.uint8))
    width = gray.shape[1]
    hs = _segments(hmask, 0, MIN_RULE_FRACTION * width)
    vs = _segments(vmask, 1, 0.5 * MIN_RULE_FRACTION * width)
    tables = [_grid(h, v, hmask, vmask, gray, ink) for h, v in _components(hs, vs)]
    tables = [t for t in tables if t['rows'] * t['cols'] >= 2]
    for table in tables:
        x0, y0, x1, y1 = table['bbox']
        for cell in table['cells']:                # rounding may push a cell edge past the table edge
            a, b, c, d = cell['bbox']
            cell['bbox'] = [max(x0, a), max(y0, b), min(x1, c), min(y1, d)]
    return sorted(tables, key=lambda t: t['bbox'][1])


def _slot(table, x, y):
    """Grid slot (row, col) holding point (x, y), or None outside the table."""
    hs, vs = table['h_rules'], table['v_rules']
    above = [_at(h, x) <= y for h in hs]
    left = [_at(v, y) <= x for v in vs]
    if not above[0] or above[-1] or not left[0] or left[-1]:
        return None
    return sum(above) - 1, sum(left) - 1


def assign_lines(tables: list, boxes: list) -> list:
    """For each line box: (table_index, cell_index, straddle) or None. The line goes to the cell under its
    centre; straddle is True when the box reaches well across a ruling that separates cells on that row/column."""
    out = []
    for x0, y0, x1, y1 in boxes:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hit = None
        for t_index, table in enumerate(tables):
            slot = _slot(table, cx, cy)
            if slot is None:
                continue
            r, c = slot
            cell_index = table['owner'][r][c]
            cell = table['cells'][cell_index]
            straddle = False
            width, height = x1 - x0, y1 - y0
            for k, v in enumerate(table['v_rules'][1:-1], start=1):
                if cell['col'] < k < cell['col'] + cell['colspan']:
                    continue                       # inside a merged cell there is no ruling to cross
                x = _at(v, cy)
                if x0 + 0.2 * width < x < x1 - 0.2 * width:
                    straddle = True
            for k, h in enumerate(table['h_rules'][1:-1], start=1):
                if cell['row'] < k < cell['row'] + cell['rowspan']:
                    continue
                y = _at(h, cx)
                if y0 + 0.35 * height < y < y1 - 0.35 * height:
                    straddle = True
            hit = (t_index, cell_index, straddle)
            break
        out.append(hit)
    return out


def public(table: dict) -> dict:
    """The part of a table that goes into the page result (JSON-safe, no fitted rulings)."""
    return {'bbox': [round(v, 2) for v in table['bbox']], 'rows': table['rows'], 'cols': table['cols'],
            'status': table['status'],
            'cells': [{key: cell[key] for key in ('row', 'col', 'rowspan', 'colspan')} |
                      {'bbox': [round(v, 2) for v in cell['bbox']]} for cell in table['cells']]}


MAX_EMPTY_COLUMNS = 0.34          # share of grid columns with no text at all
MAX_STRADDLE = 0.25               # share of the table's lines that run across a cell ruling


MAX_MERGED_SLOTS = 0.5           # share of grid slots inside merged cells


def _cell(table, r, c, rowspan, colspan):
    hs, vs = table['h_rules'], table['v_rules']
    corners = [_cross(hs[r], vs[c]), _cross(hs[r], vs[c + colspan]),
               _cross(hs[r + rowspan], vs[c + colspan]), _cross(hs[r + rowspan], vs[c])]
    xs, ys = [p[0] for p in corners], [p[1] for p in corners]
    x0, y0, x1, y1 = table['bbox']
    return {'row': r, 'col': c, 'rowspan': rowspan, 'colspan': colspan,
            'bbox': [max(x0, min(xs)), max(y0, min(ys)), min(x1, max(xs)), min(y1, max(ys))],
            'quad': [list(p) for p in corners]}


def split_by_lines(table: dict, boxes: list) -> dict:
    """Undo merges that the text contradicts: when the lines inside a merged cell sit in different grid rows
    (or columns), a faint ruling was missed there, so the cell is split along that direction. A genuine merged
    cell holding several wrapped lines would also be split; accepted for this heuristic slice."""
    used = {}
    for x0, y0, x1, y1 in boxes:
        slot = _slot(table, (x0 + x1) / 2, (y0 + y1) / 2)
        if slot is not None:
            used.setdefault(table['owner'][slot[0]][slot[1]], set()).add(slot)
    cells = []
    for index, cell in enumerate(table['cells']):
        slots = used.get(index, set())
        split_rows = cell['rowspan'] > 1 and len({r for r, _ in slots}) >= 2
        split_cols = cell['colspan'] > 1 and len({c for _, c in slots}) >= 2
        if not (split_rows or split_cols):
            cells.append(cell)
            continue
        rows = [(r, 1) for r in range(cell['row'], cell['row'] + cell['rowspan'])] if split_rows             else [(cell['row'], cell['rowspan'])]
        cols = [(c, 1) for c in range(cell['col'], cell['col'] + cell['colspan'])] if split_cols             else [(cell['col'], cell['colspan'])]
        cells += [_cell(table, r, c, rs, cs) for r, rs in rows for c, cs in cols]
    cells.sort(key=lambda c: (c['row'], c['col']))
    owner = [[None] * table['cols'] for _ in range(table['rows'])]
    for index, cell in enumerate(cells):
        for r in range(cell['row'], cell['row'] + cell['rowspan']):
            for c in range(cell['col'], cell['col'] + cell['colspan']):
                owner[r][c] = index
    return {**table, 'cells': cells, 'owner': owner}


def accept(table: dict, index: int, placed: list) -> tuple:
    """(keep, reason). A grid that does not fit its text is dropped and its lines stay paragraphs: a wrong
    Word table is worse than plain text. Typical causes: a curved page (rulings bend between columns),
    letter stems or stamp strokes read as rulings."""
    if table['status'] != 'valid':
        return False, 'inconsistent_spans'
    if table['cols'] < 2 or table['rows'] * table['cols'] < 4:
        return False, 'too_small'
    merged = sum(c['rowspan'] * c['colspan'] for c in table['cells'] if c['rowspan'] * c['colspan'] > 1)
    if merged / (table['rows'] * table['cols']) > MAX_MERGED_SLOTS:
        return False, 'too_many_merges'
    mine = [hit for hit in placed if hit is not None and hit[0] == index]
    if not mine:
        return True, ''                            # an empty ruled grid (a form) is still a table
    used = set()
    for _t, cell_index, _s in mine:
        cell = table['cells'][cell_index]
        used.update(range(cell['col'], cell['col'] + cell['colspan']))
    if (table['cols'] - len(used)) / table['cols'] > MAX_EMPTY_COLUMNS:
        return False, 'empty_columns'
    if sum(1 for hit in mine if hit[2]) / len(mine) > MAX_STRADDLE:
        return False, 'lines_cross_cells'
    return True, ''
