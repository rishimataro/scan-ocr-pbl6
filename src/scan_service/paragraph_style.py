"""Paragraph layout from line geometry (T102/T103): page header / footer / number, alignment and indents.

Nothing here reads text: every cue is where the lines sit on the flattened page.
  * text_frame: where body lines start and end (the page's text column);
  * paragraph_style: alignment (left / center / right / justify) and indents of one paragraph, in Word points,
    scaled so that the text frame on the photo is the text width of the A4 page the DOCX is set on;
  * page_role: a layout region labelled footer / number near the bottom of the page, or a one-line header at the
    very top, is the page's running footer / number / header, kept out of the body text;
  * apply: both, on the elements of one page.
"""
from __future__ import annotations

import numpy as np

from layout_doc import A4

TEXT_WIDTH_PT = A4[0] - 2 * 72          # the DOCX text width (A4, 1-inch margins; see export/docx_writer.py)
EDGE = 0.75                             # a line within this many line heights of a frame edge touches it
INDENT = 0.5                            # a start further in than this many line heights is an indent
FAR = 0.3                               # a line starting past this share of the frame is not left-aligned text
FOOT_ZONE = 0.1                         # footer / page number: region inside the bottom tenth of the page ...
HEAD_ZONE = 0.05                        # ... running header: one line inside the top twentieth


BODY_PT = 12                            # the DOCX body size (export/docx_writer.py)
BIG = 1.25                              # a heading this much taller than the page's text gets its own size
MAX_PT = 28.0
STACK = 5.0                             # a stacked neighbour line lies within this many line heights


def text_frame(boxes, edges=()):
    """(left, right) of the page's text column: low / high percentiles of where lines start / end, so a few
    lines sticking out (a page number, a stamp) do not widen it; widened to the edges of any table on the page
    (a form's field lines are short, the table spans the column)."""
    boxes = np.asarray(boxes, float)
    left, right = float(np.percentile(boxes[:, 0], 10)), float(np.percentile(boxes[:, 2], 90))
    for edge in edges:
        left, right = min(left, float(edge[0])), max(right, float(edge[2]))
    return left, right


def _centred(style, centre, frame, em):
    """Centred alignment; a block centred off the middle of the frame is centred after a left indent (right of
    the middle: a signature under the right half) or a right indent (left of it: a letterhead under the left
    half), so the middle of what is left of the line is where the block's middle is."""
    left, right = frame
    scale = TEXT_WIDTH_PT / max(right - left, 1.0)
    style['alignment'] = 'center'
    for key in ('indent_pt', 'right_indent_pt', 'first_line_indent_pt'):
        style.pop(key, None)
    shift = 2 * centre - left - right
    if shift >= 2 * EDGE * em:
        style['indent_pt'] = round(shift * scale, 1)
    elif shift <= -2 * EDGE * em:
        style['right_indent_pt'] = round(-shift * scale, 1)
    return style


def paragraph_style(boxes, frame, em):
    """Style of a paragraph whose lines (reading order) have these boxes: {'alignment', 'indent_pt'?,
    'first_line_indent_pt'?, 'estimated': True}."""
    left, right = frame
    width = max(right - left, 1.0)
    scale = TEXT_WIDTH_PT / width
    tol = EDGE * em
    x0 = [float(b[0]) for b in boxes]
    x1 = [float(b[2]) for b in boxes]
    centres = [(a + b) / 2 for a, b in zip(x0, x1)]
    middle = (left + right) / 2
    n = len(boxes)
    style = {'estimated': True}
    block = float(np.median(x0[1:])) if n >= 2 else x0[0]
    if n >= 2 and all(right - b < tol for b in x1[:-1]) and all(abs(a - block) < tol for a in x0[1:]):
        style['alignment'] = 'justify'
    elif ((n >= 2 and all(abs(c - np.mean(centres)) < tol / 2 for c in centres) and max(x0) - min(x0) > tol)
          # lines of different lengths sharing one centre, wherever it is
          or (all(abs(c - np.mean(centres)) < tol for c in centres) and min(x0) - left > 2 * tol
              and right - max(x1) > 2 * tol
              and (max(x0) - min(x0) > tol / 2 if n >= 2      # centred lines of different lengths start apart
                   else abs(centres[0] - middle) < tol or x0[0] - left > FAR * width))):
        return _centred(style, float(np.mean(centres)), frame, em)
    elif all(right - b < 2 * tol for b in x1) and min(x0) - left > FAR * width:
        style['alignment'] = 'right'
        return style
    else:
        style['alignment'] = 'left'
    if n >= 2:
        if block - left > INDENT * em:
            style['indent_pt'] = round((block - left) * scale, 1)
        if x0[0] - block > INDENT * em:
            style['first_line_indent_pt'] = round((x0[0] - block) * scale, 1)
    elif x0[0] - left > INDENT * em:
        style['first_line_indent_pt'] = round((x0[0] - left) * scale, 1)
    return style


