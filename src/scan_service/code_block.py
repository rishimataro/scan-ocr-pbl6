"""Code blocks (T104): paragraphs inside a layout region labelled `algorithm` keep their lines.

PP-DocLayoutV3 labels program code `algorithm`. Each code line tends to come out as a paragraph of its own (lines
of very different lengths and starts), which Word then reflows or even centres. Consecutive such paragraphs become
one element whose style says keep_lines: the DOCX writer prints its lines one under the other in a monospace font,
each indented as far as it starts right of the block on the photo. Nothing is read: the block's text is its lines'
text as VietOCR read it, in the same order.

O3 also cuts likely prose at a region edge or an indent reset, using existing
VietOCR text and geometry. Comments and positive statement syntax protect code;
ambiguous text retains the old behavior. A singleton needs statement evidence.
Regions and columns remain separate. No image is read and no text is corrected.
"""
from __future__ import annotations

import re

import numpy as np

from . import code_fallback, paragraph_style

CODE_LABELS = ('algorithm',)
FONT = 'Courier New'


def _strong(text):
    """Positive statement evidence from VietOCR; no character restoration."""
    return bool(re.search(r'[\w.>]+\([^()\n]*\)\s*(?:[=+*/-]\s*[\w.]+\s*)?[;:]\s*$', text)
                or ('=' in text and text.rstrip().endswith(';')))


def _comment(text):
    return bool(re.match(r'^\s*(?://|/\*|\*/|\*(?![=])|[Il1-9]/)', text))


def _natural(text):
    tokens = text.split()
    words = sum(t.strip('.,:;!?()').isalpha() for t in tokens)
    return not _strong(text) and not _comment(text) and words >= 6 and words >= 0.8*len(tokens)


def _pieces(element, regions, mapping, frame, em, previous, used, comments):
    region = mapping.get(element['element_id'])
    legacy = _is_code(element, regions, mapping, frame[1], paragraph_style.EDGE*em)
    if element['kind'] != 'paragraph' or region is None or regions[region]['label'] not in CODE_LABELS:
        return [(element, region, False)]
    if element.get('text_corrected') is not None:
        return [(element, region, legacy)]
    groups = []
    context = any(_strong(l['text_raw']) for l in element.get('lines') or ())
    last = (previous.get('lines') or [{}])[-1].get('bbox') if previous else None
    for line in element.get('lines') or ():
        text, box = line['text_raw'], line['bbox']
        near_edge = min(abs(box[1]-regions[region]['bbox'][1]), abs(box[3]-regions[region]['bbox'][3])) <= 2*em
        reset = last is not None and last[0]-box[0] > em
        protected = line['line_id'] in comments
        prose = not protected and _natural(text) and (near_edge or reset or (element.get('style') or {}).get('alignment') == 'justify')
        code = not prose and (protected or legacy or _strong(text) or _comment(text) or (context and not _natural(text)))
        if groups and groups[-1][0] == code:
            groups[-1][1].append(line)
        else:
            groups.append((code, [line]))
        last = box
    if len(groups) <= 1:
        return [(element, region, groups[0][0] if groups else legacy)]
    out = []
    for index, (code, lines) in enumerate(groups):
        key = element['element_id']
        if index:
            suffix = index
            while f'{key}-s{suffix}' in used:
                suffix += 1
            key = f'{key}-s{suffix}'
            used.add(key)
        boxes = [l['bbox'] for l in lines]
        scores = [(l.get('confidence'), max(1,len(l['text_raw']))) for l in lines if l.get('confidence') is not None]
        confidence = sum(c*n for c,n in scores)/sum(n for c,n in scores) if scores else None
        style = {k:v for k,v in (element.get('style') or {}).items()
                 if k not in ('alignment','indent_pt','right_indent_pt','first_line_indent_pt')}
        style = {**style, **paragraph_style.paragraph_style(boxes, frame, em)}
        part = {**element, 'element_id':key, 'lines':lines, 'text_raw':' '.join(l['text_raw'] for l in lines),
                'text_corrected':None, 'confidence':confidence, 'style':style,
                'bbox':[min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]}
        out.append((part, region, code))
    return out


