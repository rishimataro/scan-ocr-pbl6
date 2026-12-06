"""Reading order and paragraphs from line geometry (T089). No layout model; heuristics, like adapters/layout.

Rows: on curled paper a text line rises or falls across the page, so its box is much taller than the text and
box centres put neighbouring lines in the wrong order. Each line is reduced to its axis (layout.text_axis); the
local slope of the page's long lines carries every line to the page centre, and lines are ordered by the height
they would have there. Lines at that same height with no horizontal overlap form one row, read left to right.

Header blocks: an administrative header has two centred blocks side by side (agency | national motto). Rows read
across would interleave them, so such a run of rows is read block by block. A label/value form also has two
sides, but left-aligned; it stays row by row, and on curled paper (labels half a row off their values) the k-th
label is paired with the k-th value.

Paragraphs: rows are joined unless a rule breaks them: a blank gap, no horizontal overlap, a list marker, a row
that leaves room for the next row's first word (the line ended early), a jump of the left edge, or a row of
separate fields (label/value) which always stands alone.
"""
from __future__ import annotations

import re

import numpy as np

SLOPE_LINES = 4                 # long lines whose slope is used for a line's own slope
SLOPE_MAX = 0.25
LONG_SHARE = 0.25               # a long line spans this share of the page width (and 8 line heights)
ROW_TOL = 0.5                   # same row: heights at the page centre within this x line height
FIELD_GAP = 1.2                 # a gap of this many line heights splits a row into separate fields (the detector
                                # keeps ordinary word spaces inside one box)
BLOCK_CENTRE = 1.2              # header block: centres within this x line height ...
BLOCK_EDGE = 1.5                # ... and left edges spread wider than this (centred, not left-aligned)
BLANK_PITCH = 1.8               # rows further apart than this x line height are separate paragraphs
PAIR_REACH = 1.5                # equal label and value counts: paired in order while each pair is within this x pitch
PAIR_MIN_PITCH = 0.75           # rows of a form are at least this x text height apart (IMG_3029: 33 px rows, 37 px text)
EDGE_JUMP = 1.5                 # the left edge moves by more than this x line height: a new paragraph
FIRST_INDENT = 6.0              # a first-line indent of up to this x line height is allowed
HANG_INDENT = 4.0               # after a list marker, continuation lines may start this far right
MARGIN_ROWS = 3                 # the right margin is the widest row within this many rows ...
MARGIN_PERCENTILE = 90          # ... or this percentile of the right ends of all rows, when that is wider by
FORM_SHORT = 4.0                # more than this x line height (a block of short form lines; a skewed page's
                                # right edge drifts by less)
ASIDE_MIN_LINES = 3             # long lines needed before anything is set aside as outside the text body
LIST_MARK = re.compile(r'^\s*(?:[-–—•+*]|\(?\d{1,2}[.)]|\(?[a-zđ][.)]|[ivxlc]{1,4}[.)])(?=\s|$)', re.IGNORECASE)


def _box_height(line) -> float:
    return max(1.0, float(line['bbox'][3]) - float(line['bbox'][1]))


def _height(line) -> float:
    return float(line.get('height') or _box_height(line))


def _axis(line):
    axis = line.get('axis')
    if axis is None:
        b = line['bbox']
        cy = (float(b[1]) + float(b[3])) / 2
        return float(b[0]), cy, float(b[2]), cy
    return tuple(float(v) for v in axis)


def standing(line) -> bool:
    """Vertical text (margin notes, stamp text), or a line marked `aside` by reading_rows (wholly outside the
    text body): kept out of rows and margins and read last."""
    b = line['bbox']
    return bool(line.get('aside')) or (b[3] - b[1]) > 1.5 * (b[2] - b[0])


