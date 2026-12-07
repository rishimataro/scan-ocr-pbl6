"""Page structure from PP-DocLayoutV3 (regions, reading order) and the RT-DETR-L wired-table cell detector (T093).

The models run in a persistent .venv-paddle worker (src/structure_worker.py), reached through the same stdin/stdout
protocol as the line detector. They give geometry and labels only: every line, cell and region is read by the
user's VietOCR. Here:
  * grid_from_cells: detected cell boxes -> a table in the format of adapters/tables.py (rows, cols, merged cells,
    fitted row/column rulings, slot owner), so assign_lines / accept / public work on it unchanged;
  * split_across_cells: a detected text line that runs across a cell border is cut there, to be read again;
  * region_of: the layout region under each line's centre.
"""
from __future__ import annotations

import numpy as np

from . import tables as table_adapter
from .text_detector import TextDetector

FIGURE_LABELS = ('image', 'chart', 'seal')         # regions kept as pictures; their lines leave the text flow
HEADING_LABELS = {'doc_title': 1, 'paragraph_title': 2}
EDGE_TOL = 0.35          # edges closer than this share of a small cell (25th percentile) are one ruling
EDGE_SAMPLES = 5         # points taken along every cell edge for the ruling fit
MAX_DROPPED = 0.10       # share of detected cells the grid cannot place before the table needs review ...
MAX_FILLED = 0.15        # ... or share of grid slots no detected cell covers
MIN_PLACED = 0.5         # under this share of detected cells placed, the grid is dropped (lines stay text)


def _cluster(values, tol):
    order = np.argsort(values)
    groups, current = [], [order[0]]
    for a, b in zip(order, order[1:]):
        if values[b] - values[a] > tol:
            groups.append(np.array(current))
            current = []
        current.append(b)
    groups.append(np.array(current))
    return groups


TILT_MAX = 0.06          # steepest tilt searched (px per px): about 3.4 degrees
BEND_MAX_SHARE = 0.06    # strongest bend searched: sagitta as a share of the span


def _shape(pos, along, tol):
    """Tilt and bend shared by all rulings of one direction, as (a, b, centre): offset(t) = a*(t-c) + b*(t-c)^2.
    Found by a grid search for the shape that stacks the edge positions into the sharpest peaks: on a turned
    or curled photo one row's edges spread wider than the gap between rows, so plain grouping chains rows."""
    centre = (float(along.min()) + float(along.max())) / 2
    half = max(float(np.ptp(along)) / 2, 1.0)
    bin_width = max(tol / 2, 1.0)
    b_max = BEND_MAX_SHARE * 2 / half                  # sagitta b*half^2 up to BEND_MAX_SHARE of the span

    def score(a, b):
        off = a * (along - centre) + b * (along - centre) ** 2
        moved = pos - off
        counts = np.bincount(np.floor((moved - moved.min()) / bin_width).astype(int))
        return float(np.sum(counts.astype(float) ** 2))
    best = (score(0.0, 0.0), 0.0, 0.0)
    for a in np.linspace(-TILT_MAX, TILT_MAX, 61):
        for b in np.linspace(-b_max, b_max, 21):
            value = score(a, b)
            if value > best[0] * 1.02:            # a clearly sharper stack, not noise
                best = (value, float(a), float(b))
    return best[1], best[2], centre


def _offset(shape, t):
    a, b, c = shape
    t = np.asarray(t, float) - c
    return a * t + b * t ** 2