def _is_code(element, regions, region_of_element, right, tol):
    region = region_of_element.get(element['element_id'])
    if element['kind'] != 'paragraph' or region is None or regions[region]['label'] not in CODE_LABELS:
        return False
    if (element.get('style') or {}).get('alignment') == 'justify':
        return False
    lines = element.get('lines') or ()
    return bool(lines) and all(right - line['bbox'][2] > 2 * tol for line in lines)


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


def _ordered_elements(elements, regions, mapping, right, tol):
    """Keep the pre-existing top-down order of each legacy code run when cutting it."""
    out, run, baseline = [], [], []

    def flush():
        lines = _top_down([l for e in run for l in e['lines']])
        ranks = {l['line_id']:i for i,l in enumerate(lines)}
        out.extend(sorted(run,key=lambda e:min(ranks[l['line_id']] for l in e['lines'])))
        baseline.extend([_block(run)] if len(lines) >= 2 else run)
        run.clear()

    for element in elements:
        if _is_code(element,regions,mapping,right,tol):
            if run and (mapping.get(run[-1]['element_id']) != mapping.get(element['element_id'])
                        or (run[-1].get('attributes') or {}).get('col_id') != (element.get('attributes') or {}).get('col_id')):
                flush()
            run.append(element)
        else:
            flush()
            out.append(element)
            baseline.append(element)
    flush()
    return out, baseline


def _comment_lines(elements, regions, mapping):
    protected, opened, domain = set(), False, None
    for element in elements:
        region = mapping.get(element['element_id'])
        current = region, (element.get('attributes') or {}).get('col_id')
        if current != domain:
            opened = False
        domain = current
        if element['kind'] != 'paragraph' or region is None or regions[region]['label'] not in CODE_LABELS:
            opened = False
            continue
        for line in element.get('lines') or ():
            text = line['text_raw']
            opened = opened or bool(re.match(r'^\s*/\*', text))
            if opened:
                protected.add(line['line_id'])
            if opened and '*/' in text:
                opened = False
    return protected


def merge(elements, regions, region_of_element, height):
    """The page's elements with each run of code paragraphs merged into one keep_lines element."""
    if not regions:
        return code_fallback.apply(elements, regions, region_of_element)
    boxes = [line['bbox'] for e in elements if e['kind'] in ('paragraph', 'heading', 'title')
             for line in e.get('lines') or ()]
    if not boxes:
        return elements
    frame = paragraph_style.text_frame(boxes)
    tol = paragraph_style.EDGE * float(np.median([b[3] - b[1] for b in boxes]))
    out, run = [], []

    def flush():
        if run and (sum(len(e['lines']) for e in run) >= 2
                    or any(_strong(l['text_raw']) for e in run for l in e['lines'])):
            out.append(_block(run))
        else:
            out.extend(run)
        run.clear()

    used = {e['element_id'] for e in elements}
    prepared = []
    ordered, baseline = _ordered_elements(elements,regions,region_of_element,frame[1],tol)
    comments = _comment_lines(ordered,regions,region_of_element)
    for index, element in enumerate(ordered):
        prepared.extend(_pieces(element, regions, region_of_element, frame, tol/paragraph_style.EDGE,
                                ordered[index-1] if index else None, used, comments))
    run_region = None
    for element, region, is_code in prepared:
        if is_code:
            if run and (run_region != region or (run[-1].get('attributes') or {}).get('col_id') != (element.get('attributes') or {}).get('col_id')):
                flush()
            run_region = region
            run.append(element)
        else:
            flush()
            out.append(element)
    flush()
    # A paragraph can interleave another on curled pages. If cutting it would
    # reorder existing source lines, retain the previous grouping for this page.
    sequence = lambda es: [l['line_id'] for e in es for l in e.get('lines') or ()]
    if sequence(out) != sequence(baseline):
        return code_fallback.apply(baseline, regions, region_of_element)
    return code_fallback.apply(out, regions, region_of_element)