def _mark_aside(lines, width):
    """Lines wholly right of every long line's end or left of every long line's start (stamp ink, a margin
    note, a punch hole read as text) are set aside. Long lines span LONG_SHARE of the page width."""
    long = [l for l in lines if not standing(l) and l['bbox'][2] - l['bbox'][0] >= LONG_SHARE * width]
    if len(long) < ASIDE_MIN_LINES:
        return
    right, left = max(l['bbox'][2] for l in long), min(l['bbox'][0] for l in long)
    for l in lines:
        if l['bbox'][0] > right or l['bbox'][2] < left:
            l['aside'] = True


def page_keys(lines, width) -> list:
    """Height of each line's axis carried to the page centre with the local slope of the page's long lines."""
    geo = []
    for line in lines:
        xl, yl, xr, yr = _axis(line)
        geo.append(((xl + xr) / 2, (yl + yr) / 2, (yr - yl) / max(1.0, xr - xl), xr - xl, _height(line)))
    long = [k for k, (_x, _y, _s, length, h) in enumerate(geo)
            if length >= max(LONG_SHARE * width, 8 * h) and not standing(lines[k])]
    keys = []
    for k, (xm, ym, _s, _length, _h) in enumerate(geo):
        if standing(lines[k]):
            keys.append((lines[k]['bbox'][1] + lines[k]['bbox'][3]) / 2)
            continue
        near = sorted(long, key=lambda j: abs(geo[j][1] - ym))[:SLOPE_LINES]
        slope = float(np.median([geo[j][2] for j in near])) if near else 0.0
        slope = min(SLOPE_MAX, max(-SLOPE_MAX, slope))
        keys.append(ym - slope * (xm - width / 2))
    return keys


def _overlap(a, b) -> float:
    return min(a['bbox'][2], b['bbox'][2]) - max(a['bbox'][0], b['bbox'][0])


def _fields(row) -> list:
    """A row's lines split at wide gaps: [[line, ...], ...] left to right."""
    h = float(np.median([_height(l) for l in row]))
    out = [[row[0]]]
    for previous, line in zip(row, row[1:]):
        if line['bbox'][0] - max(l['bbox'][2] for l in out[-1]) > FIELD_GAP * h:
            out.append([line])
        else:
            out[-1].append(line)
    return out


def _centred_block(fields) -> bool:
    if len(fields) < 2:
        return False
    h = float(np.median([_height(l) for f in fields for l in f]))
    x0 = [min(l['bbox'][0] for l in f) for f in fields]
    x1 = [max(l['bbox'][2] for l in f) for f in fields]
    centres = [(a + b) / 2 for a, b in zip(x0, x1)]
    return max(centres) - min(centres) <= BLOCK_CENTRE * h and max(x0) - min(x0) > BLOCK_EDGE * h


def _blocks(rows) -> list:
    """Read a run of rows with two centred blocks side by side block by block."""
    out, i = [], 0
    while i < len(rows):
        fields = _fields(rows[i])
        if len(fields) != 2:
            out.append(rows[i])
            i += 1
            continue
        left, right = [fields[0]], [fields[1]]
        gutter = [max(l['bbox'][2] for l in fields[0]), min(l['bbox'][0] for l in fields[1])]
        j = i + 1
        while j < len(rows):
            nxt = _fields(rows[j])
            x0, x1 = min(l['bbox'][0] for l in rows[j]), max(l['bbox'][2] for l in rows[j])
            if len(nxt) == 2 and max(l['bbox'][2] for l in nxt[0]) < gutter[1] and \
                    min(l['bbox'][0] for l in nxt[1]) > gutter[0]:
                left.append(nxt[0])
                right.append(nxt[1])
            elif len(nxt) == 1 and (x1 < gutter[1] or x0 > gutter[0]) and len(left) >= 2 and \
                    _centred_block((left if x1 < gutter[1] else right) + [nxt[0]]):
                (left if x1 < gutter[1] else right).append(nxt[0])     # a third line of one block
            else:
                break
            j += 1
        if len(left) >= 2 and len(right) >= 2 and (_centred_block(left) or _centred_block(right)):
            out += left + right
            i = j
        else:
            out.append(rows[i])
            i += 1
    return out


