"""Build DocumentIR v1 (docs/requirements/contracts/document_ir.schema.json) from per-page results.

Page result (from pipeline.py):
  {page_id, page_index, status, width, height, source_width, source_height, original, selected,
   matrix (3x3 source->canonical), lines: [{bbox, text, confidence}], warnings}
"""
from __future__ import annotations

import unicodedata

import numpy as np

SCHEMA_VERSION = '1.0.0'


def nfc(text: str) -> str:
    return unicodedata.normalize('NFC', text or '')


def group_lines(lines: list) -> list:
    """Reading-order lines -> paragraphs: break on a vertical gap > 0.8 x median line height or a column jump."""
    if not lines:
        return []
    heights = [max(1.0, l['bbox'][3] - l['bbox'][1]) for l in lines]
    median_h = float(np.median(heights))
    groups = [[lines[0]]]
    for previous, line in zip(lines, lines[1:]):
        gap = line['bbox'][1] - previous['bbox'][3]
        overlap = min(previous['bbox'][2], line['bbox'][2]) - max(previous['bbox'][0], line['bbox'][0])
        if gap > 0.8 * median_h or gap < -0.5 * median_h or overlap <= 0:
            groups.append([line])
        else:
            groups[-1].append(line)
    return groups


def _clip_box(box, width, height):
    x0, y0, x1, y1 = (float(v) for v in box)
    x0, x1 = max(0.0, min(x0, width - 1.0)), max(0.0, min(x1, float(width)))
    y0, y1 = max(0.0, min(y0, height - 1.0)), max(0.0, min(y1, float(height)))
    if x1 <= x0:
        x1 = min(float(width), x0 + 1)
    if y1 <= y0:
        y1 = min(float(height), y0 + 1)
    return [round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)]


def _union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _weighted_confidence(lines):
    scored = [(l['confidence'], max(1, len(l['text']))) for l in lines if l['confidence'] is not None]
    if not scored:
        return None
    return round(sum(c * n for c, n in scored) / sum(n for _, n in scored), 4)


def _artifact(ref, role):
    return {'artifact_id': ref['artifact_id'], 'sha256': ref['sha256'], 'mime': ref['mime'], 'role': role}


def build_page(result: dict, low_confidence_threshold=None) -> dict:
    width, height = int(result['width']), int(result['height'])
    prefix = f"p{result['page_index']}"
    warnings = list(result.get('warnings', []))
    matrix = np.array(result['matrix'], float)
    inverse = np.linalg.inv(matrix)
    elements = []
    if result['status'] != 'failed':
        lines = [{'bbox': _clip_box(l['bbox'], width, height), 'text': nfc(l['text']).strip(),
                  'confidence': None if l.get('confidence') is None else float(min(1.0, max(0.0, l['confidence'])))}
                 for l in result.get('lines', [])]
        lines = [l for l in lines if l['text']]
        for number, group in enumerate(group_lines(lines), start=1):
            element_id = f'{prefix}-e{number}'
            ir_lines, flagged = [], False
            for index, line in enumerate(group, start=1):
                line_id = f'{element_id}-l{index}'
                ir_lines.append({'line_id': line_id, 'bbox': line['bbox'], 'text_raw': line['text'],
                                 'confidence': line['confidence']})
                if (low_confidence_threshold is not None and line['confidence'] is not None
                        and line['confidence'] < low_confidence_threshold):
                    warnings.append(f'low_confidence:{line_id}')
                    flagged = True
            elements.append({'element_id': element_id, 'kind': 'paragraph', 'bbox': _union([l['bbox'] for l in group]),
                             'text_raw': ' '.join(l['text'] for l in group), 'text_corrected': None,
                             'confidence': _weighted_confidence(group), 'lines': ir_lines,
                             'review_status': 'needs_review' if flagged else 'unreviewed'})
        if not elements:
            warnings.append('blank_page')
    elif not any(w.strip() for w in warnings):
        warnings.append('page_failed')
    return {'page_id': result['page_id'], 'page_index': result['page_index'], 'status': result['status'],
            'width_px': width, 'height_px': height,
            'source_width_px': int(result['source_width']), 'source_height_px': int(result['source_height']),
            'coordinate_system': 'canonical_px_top_left',
            'original': _artifact(result['original'], 'original'), 'selected': _artifact(result['selected'], 'selected'),
            'transform': {'source_to_canonical': [float(v) for v in matrix.reshape(-1)],
                          'canonical_to_source': [float(v) for v in (inverse / inverse[2, 2]).reshape(-1)],
                          'exif_orientation': 1},
            'orientation': 'portrait' if height >= width else 'landscape',
            'elements': elements, 'reading_order': [e['element_id'] for e in elements], 'warnings': warnings}


def build_ir(document: dict, job_id, revision_id, pages: list, model_refs: list, profile_sha, created_at,
             low_confidence_threshold=None, warnings=()) -> dict:
    built = [build_page(page, low_confidence_threshold) for page in sorted(pages, key=lambda p: p['page_index'])]
    for index, page in enumerate(built):            # canonical order must be consecutive
        page['page_index'] = index
    return {'schema_version': SCHEMA_VERSION, 'document_id': document['id'], 'revision_id': revision_id,
            'parent_revision_id': None,
            'metadata': {'title': document['title'], 'locale': document.get('locale', 'vi-VN'), 'created_at': created_at},
            'job_id': job_id, 'model_refs': list(model_refs), 'profile_sha': profile_sha,
            'page_order': [p['page_id'] for p in built], 'pages': built, 'warnings': list(warnings), 'corrections': []}