def page_role(label, bbox, height, lines):
    """'footer' / 'page_number' / 'header' for a layout region that is the page's running text, else None."""
    if label in ('footer', 'number') and bbox[1] > (1 - FOOT_ZONE) * height:
        return 'footer' if label == 'footer' else 'page_number'
    if label == 'header' and lines == 1 and bbox[3] < HEAD_ZONE * height:
        return 'header'
    return None


def apply(elements, regions, region_of_element, height, heights=None):
    """Mark running header / footer / page number elements (kind) and give every text element its alignment
    and indents. region_of_element: element_id -> index into regions (or None). heights: element_id -> text
    height in px (median over its lines of the polygon band thickness), for the font size (T106)."""
    every = [line['bbox'] for e in elements for line in (e.get('lines') or ()) if line.get('bbox')]
    em_all = float(np.median([b[3] - b[1] for b in every])) if every else 0.0
    for element in elements:
        region = region_of_element.get(element['element_id'])
        if element['kind'] == 'paragraph' and region is not None:
            role = page_role(regions[region]['label'], regions[region]['bbox'], height, len(element.get('lines') or ()))
            if role == 'header' and _letterhead(element, elements, em_all):
                role = None
            if role:
                element['kind'] = role
    text = [e for e in elements if e['kind'] in ('paragraph', 'heading', 'title') and e.get('lines')]
    boxes = [line['bbox'] for e in text for line in e['lines']]
    if not boxes:
        return
    frame = text_frame(boxes, [e['bbox'] for e in elements if e['kind'] == 'table' and e.get('bbox')])
    em = float(np.median([b[3] - b[1] for b in boxes]))
    styled = {}
    for element in elements:
        if element['kind'] in ('paragraph', 'heading', 'title', 'header', 'footer', 'page_number') and element.get('lines'):
            style = paragraph_style([line['bbox'] for line in element['lines']], frame, em)
            if element['kind'] in ('header', 'footer', 'page_number'):
                style.pop('indent_pt', None)
                style.pop('first_line_indent_pt', None)
                style.pop('right_indent_pt', None)
            styled[element['element_id']] = style
    _stack(text, styled, frame, em)
    if heights:
        _sizes(text, styled, heights)
    for element in elements:
        if element['element_id'] in styled:
            element['style'] = {**(element.get('style') or {}), **styled[element['element_id']]}


def _sizes(text, styled, heights):
    """size_pt for a heading / title clearly taller than the page's text (median over its elements): the body
    size times the ratio, to half a point, at most MAX_PT. Paragraphs are left at the body size: on the demo
    pages a fifth more or less height came with accents, curl and stray fragments, not with a bigger font."""
    measured = [heights[e['element_id']] for e in text if heights.get(e['element_id'])]
    if not measured:
        return
    body = float(np.median(measured))
    for element in text:
        h = heights.get(element['element_id'])
        style = styled.get(element['element_id'])
        if not h or style is None or body <= 0 or element['kind'] not in ('heading', 'title'):
            continue
        ratio = h / body
        if ratio >= BIG:
            style['size_pt'] = min(MAX_PT, round(BODY_PT * ratio * 2) / 2)


def _letterhead(element, elements, em):
    """A top line with a shorter line centred right under it (CỘNG HÒA XÃ HỘI ... over Độc lập - Tự do - Hạnh
    phúc) is a letterhead the model split into its own header region, not a running header."""
    edge = element['lines'][-1]['bbox']
    for other in elements:
        for line in (other.get('lines') or ()) if other is not element else ():
            b = line.get('bbox')
            if (b and 0 <= b[1] - edge[1] < STACK * em and min(b[2], edge[2]) > max(b[0], edge[0])
                    and abs((b[0] + b[2]) / 2 - (edge[0] + edge[2]) / 2) < EDGE * em / 2
                    and abs((b[2] - b[0]) - (edge[2] - edge[0])) > EDGE * em):
                return True
    return False


def _stack(text, styled, frame, em):
    """Lines stacked one over the next with one centre and different widths (CỘNG HÒA XÃ HỘI ... over Độc lập -
    Tự do - Hạnh phúc, TL. HIỆU TRƯỞNG over the name) are centred, even when each alone looks right- or
    left-aligned: the nearest line above or below, overlapping it, within a few line heights."""
    tol = EDGE * em
    lines = [(e['element_id'], line['bbox']) for e in text for line in e['lines']]
    for element in text:
        style = styled.get(element['element_id'])
        if not style or style['alignment'] not in ('left', 'right'):
            continue
        own = [line['bbox'] for line in element['lines']]
        centre = float(np.mean([(b[0] + b[2]) / 2 for b in own]))
        for edge, sign in ((own[0], -1), (own[-1], 1)):
            near = [b for k, b in lines if k != element['element_id'] and min(b[2], edge[2]) > max(b[0], edge[0])
                    and 0 <= sign * (b[1] - edge[1]) < STACK * em]
            if not near:
                continue
            other = min(near, key=lambda b: abs(b[1] - edge[1]))
            if (abs((other[0] + other[2]) / 2 - (edge[0] + edge[2]) / 2) < tol / 2
                    and abs((other[2] - other[0]) - (edge[2] - edge[0])) > tol
                    and max(other[0], edge[0]) - frame[0] > tol):
                _centred(style, centre, frame, em)
                break
