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
DARK_DELTA = 12                   # grey levels: a faint ruling is at least this much darker than the paper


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


def _segments(mask, axis, min_len):
    """Fitted rulings: dict(slope, offset, lo, hi), position = slope*t + offset for t in [lo, hi].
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
        out.append({'slope': float(slope), 'offset': float(offset), 'lo': float(t.min()), 'hi': float(t.max()),
                    't': t[::step], 'p': p[::step]})
    return _join(out)


def _at(rule, t):
    return rule['slope'] * t + rule['offset']


def _length(rule):
    return rule['hi'] - rule['lo']


def _join(rules):
    """Merge collinear pieces (a ruling broken by a merged cell or a faint stretch) into one ruling.
    The shorter piece's slope is unreliable, so the test uses the longer piece's line at the shorter's centre."""
    rules = sorted(rules, key=_length, reverse=True)
    merged = []
    for rule in rules:
        mid = (rule['lo'] + rule['hi']) / 2
        for other in merged:
            if abs(_at(other, mid) - _at(rule, mid)) <= JOIN_TOL:
                other['t'] = np.concatenate([other['t'], rule['t']])
                other['p'] = np.concatenate([other['p'], rule['p']])
                slope, offset = np.polyfit(other['t'], other['p'], 1)   # refit on every piece's pixels
                other['slope'], other['offset'] = float(slope), float(offset)
                other['lo'], other['hi'] = min(other['lo'], rule['lo']), max(other['hi'], rule['hi'])
                break
        else:
            merged.append(dict(rule))
    return merged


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


def _cross(h, v):
    """Intersection of horizontal y = a*x + b and vertical x = c*y + d."""
    a, b, c, d = h['slope'], h['offset'], v['slope'], v['offset']
    x = (c * b + d) / (1 - c * a)
    return x, a * x + b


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


def _components(hs, vs):
    """Tables as (horizontal rulings, vertical rulings).

    Letter stems of digits lined up over several rows can join into a long vertical stroke, and a stamp or a
    signature can add stray strokes, so crossings alone are not enough:
    - border: the pair of horizontal rulings (top, bottom) with the most vertical-ruling length between them,
      at least two verticals running from top to bottom;
    - rows: horizontal rulings between top and bottom that reach a column ruling (a faint inner ruling is
      often found only in part; the border test in _grid decides spans);
    - columns that exist only in some rows (split header): a vertical ruling from one border to an inner row.
      Its both ends sit on rulings, which letter stems do not.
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
        rows = []
        for i in sorted(free_h):
            h = hs[i]
            mid_x = (h['lo'] + h['hi']) / 2
            inside = _at(hs[a], mid_x) - V_END_TOL <= _at(h, mid_x) <= _at(hs[b], mid_x) + V_END_TOL
            crossing = sum(_touches(h, vs[j]) for j in cols)
            if inside and crossing >= 1 and h['hi'] > left and h['lo'] < right:
                rows.append(i)
        row_rules = [hs[i] for i in rows]
        for j in sorted(free_v - set(cols)):
            v = vs[j]
            x = _at(v, (v['lo'] + v['hi']) / 2)
            if not left < x < right:
                continue
            top_end, bottom_end = _ends_at(v, row_rules, v['lo']), _ends_at(v, row_rules, v['hi'])
            reaches = _ends_at(v, [hs[a]], v['lo']) or _ends_at(v, [hs[b]], v['hi'])
            if top_end and bottom_end and reaches:
                cols.append(j)
        free_h -= set(rows) | {a, b}
        free_v -= set(cols)
        width = right - left
        height = abs(_at(hs[b], (left + right) / 2) - _at(hs[a], (left + right) / 2))
        out.append((_straighten(row_rules, width), _straighten([vs[j] for j in cols], height)))


def _ink_share(mask, points):
    h, w = mask.shape
    hits = [mask[min(h - 1, max(0, int(round(y)))), min(w - 1, max(0, int(round(x))))] > 0 for x, y in points]
    return sum(hits) / max(1, len(hits))


def _dark_share(gray, points, normal):
    """Share of points where the ruling position is darker than the paper on both sides (faint grey rules)."""
    h, w = gray.shape
    nx, ny = normal

    def value(x, y):
        return float(gray[min(h - 1, max(0, int(round(y)))), min(w - 1, max(0, int(round(x))))])
    hits = 0
    for x, y in points:
        line = min(value(x + nx * k, y + ny * k) for k in range(-3, 4))
        sides = [value(x + nx * k, y + ny * k) for k in (-8, -7, 7, 8)]
        hits += bool(np.median(sides[:2]) - line >= DARK_DELTA and np.median(sides[2:]) - line >= DARK_DELTA)
    return hits / max(1, len(points))


def _separated(mask, gray, points, normal):
    return _ink_share(mask, points) >= SEPARATOR_INK or _dark_share(gray, points, normal) >= SEPARATOR_DARK


def _grid(hs, vs, hmask, vmask, gray):
    mid_x = np.mean([(v['lo'] + v['hi']) / 2 for v in vs])
    hs = sorted(hs, key=lambda r: _at(r, mid_x))
    mid_y = np.mean([_at(h, mid_x) for h in hs])
    vs = sorted(vs, key=lambda r: _at(r, mid_y))
    corners = [[_cross(h, v) for v in vs] for h in hs]
    rows, cols = len(hs) - 1, len(vs) - 1

    def border(p, q):                            # sample points strictly between two crossings
        return [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in np.linspace(0.2, 0.8, 13)]
    # open_right[r][c]: no ruling between slot (r, c) and (r, c+1); open_down[r][c]: none between (r, c), (r+1, c)
    open_right = [[not _separated(vmask, gray, border(corners[r][c + 1], corners[r + 1][c + 1]), (1, 0))
                   for c in range(cols - 1)] for r in range(rows)]
    open_down = [[not _separated(hmask, gray, border(corners[r + 1][c], corners[r + 1][c + 1]), (0, 1))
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
    width = gray.shape[1]
    hs = _segments(hmask, 0, MIN_RULE_FRACTION * width)
    vs = _segments(vmask, 1, 0.5 * MIN_RULE_FRACTION * width)
    tables = [_grid(h, v, hmask, vmask, gray) for h, v in _components(hs, vs)]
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
