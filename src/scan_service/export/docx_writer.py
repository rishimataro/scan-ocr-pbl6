"""Editable (reflow) DOCX from DocumentIR (FR-007, FR-015 option A): paragraphs as runs, tables as Word
tables with merged cells (US3-a), headings as Word headings, two-column bands as two-column sections and
figures as inline pictures (US3-b), no text boxes.

Font conventions follow src/layout_doc.build_docx (Times New Roman with eastAsia/cs mapping, A4);
that file is not modified.
"""
from __future__ import annotations

import io
import unicodedata

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from layout_doc import A4

FONT = 'Times New Roman'
BODY_PT = 12
TEXT_WIDTH_PT = A4[0] - 2 * 72                # A4 width minus the 1-inch margins set below


def _font(run_or_style, size=BODY_PT):
    run_or_style.font.name = FONT
    run_or_style.font.size = Pt(size)
    fonts = run_or_style._element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        fonts.set(qn(attr), FONT)


def _runs(paragraph, lines, flagged, low_confidence_threshold):
    """One run per line, joined by spaces (Word reflows); low-confidence lines are highlighted (FR-009)."""
    for index, line in enumerate(lines):
        text = unicodedata.normalize('NFC', line['text_raw']) + (' ' if index < len(lines) - 1 else '')
        run = paragraph.add_run(text)
        _font(run)
        low = line['line_id'] in flagged or (
            low_confidence_threshold is not None and line['confidence'] is not None
            and line['confidence'] < low_confidence_threshold)
        if low:
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def _table(document, element, flagged, low_confidence_threshold):
    """Real Word table (US3-AS1): merged cells via Word merges, header row repeats on a new page."""
    grid = element['table']
    table = document.add_table(rows=grid['rows'], cols=grid['cols'])
    table.style = 'Table Grid'
    for cell in grid['cells']:
        target = table.cell(cell['row'], cell['col'])
        if cell['rowspan'] > 1 or cell['colspan'] > 1:
            target = target.merge(table.cell(cell['row'] + cell['rowspan'] - 1, cell['col'] + cell['colspan'] - 1))
        paragraph = target.paragraphs[0]
        lines = cell.get('lines') or ([{'line_id': None, 'text_raw': cell['text_raw'], 'confidence': None}]
                                      if cell['text_raw'] else [])
        _runs(paragraph, lines, flagged, low_confidence_threshold)
        if cell['header']:
            for run in paragraph.runs:
                run.bold = True
    if any(cell['header'] for cell in grid['cells']):
        row_pr = table.rows[0]._tr.get_or_add_trPr()
        header = OxmlElement('w:tblHeader')
        header.set(qn('w:val'), 'true')
        row_pr.append(header)


HEADING_PT = {1: 16, 2: 14}


def _heading(document, element, flagged, low_confidence_threshold):
    """Word heading style (navigation pane, table of contents) in the document font, black."""
    level = min(9, max(1, (element.get('style') or {}).get('heading_level') or 2))
    paragraph = document.add_paragraph(style=f'Heading {level}')
    lines = element.get('lines') or [{'line_id': None, 'text_raw': element['text_raw'], 'confidence': None}]
    _runs(paragraph, lines, flagged, low_confidence_threshold)
    for run in paragraph.runs:
        _font(run, HEADING_PT.get(level, 12))
        run.bold = True
        run.font.color.rgb = RGBColor(0, 0, 0)


def _columns(section, count):
    cols = section._sectPr.find(qn('w:cols'))
    if cols is None:
        cols = OxmlElement('w:cols')
        section._sectPr.append(cols)
    cols.set(qn('w:num'), str(count))
    cols.set(qn('w:space'), '720')


def _figure(document, element, page_width_px, images):
    """Inline picture (no anchor, no text box), scaled to the share of the page width it had on the photo."""
    data = None
    if images is not None:
        try:
            data = images(element['image_ref']['artifact_id'])
        except Exception:  # noqa: BLE001 - a missing artifact leaves a visible placeholder, not a failed export
            data = None
    if not data:
        run = document.add_paragraph().add_run('[Hình]')
        _font(run)
        run.italic = True
        return
    x0, _y0, x1, _y1 = element['bbox']
    width = TEXT_WIDTH_PT * min(1.0, max(0.1, (x1 - x0) / max(1.0, page_width_px)))
    document.add_picture(io.BytesIO(data), width=Pt(width))


def write_docx(ir: dict, low_confidence_threshold=None, images=None) -> bytes:
    """images: artifact_id -> bytes for figures (the export reads them from the store)."""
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
        column = None                              # None: one-column flow; 'c1'/'c2': inside a two-column band
        for element_id in page['reading_order']:
            element = by_id[element_id]
            col_id = (element.get('attributes') or {}).get('col_id')
            if col_id != column:
                if column is None:                 # entering the band: continuous section with two columns
                    _columns(document.add_section(WD_SECTION.CONTINUOUS), 2)
                elif col_id is None:               # leaving it: back to one column
                    _columns(document.add_section(WD_SECTION.CONTINUOUS), 1)
                elif col_id == 'c2':               # the right column starts at the top of the second column
                    document.add_paragraph().add_run().add_break(WD_BREAK.COLUMN)
                column = col_id
            if element['kind'] == 'table' and element.get('table'):
                _table(document, element, flagged, low_confidence_threshold)
            elif element['kind'] == 'figure':
                _figure(document, element, page['width_px'], images)
            elif element['kind'] in ('heading', 'title'):
                _heading(document, element, flagged, low_confidence_threshold)
            else:
                paragraph = document.add_paragraph()
                lines = element.get('lines') or [{'line_id': None, 'text_raw': element['text_raw'], 'confidence': None}]
                _runs(paragraph, lines, flagged, low_confidence_threshold)
        if column is not None:
            _columns(document.add_section(WD_SECTION.CONTINUOUS), 1)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