def _edge_points(boxes, row_shape, col_shape):
    """Points on the rulings under every box. A detector box is axis-aligned around a turned or curled cell, so
    its top is the highest point of the top ruling: the ruling there is top + shape(x) - min shape over the box
    (and the same for the other sides). Also -> for each point, its box and side (0 top/left, 1 bottom/right)."""
    hy, hx, vx, vy, h_who, v_who = [], [], [], [], [], []
    for index, (x0, y0, x1, y1) in enumerate(boxes):
        xs = np.linspace(x0, x1, max(EDGE_SAMPLES, int((x1 - x0) // 40) + 2))
        ys = np.linspace(y0, y1, max(EDGE_SAMPLES, int((y1 - y0) // 40) + 2))
        sx, sy = _offset(row_shape, xs), _offset(col_shape, ys)
        hx += [*xs, *xs]
        hy += [*(y0 + sx - sx.min()), *(y1 - (sx.max() - sx))]
        h_who += [(index, 0)] * len(xs) + [(index, 1)] * len(xs)
        vy += [*ys, *ys]
        vx += [*(x0 + sy - sy.min()), *(x1 - (sy.max() - sy))]
        v_who += [(index, 0)] * len(ys) + [(index, 1)] * len(ys)
    return np.array(hy), np.array(hx), np.array(vx), np.array(vy), np.array(h_who), np.array(v_who)


def _split_both_sides(moved, group, who):
    """A ruling cannot hold both the near and the far edge of one cell (T100, IMG_3032: a 33 px column whose edges
    wander chained into one ruling). Such a group is cut at its widest gap, again until no cell straddles."""
    if len(group) < 2 or who is None:
        return [group]
    sides = {}
    for box, side in who[group]:
        sides.setdefault(int(box), set()).add(int(side))
    if not any(len(v) == 2 for v in sides.values()):
        return [group]
    order = group[np.argsort(moved[group])]
    k = int(np.argmax(np.diff(moved[order]))) + 1
    return _split_both_sides(moved, order[:k], who) + _split_both_sides(moved, order[k:], who)


def _rulings(pos, along, tol, shape, who=None):
    """Group edge points (position across the ruling, coordinate along it) into fitted rulings, once the shape
    every ruling shares is taken out. `who`: (box, side) of each point, to split a group holding both edges of
    one cell."""
    rules = []
    moved = pos - _offset(shape, along)
    groups = [part for g in _cluster(moved, tol) for part in _split_both_sides(moved, g, who)]
    for g in groups:
        t, p = along[g].astype(float), pos[g].astype(float)
        rules.append(table_adapter._rule(t, p, True, float(t.min()), float(t.max())))
    return rules


def _corrected(box, row_shape, col_shape):
    """(top, bottom) of the box on its rulings at its centre column, (left, right) at its centre row."""
    x0, y0, x1, y1 = box
    sx, sy = _offset(row_shape, np.linspace(x0, x1, 9)), _offset(col_shape, np.linspace(y0, y1, 9))
    mx, my = float(_offset(row_shape, (x0 + x1) / 2)), float(_offset(col_shape, (y0 + y1) / 2))
    return y0 + mx - sx.min(), y1 - (sx.max() - mx), x0 + my - sy.min(), x1 - (sy.max() - my)


def _nearest(rules, at, value):
    return int(np.argmin([abs(table_adapter._at(r, at) - value) for r in rules]))


def grid_from_cells(cells):
    """Detected cells [[x0, y0, x1, y1, score], ...] -> table dict as adapters/tables.find_tables returns, or None
    when they do not make a grid of at least 2 slots. Slots no cell covers become single cells; a cell that
    overlaps slots already taken (a duplicate) is dropped."""
    if len(cells) < 2:
        return None
    boxes = np.array([c[:4] for c in cells], float)
    scores = np.array([c[4] if len(c) > 4 else 1.0 for c in cells], float)
    heights, widths = boxes[:, 3] - boxes[:, 1], boxes[:, 2] - boxes[:, 0]
    tol_y = max(4.0, EDGE_TOL * float(np.percentile(heights, 25)))
    tol_x = max(4.0, EDGE_TOL * float(np.percentile(widths, 25)))
    narrow_w, narrow_h = widths <= 2 * np.median(widths), heights <= 2 * np.median(heights)
    cx_all, cy_all = (boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2
    row_shape = _shape(np.concatenate([boxes[narrow_w, 1], boxes[narrow_w, 3]]),
                       np.concatenate([cx_all[narrow_w]] * 2), tol_y)
    col_shape = _shape(np.concatenate([boxes[narrow_h, 0], boxes[narrow_h, 2]]),
                       np.concatenate([cy_all[narrow_h]] * 2), tol_x)
    hy, hx, vx, vy, _h_who, v_who = _edge_points(boxes, row_shape, col_shape)
    # only columns are split (T100): splitting rows gave worse grids where a bad flattening fans the rows (3033)
    hs = _rulings(hy, hx, tol_y, row_shape)
    vs = _rulings(vx, vy, tol_x, col_shape, v_who)
    mid_x, mid_y = float(np.mean(hx)), float(np.mean(vy))
    hs.sort(key=lambda r: table_adapter._at(r, mid_x))
    vs.sort(key=lambda r: table_adapter._at(r, mid_y))
    rows, cols = len(hs) - 1, len(vs) - 1
    if rows < 1 or cols < 1 or rows * cols < 2:
        return None
    corners = [table_adapter._cross(h, v) for h in (hs[0], hs[-1]) for v in (vs[0], vs[-1])]
    table = {'bbox': [min(p[0] for p in corners), min(p[1] for p in corners),
                      max(p[0] for p in corners), max(p[1] for p in corners)],
             'rows': rows, 'cols': cols, 'status': 'valid', 'h_rules': hs, 'v_rules': vs}
    owner = [[None] * cols for _ in range(rows)]
    spans = []
    for index in np.argsort(-scores):
        x0, y0, x1, y1 = boxes[index]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        top, bottom, left, right = _corrected(boxes[index], row_shape, col_shape)
        r0, r1 = _nearest(hs, cx, top), _nearest(hs, cx, bottom)
        c0, c1 = _nearest(vs, cy, left), _nearest(vs, cy, right)
        if r1 <= r0 or c1 <= c0:
            continue
        slots = [(r, c) for r in range(r0, r1) for c in range(c0, c1)]
        if any(owner[r][c] is not None for r, c in slots):
            continue
        for r, c in slots:
            owner[r][c] = len(spans)
        spans.append((r0, c0, r1 - r0, c1 - c0))
    placed = len(spans)
    for r in range(rows):
        for c in range(cols):
            if owner[r][c] is None:
                owner[r][c] = len(spans)
                spans.append((r, c, 1, 1))
    filled = len(spans) - placed
    if placed < len(cells) or filled:
        ranked = _grid_by_column_order(boxes, scores, vs, row_shape, col_shape, table)
        if ranked is not None:
            return ranked
    table['stats'] = {'detected': len(cells), 'placed': placed, 'filled': filled}
    if (len(cells) - placed) / len(cells) > MAX_DROPPED or filled / (rows * cols) > MAX_FILLED:
        table['status'] = 'needs_review'
    spans.sort()
    table['cells'] = [table_adapter._cell(table, r, c, rs, cs) for r, c, rs, cs in spans]
    table['owner'] = [[None] * cols for _ in range(rows)]
    for index, (r, c, rs, cs) in enumerate(spans):
        for rr in range(r, r + rs):
            for cc in range(c, c + cs):
                table['owner'][rr][cc] = index
    return table


DUPLICATE_IOU = 0.7      # two detected boxes this alike are one cell (the higher score is kept)
ROW_OVERLAP = 0.25       # the k-th cells of neighbouring columns share at least this share of the lower one's height


def _iou(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def _grid_by_column_order(boxes, scores, vs, row_shape, col_shape, base):
    """Second grid for a table with no merged cells whose rows bend too sharply for one shared tilt + bend (a
    creased page): every column holds one cell per row, so the k-th cell from the top of a column is row k.
    Each row ruling is then fitted on its own through the column centres. None unless every cell spans one
    column, every column has the same count, the k-th cells of neighbouring columns overlap in height,
    and every cell's centre lands in its own slot."""
    kept = []
    for index in np.argsort(-scores):
        if all(_iou(boxes[index], boxes[k]) < DUPLICATE_IOU for k in kept):
            kept.append(int(index))
    cols = len(vs) - 1
    columns = [[] for _ in range(cols)]
    for index in kept:
        x0, y0, x1, y1 = boxes[index]
        _top, _bottom, left, right = _corrected(boxes[index], row_shape, col_shape)
        cy = (y0 + y1) / 2
        c0, c1 = _nearest(vs, cy, left), _nearest(vs, cy, right)
        if c1 - c0 != 1:
            return None
        columns[c0].append(index)
    rows = len(columns[0])
    if rows < 2 or any(len(column) != rows for column in columns):
        return None
    for column in columns:
        column.sort(key=lambda k: boxes[k, 1] + boxes[k, 3])
    for a, b in zip(columns, columns[1:]):
        for r in range(rows):
            top, bottom = max(boxes[a[r], 1], boxes[b[r], 1]), min(boxes[a[r], 3], boxes[b[r], 3])
            low = min(boxes[a[r], 3] - boxes[a[r], 1], boxes[b[r], 3] - boxes[b[r], 1])
            if bottom - top < ROW_OVERLAP * low:
                return None                       # e.g. one column misses its top cell, another its bottom one
    # a box is axis-aligned around a slanted cell: inside one column a shared border runs from the lower cell's
    # top (its highest point) to the upper cell's bottom (its lowest), so their middle is the border at the
    # column centre; the outer borders are moved by half the slant measured on the nearest inner border.
    xs, ys = [], [[] for _ in range(rows + 1)]
    for column in columns:
        top, bottom = boxes[column, 1], boxes[column, 3]
        xs.append(float((boxes[column, 0].mean() + boxes[column, 2].mean()) / 2))
        slant = np.maximum(bottom[:-1] - top[1:], 0.0)
        ys[0].append(float(top[0] + slant[0] / 2))
        for r in range(1, rows):
            ys[r].append(float((bottom[r - 1] + top[r]) / 2))
        ys[rows].append(float(bottom[-1] - slant[-1] / 2))
    xs = np.array(xs)
    lo, hi = float(boxes[kept, 0].min()), float(boxes[kept, 2].max())
    hs = [table_adapter._rule(xs, np.array(y), cols >= 4, lo, hi) for y in ys]
    corners = [table_adapter._cross(h, v) for h in (hs[0], hs[-1]) for v in (vs[0], vs[-1])]
    table = {**{k: v for k, v in base.items() if k not in ('cells', 'owner', 'stats')},
             'bbox': [min(p[0] for p in corners), min(p[1] for p in corners),
                      max(p[0] for p in corners), max(p[1] for p in corners)],
             'rows': rows, 'cols': cols, 'status': 'valid', 'h_rules': hs, 'v_rules': vs, 'grid': 'column_order'}
    table['owner'] = [[r * cols + c for c in range(cols)] for r in range(rows)]
    for c, column in enumerate(columns):
        for r, index in enumerate(column):
            x0, y0, x1, y1 = boxes[index]
            if table_adapter._slot(table, (x0 + x1) / 2, (y0 + y1) / 2) != (r, c):
                return None
    table['cells'] = [table_adapter._cell(table, r, c, 1, 1) for r in range(rows) for c in range(cols)]
    table['stats'] = {'detected': len(boxes), 'placed': len(kept), 'filled': 0}
    if (len(boxes) - len(kept)) / len(boxes) > MAX_DROPPED:
        table['status'] = 'needs_review'
    return table


def grid_fit(table):
    """Share of detected cells the grid placed, less the share of slots it had to fill: 1.0 is a perfect fit."""
    stats = table.get('stats') or {}
    if not stats.get('detected'):
        return 1.0
    return stats['placed'] / stats['detected'] - stats['filled'] / max(1, table['rows'] * table['cols'])


def imperfect(tables):
    return any(grid_fit(t) < 1.0 for t in tables)


def pick_tables(first, second):
    """Grids found on two images of one page: each grid of the first is swapped for the second's grid over the
    same place (bbox IoU over 0.5) when that one fits its cells better. -> (tables, how many swapped)."""
    out, swapped = [], 0
    for table in first:
        best = max(second, key=lambda t: _iou(t['bbox'], table['bbox']), default=None)
        if best is not None and _iou(best['bbox'], table['bbox']) > 0.5 and grid_fit(best) > grid_fit(table):
            out.append(best)
            swapped += 1
        else:
            out.append(table)
    return out, swapped


def split_across_cells(table, box):
    """Cut a line box at every column ruling it runs well across (the rule assign_lines uses for `straddle`)
    where the ruling separates two cells on that row. Returns the pieces, left to right ([box] if none)."""
    x0, y0, x1, y1 = (float(v) for v in box)
    cy, width = (y0 + y1) / 2, x1 - x0
    cuts = []
    for k, v in enumerate(table['v_rules'][1:-1], start=1):
        x = table_adapter._at(v, cy)
        if not x0 + 0.2 * width < x < x1 - 0.2 * width:
            continue
        slot = table_adapter._slot(table, x, cy)
        if slot is None:
            continue
        r = slot[0]
        if table['owner'][r][k - 1] != table['owner'][r][k]:
            cuts.append(x)
    if not cuts:
        return [list(box)]
    edges = [x0, *sorted(cuts), x1]
    return [[a, y0, b, y1] for a, b in zip(edges, edges[1:])]


def accept(table):
    """(keep, reason) for a table built from detected cells. The heuristic gates on empty columns and lines across
    rulings (tables.accept) guard against rulings read from letter stems; here the cells come from a table model
    and lines across a border are cut and read again, so only a grid too small to be a table is dropped."""
    if table['cols'] < 2 or table['rows'] * table['cols'] < 4:
        return False, 'too_small'
    stats = table.get('stats') or {}
    if stats.get('detected') and stats['placed'] / stats['detected'] < MIN_PLACED:
        return False, 'grid_mismatch'            # e.g. a page flattened so badly that rows fan out
    return True, ''


def _contains(region, point):
    x0, y0, x1, y1 = region['bbox']
    if not (x0 <= point[0] <= x1 and y0 <= point[1] <= y1):
        return False
    polygon = region.get('polygon')
    if polygon is None or len(polygon) < 3:
        return True
    import cv2
    return cv2.pointPolygonTest(np.float32(polygon), (float(point[0]), float(point[1])), False) >= 0


def region_of(regions, boxes):
    """Index of the smallest region holding each box centre, or None."""
    areas = [(r['bbox'][2] - r['bbox'][0]) * (r['bbox'][3] - r['bbox'][1]) for r in regions]
    out = []
    for x0, y0, x1, y1 in boxes:
        centre = ((x0 + x1) / 2, (y0 + y1) / 2)
        hits = [k for k, region in enumerate(regions) if _contains(region, centre)]
        out.append(min(hits, key=lambda k: areas[k]) if hits else None)
    return out


ROW_REGION_HEIGHT = 1.8   # a text region at most this many line heights tall holds a single row


def form_rows(regions, line_height):
    """(region index -> index it is read with, {group index: box}). A run of one-row text regions next to each
    other in the model's order is a form block (labels and values): it is read as one group whose rows come
    from the line geometry (reading_order), because on curled paper the model may pair or order a label and
    its value wrongly, or leave a value outside every region."""
    group, boxes = list(range(len(regions))), {}
    one_row = [r['label'] == 'text' and r['bbox'][3] - r['bbox'][1] <= ROW_REGION_HEIGHT * line_height
               for r in regions]
    start = None
    for k in range(len(regions) + 1):
        if k < len(regions) and one_row[k]:
            start = k if start is None else start
            continue
        if start is not None and k - start >= 2:
            members = range(start, k)
            for m in members:
                group[m] = start
            boxes[start] = [min(regions[m]['bbox'][0] for m in members), min(regions[m]['bbox'][1] for m in members),
                            max(regions[m]['bbox'][2] for m in members), max(regions[m]['bbox'][3] for m in members)]
        start = None
    return group, boxes


def parse_reply(reply):
    """Worker reply -> (regions [{label, score, bbox, polygon?}], tables [grid dict + 'region'])."""
    regions = [dict(region) for region in reply.get('regions', [])]
    found = []
    for entry in reply.get('tables', []):
        table = grid_from_cells(entry['cells'])
        if table is not None:
            table['region'] = entry['region']
            found.append(table)
    return regions, found


class StructureDetector(TextDetector):
    """The persistent structure worker; weights are hash-checked by the caller before it starts."""

    def __init__(self, python, layout_dir, cells_dir, script=None, extra_args=(), timeout: float = 300):
        from ..config import ROOT
        super().__init__(python=python, script=script or ROOT / 'src/structure_worker.py', model_dir=None,
                         extra_args=('--layout-dir', layout_dir, '--cells-dir', cells_dir, *extra_args),
                         timeout=timeout)

    def structure(self, img_bgr, cells=True):
        return parse_reply(self.request(img_bgr, what='bố cục', cells=bool(cells)))