def _row_key(row) -> float:
    return float(np.mean([l['key'] for l in row]))


def _gutter(lines):
    """The widest x-range crossed by at most one line that leaves at least two lines wholly on each side, or
    None. One crossing line is allowed: a full sentence under a form ("Kết quả quá trình rèn luyện:")."""
    x0 = int(min(l['bbox'][0] for l in lines))
    cover = np.zeros(int(max(l['bbox'][2] for l in lines)) - x0 + 2, np.int32)
    for l in lines:
        cover[int(l['bbox'][0]) - x0:int(l['bbox'][2]) - x0 + 1] += 1
    best, start = None, None
    for x in range(len(cover) + 1):
        if x < len(cover) and cover[x] <= 1:
            start = x if start is None else start
        elif start is not None:
            lo, hi = x0 + start, x0 + x
            left = sum(l['bbox'][2] <= lo + 1 for l in lines)
            right = sum(l['bbox'][0] >= hi - 1 for l in lines)
            if left >= 2 and right >= 2 and (best is None or hi - lo > best[1] - best[0]):
                best = (lo + 1, hi - 1)
            start = None
    return best


def _pair_form(rows):
    """A label/value form on curled paper: the label column can sit half a row off its values, so geometry
    pairs them wrongly. In a run of rows of narrow lines split by one gutter, with both columns left-aligned,
    the k-th label goes with the k-th value once lines beyond the other column's ends are set aside."""
    lines = [l for row in rows for l in row]
    gutter = _gutter(lines)
    if gutter is None:
        return rows
    left = sorted((l for l in lines if l['bbox'][2] <= gutter[0]), key=lambda l: l['key'])
    right = sorted((l for l in lines if l['bbox'][0] >= gutter[1]), key=lambda l: l['key'])
    h = float(np.median([_height(l) for l in lines]))
    pitch = float(np.median(np.diff([l['key'] for l in (left if len(left) >= len(right) else right)])))
    inside = lambda l, other: other[0]['key'] - 0.75 * pitch <= l['key'] <= other[-1]['key'] + 0.75 * pitch
    left_in = [l for l in left if inside(l, right)]
    right_in = [l for l in right if inside(l, left)]
    if len(left_in) != len(right_in) and len(left) == len(right) and \
            max(abs(a['key'] - b['key']) for a, b in zip(left, right)) <= PAIR_REACH * pitch:
        left_in, right_in = left, right             # as many labels as values: the first value may sit a row high
    aligned = lambda col: max(l['bbox'][0] for l in col) - min(l['bbox'][0] for l in col) <= BLOCK_EDGE * h
    if len(left_in) < 2 or len(left_in) != len(right_in) or not aligned(left_in) or not aligned(right_in) or \
            pitch < PAIR_MIN_PITCH * h:
        return rows
    paired = {id(l) for l in left_in + right_in}
    lo, hi = min(l['key'] for l in left_in + right_in), max(l['key'] for l in left_in + right_in)
    if any(lo < l['key'] < hi for l in lines if id(l) not in paired):
        return rows                                              # something else inside the form: leave it
    out = [[a, b] for a, b in zip(left_in, right_in)] + [[l] for l in lines if id(l) not in paired]
    return sorted(out, key=lambda row: min(l['key'] for l in row))


def _forms(rows, width) -> list:
    """Runs of rows of narrow lines (at most two fields, no blank gap) go through _pair_form."""
    out, run = [], []

    def close():
        out.extend(_pair_form(run) if len(run) >= 2 else run)
        run.clear()
    for row in rows:
        narrow = all(l['bbox'][2] - l['bbox'][0] < 0.5 * width for l in row) and len(_fields(row)) <= 2 \
            and not any(standing(l) for l in row)
        if run and (not narrow or _row_key(row) - _row_key(run[-1]) >
                    BLANK_PITCH * max(_height(l) for l in run[-1] + row)):
            close()
        if narrow:
            run.append(row)
        else:
            out.append(row)
    close()
    return out


