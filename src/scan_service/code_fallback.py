"""O4: conservative code evidence outside algorithm, without joining paragraphs.

Syntax comes only from existing VietOCR text. Short fragments and comments need
a nearby declaration; a standalone statement must occupy the whole line.
"""
from __future__ import annotations

import re
from statistics import median

from .paragraph_style import TEXT_WIDTH_PT, paragraph_style, text_frame

TYPES = r'(?:(?:virtual|static|inline|const|void|int|float|double|char|long|short|bool|unsigned|signed|auto)\s+)'
CALL = re.compile(r'^(?:'+TYPES+r')*[A-Za-z_]\w*(?:(?:\.|->|::)[A-Za-z_]\w*)*'
                  r'\([^()\n]*\)\s*(?:(?:=|--?|\+|\*|/)\s*[\w.]+\s*)?[;:]$')
CLASS = re.compile(r'^(?:class|struct)\s+\w+(?:\s+\w+)?\.?\s*[{:]?$')
DECLARATION = re.compile(r'^'+TYPES+r'+[A-Za-z_]\w*\s*(?:=\s*[^;]+)?;$')
COMMENT = re.compile(r'^\s*(?://|/\*|\*/|[Il1-9]/)')


def _role(text):
    text = text.strip()
    if CALL.fullmatch(text) or DECLARATION.fullmatch(text):
        return 'statement'
    if CLASS.fullmatch(text):
        return 'class'
    if COMMENT.match(text):
        return 'comment'
    if re.fullmatch(r'[{}()[\];:|Il\d\s.]+', text) or re.fullmatch(r'[A-Za-z_]', text):
        return 'fragment'
    marker = re.search(r'(?://|[Il1-9]/)', text)
    if marker and re.search(r'[^\w\s]', text[:marker.start()]):
        return 'comment'
    return None


def _isolated(element, index, em):
    """A call wrapped onto the next prose line is still an inline mention."""
    lines = element['lines']
    box = lines[index]['bbox']
    for other in (index-1, index+1):
        if 0 <= other < len(lines) and _role(lines[other]['text_raw']) is None:
            edge = lines[other]['bbox']
            if abs((edge[1]+edge[3]-box[1]-box[3])/2) <= 2*em:
                return False
    return True


def _column(element):
    return (element.get('attributes') or {}).get('col_id')


def _eligible(element, regions, mapping):
    region = mapping.get(element['element_id'])
    return (element['kind'] == 'paragraph' and element.get('text_corrected') is None
            and not (element.get('style') or {}).get('keep_lines')
            and (region is None or regions[region]['label'] == 'text'))


def _near(run, record, em):
    last, current = run[-1][1]['bbox'], record[1]['bbox']
    pitch = (current[1]+current[3]-last[1]-last[3])/2
    starts = [r[1]['bbox'][0] for r in run]+[current[0]]
    return (_column(run[-1][0]) == _column(record[0]) and -0.5*em <= pitch <= 3*em
            and max(starts)-min(starts) <= 4*em)


def _groups(elements, regions, mapping, em):
    groups, run = [], []

    def flush():
        if run and (any(r[2] == 'statement' for r in run)
                    or (any(r[2] == 'class' for r in run) and any(r[2] == 'comment' for r in run))):
            has_class = any(r[2] == 'class' for r in run)
            groups.append([r for r in run if has_class or r[2] != 'fragment'
                           or not r[1]['text_raw'].strip().isalpha()])
        run.clear()

    for element in elements:
        if not _eligible(element, regions, mapping):
            flush()
            continue
        for index, line in enumerate(element.get('lines') or ()):
            role = _role(line['text_raw'])
            if role == 'statement' and not _isolated(element,index,em):
                role = None
            if role is None:
                flush()
                continue
            record = (element, line, role)
            if run and not _near(run, record, em):
                flush()
            run.append(record)
    flush()
    return groups


def _parts(element, codes, used, frame, em):
    groups = []
    for line in element['lines']:
        origin = codes.get(line['line_id'])
        if groups and groups[-1][0] == origin:
            groups[-1][1].append(line)
        else:
            groups.append((origin, [line]))
    parts = []
    for number, (origin, lines) in enumerate(groups):
        key = element['element_id']
        if number:
            suffix = number
            while f'{key}-s{suffix}' in used:
                suffix += 1
            key = f'{key}-s{suffix}'
            used.add(key)
        boxes = [l['bbox'] for l in lines]
        style = {k:v for k,v in (element.get('style') or {}).items()
                 if k not in ('alignment','indent_pt','right_indent_pt','first_line_indent_pt')}
        style.update(paragraph_style(boxes, frame, em))
        if origin is not None:
            scale = TEXT_WIDTH_PT/max(frame[1]-frame[0], 1)
            style = {**style, 'alignment':'left', 'keep_lines':True, 'font_family':'Courier New',
                     'indent_pt':round(max(0, min(b[0] for b in boxes)-origin)*scale, 1)}
            for k in ('right_indent_pt','first_line_indent_pt'):
                style.pop(k, None)
        scores = [(l['confidence'],max(1,len(l['text_raw']))) for l in lines if l.get('confidence') is not None]
        parts.append({**element, 'element_id':key, 'lines':lines,
                      'text_raw':' '.join(l['text_raw'] for l in lines),
                      'confidence':sum(c*n for c,n in scores)/sum(n for c,n in scores) if scores else None,
                      'bbox':[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)],
                      'style':style})
    return parts


def apply(elements, regions, mapping):
    """Return independently styled code paragraphs; source lines/order are immutable."""
    boxes = [l['bbox'] for e in elements if e['kind'] in ('paragraph','heading','title') for l in e.get('lines') or ()]
    if not boxes:
        return elements
    em = median(b[3]-b[1] for b in boxes)
    frame = text_frame(boxes)
    codes = {}
    for group in _groups(elements, regions, mapping, em):
        origin = min(l['bbox'][0] for e,l,role in group)
        codes.update({l['line_id']:origin for e,l,role in group})
    used = {e['element_id'] for e in elements}
    out = []
    for element in elements:
        if any(l['line_id'] in codes for l in element.get('lines') or ()):
            out.extend(_parts(element,codes,used,frame,em))
        else:
            out.append(element)
    return out
