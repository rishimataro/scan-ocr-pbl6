"""Code blocks (T104): paragraphs inside a layout region labelled `algorithm` keep their lines.

PP-DocLayoutV3 labels program code `algorithm`. Each code line tends to come out as a paragraph of its own (lines
of very different lengths and starts), which Word then reflows or even centres. Consecutive such paragraphs become
one element whose style says keep_lines: the DOCX writer prints its lines one under the other in a monospace font,
each indented as far as it starts right of the block on the photo. Nothing is read: the block's text is its lines'
text as VietOCR read it, in the same order.

Prose the model put inside the region is left alone and ends a block: a justified paragraph, or one with a line
running to the right edge of the page's text. A block needs two lines at least (one short line alone is as likely
a sentence as code).
"""
from __future__ import annotations

import numpy as np

from . import paragraph_style

CODE_LABELS = ('algorithm',)
FONT = 'Courier New'


def _is_code(element, regions, region_of_element, right, tol):
    region = region_of_element.get(element['element_id'])
    if element['kind'] != 'paragraph' or region is None or regions[region]['label'] not in CODE_LABELS:
        return False
    if (element.get('style') or {}).get('alignment') == 'justify':
        return False
    return all(right - line['bbox'][2] > 2 * tol for line in element.get('lines') or ())


def _top_down(lines):
    """Rows top to bottom (centres closer than half a line height are one row), each row left to right."""
    if not lines:
        return lines
    half = 0.5 * float(np.median([l['bbox'][3] - l['bbox'][1] for l in lines]))
    rows = []
    for line in sorted(lines, key=lambda l: (l['bbox'][1] + l['bbox'][3]) / 2):
        centre = (line['bbox'][1] + line['bbox'][3]) / 2
        if rows and centre - rows[-1][0] < half:
            rows[-1][1].append(line)
        else:
            rows.append([centre, [line]])
    return [line for _c, row in rows for line in sorted(row, key=lambda l: l['bbox'][0])]


def _block(run):
    first = run[0]
    # top to bottom: a code block is one column, and a very short line ('{') can come out of the paragraph
    # grouping after the rest of its region
    lines = _top_down([line for element in run for line in element['lines']])
    sizes = [max(1, len(element['text_raw'])) for element in run]
    confidences = [element.get('confidence') for element in run]
    confidence = (float(np.average([c for c in confidences if c is not None],
                                   weights=[s for s, c in zip(sizes, confidences) if c is not None]))
                  if any(c is not None for c in confidences) else None)
    boxes = [element['bbox'] for element in run]
    block = dict(first)
    block.update(bbox=[min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes),
                       max(b[3] for b in boxes)],
                 text_raw=' '.join(line['text_raw'] for line in lines), lines=lines, confidence=confidence,
                 review_status='needs_review' if any(e.get('review_status') == 'needs_review' for e in run)
                 else first.get('review_status'),
                 style={'alignment': 'left', 'keep_lines': True, 'font_family': FONT, 'estimated': True})
    return block


def merge(elements, regions, region_of_element, height):
    """The page's elements with each run of code paragraphs merged into one keep_lines element."""
    if not regions:
        return elements
    boxes = [line['bbox'] for e in elements if e['kind'] in ('paragraph', 'heading', 'title')
             for line in e.get('lines') or ()]
    if not boxes:
        return elements
    _left, right = paragraph_style.text_frame(boxes)
    tol = paragraph_style.EDGE * float(np.median([b[3] - b[1] for b in boxes]))
    out, run = [], []

    def flush():
        if run and sum(len(e['lines']) for e in run) >= 2:
            out.append(_block(run))
        else:
            out.extend(run)
        run.clear()

    for element in elements:
        if _is_code(element, regions, region_of_element, right, tol):
            if run and (run[-1].get('attributes') or {}).get('col_id') != (element.get('attributes') or {}).get('col_id'):
                flush()
            run.append(element)
        else:
            flush()
            out.append(element)
    flush()
    return out