def reading_rows(lines, width) -> list:
    """Rows of lines (lists, left to right) in reading order. Sets `key` on every line: the foot of its text
    carried to the page centre (page_keys)."""
    if not lines:
        return []
    # rows are matched on the foot of the text, not its centre: a small label beside a large value shares the
    # value's baseline, while accents above Vietnamese capitals move the top
    _mark_aside(lines, width)
    keys = [k + _height(l) / 2 for k, l in zip(page_keys(lines, width), lines)]
    rows, row_keys = [], []
    for k in sorted(range(len(lines)), key=lambda k: keys[k]):
        line = lines[k]
        line['key'] = keys[k]
        if rows and not standing(line) and not any(standing(l) for l in rows[-1]):
            row = rows[-1]
            # compared with the row's nearest line across: on curled paper a long row drifts from end to end
            near = max(range(len(row)), key=lambda j: _overlap(line, row[j]))
            h = min(_height(row[near]), _height(line))
            if abs(keys[k] - row_keys[-1][near]) <= ROW_TOL * h and all(_overlap(line, l) <= 0 for l in row):
                row.append(line)
                row_keys[-1].append(keys[k])
                continue
        rows.append([line])
        row_keys.append([keys[k]])
    rows = _blocks(_forms([sorted(row, key=lambda l: l['bbox'][0]) for row in rows], width))
    # standing text (stamp, margin note) goes last, so it never cuts a paragraph in two
    return [r for r in rows if not any(standing(l) for l in r)] + [r for r in rows if any(standing(l) for l in r)]


def _first_word(text) -> str:
    words = text.split()
    return words[0] if words else ''


def paragraphs(rows) -> list:
    """Paragraphs (lists of lines) from rows already in reading order."""
    if not rows:
        return []
    info = []
    for row in rows:
        info.append({'x0': min(l['bbox'][0] for l in row), 'x1': max(l['bbox'][2] for l in row),
                     'y': float(np.mean([l['key'] if 'key' in l else (_axis(l)[1] + _axis(l)[3]) / 2 for l in row])),
                     'h': float(np.median([_height(l) for l in row])),
                     'fields': len(_fields(row)) > 1, 'standing': any(standing(l) for l in row),
                     'text': ' '.join(l['text'] for l in row)})
    edges = [i['x1'] for i in info if not i['standing']]
    page_margin = float(np.percentile(edges, MARGIN_PERCENTILE)) if edges else 0.0
    out = [[*rows[0]]]
    first = 0                                                    # index of the current paragraph's first row
    for r in range(1, len(rows)):
        p, q = info[r - 1], info[r]
        h = max(p['h'], q['h'])
        window = [info[k]['x1'] for k in range(max(0, r - 1 - MARGIN_ROWS), min(len(rows), r + MARGIN_ROWS))
                  if not info[k]['standing'] and not info[k]['fields']]
        margin = max(window) if window else p['x1']
        if page_margin - margin > FORM_SHORT * h:            # no full line nearby: a block of short form lines
            margin = page_margin
        char = (q['x1'] - q['x0']) / max(1, len(q['text']))
        word = (len(_first_word(q['text'])) + 1) * char
        lead = q['x0'] - p['x0']
        marked = LIST_MARK.match(info[first]['text']) is not None
        joined = not (
            p['standing'] or q['standing'] or p['fields'] or q['fields']
            or abs(q['y'] - p['y']) > BLANK_PITCH * h
            or min(p['x1'], q['x1']) - max(p['x0'], q['x0']) <= 0
            or LIST_MARK.match(q['text'])
            or margin - p['x1'] > word
            or (lead > EDGE_JUMP * h and not (r - 1 == first and marked and lead <= HANG_INDENT * h))
            or (-lead > EDGE_JUMP * h and not (r - 1 == first and -lead <= FIRST_INDENT * h)))
        if joined:
            out[-1] += rows[r]
        else:
            out.append([*rows[r]])
            first = r
    return out
