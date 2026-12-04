"""Editable (reflow) DOCX from DocumentIR (FR-007, FR-015 option A): paragraphs as runs, no text boxes.

Font conventions follow src/layout_doc.build_docx (Times New Roman with eastAsia/cs mapping, A4);
that file is not modified.
"""
from __future__ import annotations

import io
import unicodedata

from docx import Document
from docx.enum.text import WD_BREAK, WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Pt

from layout_doc import A4

FONT = 'Times New Roman'
BODY_PT = 12


def _font(run_or_style, size=BODY_PT):
    run_or_style.font.name = FONT
    run_or_style.font.size = Pt(size)
    fonts = run_or_style._element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        fonts.set(qn(attr), FONT)


def write_docx(ir: dict, low_confidence_threshold=None) -> bytes:
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Pt(A4[0]), Pt(A4[1])
    for margin in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'):
        setattr(section, margin, Pt(72))
    normal = document.styles['Normal']
    _font(normal)
    normal.paragraph_format.space_after = Pt(6)
    flagged = set()
    for page in ir['pages']:
        flagged.update(w.split(':', 1)[1] for w in page['warnings'] if w.startswith('low_confidence:'))
    pages = {page['page_id']: page for page in ir['pages']}
    first = True
    for page_id in ir['page_order']:
        page = pages[page_id]
        if not first:
            document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        first = False
        if page['status'] == 'failed':
            run = document.add_paragraph().add_run(f"[Trang {page['page_index'] + 1}: không xử lý được]")
            _font(run)
            run.italic = True
            continue
        by_id = {e['element_id']: e for e in page['elements']}
        for element_id in page['reading_order']:
            element = by_id[element_id]
            paragraph = document.add_paragraph()
            lines = element.get('lines') or [{'line_id': None, 'text_raw': element['text_raw'], 'confidence': None}]
            for index, line in enumerate(lines):
                text = unicodedata.normalize('NFC', line['text_raw']) + (' ' if index < len(lines) - 1 else '')
                run = paragraph.add_run(text)
                _font(run)
                low = line['line_id'] in flagged or (
                    low_confidence_threshold is not None and line['confidence'] is not None
                    and line['confidence'] < low_confidence_threshold)
                if low:
                    run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
