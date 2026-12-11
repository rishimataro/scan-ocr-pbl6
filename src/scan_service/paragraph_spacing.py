"""T108: extra whitespace at trustworthy body boundaries, after code merging.

Only geometry is used. Line axes and band heights stay internal; DocumentIR keeps
its existing optional spacing fields. Unknown boundaries retain Word defaults.
"""
from __future__ import annotations

from statistics import median

from .paragraph_style import TEXT_WIDTH_PT, text_frame

TEXT = ('paragraph', 'heading', 'title')
MIN_GAPS = 3
COLUMN_GUTTER_PT = 36


def _column(element):
    return (element.get('attributes') or {}).get('col_id')


def _lines(element, geometry):
    measured = []
    for line in element.get('lines') or ():
        box = line.get('bbox')
        if not box or box[2] <= box[0] or box[3] <= box[1]:
            return []
        meta = geometry.get(tuple(box)) or {}
        axis = meta.get('axis') or [box[0], (box[1]+box[3])/2, box[2], (box[1]+box[3])/2]
        measured.append({'box': box, 'axis': axis, 'height': meta.get('height') or box[3]-box[1]})
    return measured


def _y(line, x):
    x0, y0, x1, y1 = line['axis']
    return y0 + (y1-y0) * (x-x0) / max(x1-x0, 1)


def _gap(a, b):
    left, right = max(a['box'][0], b['box'][0]), min(a['box'][2], b['box'][2])
    if right <= left:
        return None
    x = (left+right)/2
    pitch = _y(b, x)-_y(a, x)
    height = (a['height']+b['height'])/2
    if pitch <= 0.5*min(a['height'], b['height']):
        return None
    return pitch-height, pitch, height


def _uncertain(a, b, elements, last, first):
    """Do not bridge a skipped block or infer a gap beside a parallel block."""
    left = max(last['box'][0], first['box'][0])
    right = min(last['box'][2], first['box'][2])
    x = (left+right)/2
    lo, hi = _y(last, x), _y(first, x)
    for other in elements:
        if other is a or other is b:
            continue
        box = other.get('bbox')
        if not box or box[3] <= lo or box[1] >= hi:
            continue
        if _column(other) != _column(a):
            if _column(other) is not None:
                continue
            # Tables and figures have no col_id. They still obstruct a column
            # when their horizontal extent intersects its shared text strip.
            left = max(a['bbox'][0], b['bbox'][0])
            right = min(a['bbox'][2], b['bbox'][2])
            if box[2] <= left or box[0] >= right:
                continue
        # A block in this vertical interval, beside or between this pair, makes
        # their adjacency ambiguous; the reading order alone cannot resolve it.
        return True
    return False


def apply(elements, geometry=None):
    """Return elements with before/after spacing at reliable consecutive boundaries.

    geometry maps canonical bbox tuples to optional axis/height measurements from
    the detector. Inputs and nested styles/lines are never changed.
    """
    geometry = geometry or {}
    measured = {e['element_id']: _lines(e, geometry) for e in elements if e['kind'] in TEXT}
    groups = {}
    for element in elements:
        if element['kind'] in TEXT and measured[element['element_id']]:
            groups.setdefault(_column(element), []).append(element)
    baselines, scales = {}, {}
    for column, group in groups.items():
        gaps = []
        for element in group:
            if element['kind'] != 'paragraph' or (element.get('style') or {}).get('keep_lines'):
                continue
            lines = measured[element['element_id']]
            for a, b in zip(lines, lines[1:]):
                found = _gap(a, b)
                if found and 0.7*found[2] <= found[1] <= 2*found[2]:
                    gaps.append(found[0])
        if len(gaps) < MIN_GAPS:
            continue
        boxes = [line['box'] for e in group for line in measured[e['element_id']]]
        edges = [e['bbox'] for e in elements if e['kind'] == 'table' and e.get('bbox')] if column is None else []
        left, right = text_frame(boxes, edges)
        word_width = TEXT_WIDTH_PT if column is None else (TEXT_WIDTH_PT-COLUMN_GUTTER_PT)/2
        scales[column] = word_width/max(right-left, 1)
        baselines[column] = median(gaps)
    styles = {}
    for a, b in zip(elements, elements[1:]):
        column = _column(a)
        if a['kind'] not in TEXT or b['kind'] not in TEXT or _column(b) != column or column not in baselines:
            continue
        before, after = measured[a['element_id']], measured[b['element_id']]
        if not before or not after or _uncertain(a, b, elements, before[-1], after[0]):
            continue
        gap = _gap(before[-1], after[0])
        if gap is None:
            continue
        value = round(max(0, gap[0]-baselines[column])*scales[column], 1)
        styles[a['element_id']] = {**styles.get(a['element_id'], a.get('style') or {}), 'spacing_after_pt': 0}
        styles[b['element_id']] = {**styles.get(b['element_id'], b.get('style') or {}), 'spacing_before_pt': value}
    return [{**e, 'style': styles[e['element_id']]} if e['element_id'] in styles else e for e in elements]
