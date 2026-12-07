"""T102/T103: page header/footer/number and paragraph alignment + indents from line geometry (no reading).

Alignment is judged against the page's text frame (where body lines start and end): a paragraph whose lines run
to both edges is justified, one centred in the frame is centred, one ending at the right edge far from the left
is right-aligned; a first line starting further in is a first-line indent, a whole block starting further in a
left indent. Layout regions labelled footer / number near the bottom of the page (or a one-line header at the very
top) become the page's Word footer / header instead of body text.
"""
import io
import unittest

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH

from scan_service import paragraph_style as ps
from scan_service.export.docx_writer import write_docx
from .test_ir_builder import build_test_ir, page

FRAME = (100.0, 900.0)
EM = 30.0


def box(x0, x1, y):
    return [x0, y, x1, y + EM]


class AlignmentTests(unittest.TestCase):
    def style(self, boxes):
        return ps.paragraph_style(boxes, FRAME, EM)

    def test_text_frame_is_where_body_lines_start_and_end(self):
        boxes = [box(100, 900, 40 * k) for k in range(8)] + [box(400, 600, 400), box(102, 300, 440)]
        left, right = ps.text_frame(boxes)
        self.assertAlmostEqual(left, 100, delta=3)
        self.assertAlmostEqual(right, 900, delta=3)

    def test_justified_paragraph_with_first_line_indent(self):
        style = self.style([box(140, 900, 0), box(100, 898, 40), box(101, 500, 80)])
        self.assertEqual(style['alignment'], 'justify')
        self.assertAlmostEqual(style['first_line_indent_pt'], 40 * ps.TEXT_WIDTH_PT / 800, delta=1)
        self.assertNotIn('indent_pt', style)

    def test_centred_line(self):
        style = self.style([box(380, 620, 0)])
        self.assertEqual(style['alignment'], 'center')
        self.assertNotIn('indent_pt', style)

    def test_centred_two_line_title(self):
        self.assertEqual(self.style([box(300, 700, 0), box(350, 650, 40)])['alignment'], 'center')

    def test_right_aligned_line(self):
        self.assertEqual(self.style([box(560, 895, 0)])['alignment'], 'right')

    def test_short_left_line_has_no_indent(self):
        style = self.style([box(101, 300, 0)])
        self.assertEqual(style['alignment'], 'left')
        self.assertNotIn('first_line_indent_pt', style)
        self.assertNotIn('indent_pt', style)

    def test_indented_single_line_starts_a_paragraph(self):
        style = self.style([box(160, 500, 0)])
        self.assertEqual(style['alignment'], 'left')
        self.assertAlmostEqual(style['first_line_indent_pt'], 60 * ps.TEXT_WIDTH_PT / 800, delta=1)

    def test_indented_block(self):
        style = self.style([box(200, 600, 0), box(200, 560, 40)])
        self.assertEqual(style['alignment'], 'left')
        self.assertAlmostEqual(style['indent_pt'], 100 * ps.TEXT_WIDTH_PT / 800, delta=1)

    def test_signature_centred_in_the_right_half(self):
        """A signature block (TL. HIỆU TRƯỞNG) centred under the right half: centred after a left indent that puts
        the middle of what is left of the line where the block's middle is."""
        style = self.style([box(620, 780, 0)])
        self.assertEqual(style['alignment'], 'center')
        self.assertAlmostEqual(style['indent_pt'], (2 * 700 - 100 - 900) * ps.TEXT_WIDTH_PT / 800, delta=2)


    def test_centred_block_left_of_the_middle_is_centred_before_a_right_indent(self):
        """A letterhead block (ĐẠI HỌC ĐÀ NẴNG / TRƯỜNG ĐẠI HỌC BÁCH KHOA) centred under the left half."""
        style = self.style([box(140, 350, 0), box(80, 410, 40)])
        self.assertEqual(style['alignment'], 'center')
        self.assertAlmostEqual(style['right_indent_pt'], (100 + 900 - 2 * 245) * ps.TEXT_WIDTH_PT / 800, delta=2)
        self.assertNotIn('indent_pt', style)


def element(element_id, boxes, kind='paragraph'):
    return {'element_id': element_id, 'kind': kind, 'lines': [{'bbox': b} for b in boxes]}


class PageTests(unittest.TestCase):
    def test_stacked_lines_sharing_a_centre_are_centred(self):
        """CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM over Độc lập - Tự do - Hạnh phúc, two paragraphs under the right half
        reaching the right edge: one centre, two widths, so centred, not right-aligned."""
        body = [element(f'b{k}', [box(100, 900, 300 + 40 * k)]) for k in range(6)]
        top = [element('h1', [box(560, 900, 100)]), element('h2', [box(640, 820, 140)])]
        ps.apply(top + body, [], {}, 2000)
        self.assertEqual([e['style']['alignment'] for e in top], ['center', 'center'])
        self.assertAlmostEqual(top[0]['style']['indent_pt'], (2 * 730 - 1000) * ps.TEXT_WIDTH_PT / 800, delta=2)

    def test_a_right_aligned_date_over_a_left_line_stays_right(self):
        body = [element(f'b{k}', [box(100, 900, 300 + 40 * k)]) for k in range(6)]
        date = element('d', [box(560, 895, 100)])
        ps.apply([date, element('n', [box(100, 400, 140)])] + body, [], {}, 2000)
        self.assertEqual(date['style']['alignment'], 'right')

    def test_table_edges_widen_the_text_frame(self):
        """A form page: the field lines are short, so their ends do not mark the right edge; the table does."""
        lines = [box(150, 300 + 20 * k, 40 * k) for k in range(10)]
        left, right = ps.text_frame(lines, [[150, 500, 960, 700]])
        self.assertAlmostEqual(left, 150, delta=3)
        self.assertEqual(right, 960)


    def test_letterhead_line_split_into_its_own_header_region_stays_text(self):
        """IMG_3032: the model put CỘNG HÒA ... (top 5%, one line) and Độc lập ... into two header regions; the
        motto centred under it shows it is a letterhead, not a running header."""
        body = [element(f'b{k}', [box(100, 900, 300 + 40 * k)]) for k in range(6)]
        top = [element('h1', [[560, 10, 900, 60]]), element('h2', [[640, 62, 820, 100]])]
        regions = [{'label': 'header', 'bbox': [555, 5, 905, 65]}, {'label': 'header', 'bbox': [635, 60, 825, 105]}]
        ps.apply(top + body, regions, {'h1': 0, 'h2': 1}, 2000)
        self.assertEqual([e['kind'] for e in top], ['paragraph', 'paragraph'])

    def test_running_header_over_body_text_is_a_header(self):
        body = [element(f'b{k}', [box(100, 900, 150 + 40 * k)]) for k in range(6)]
        head = element('h', [[100, 20, 600, 60]])
        ps.apply([head] + body, [{'label': 'header', 'bbox': [95, 15, 605, 65]}], {'h': 0}, 2000)
        self.assertEqual(head['kind'], 'header')


class SizeTests(unittest.TestCase):
    """T106: a heading clearly taller than the page's text (the polygon band thickness of its lines, median per
    element) gets its size. Nothing else is sized: on the 23 demo pages a fifth more or less height came with
    accents, curl and stray fragments, not with a different font (outputs/f03/us3_2026-12-07/size_list.txt)."""
    def page(self, heights):
        elements = [element(f'b{k}', [box(100, 900, 300 + 40 * k)]) for k in range(6)] +                    [element('t', [box(300, 700, 100)], kind='heading'), element('n', [box(100, 500, 600)])]
        ps.apply(elements, [], {}, 2000, heights=heights)
        return {e['element_id']: e['style'] for e in elements}

    def test_large_heading_gets_a_size(self):
        styles = self.page({**{f'b{k}': 30.0 for k in range(6)}, 't': 42.0, 'n': 33.0})
        self.assertAlmostEqual(styles['t']['size_pt'], 12 * 42 / 30, delta=0.51)
        self.assertNotIn('size_pt', styles['n'])
        self.assertNotIn('size_pt', styles['b0'])

    def test_heading_of_body_height_keeps_the_heading_size(self):
        styles = self.page({**{f'b{k}': 30.0 for k in range(6)}, 't': 33.0, 'n': 30.0})
        self.assertNotIn('size_pt', styles['t'])

    def test_tall_paragraph_or_small_text_is_not_sized(self):
        styles = self.page({**{f'b{k}': 30.0 for k in range(6)}, 't': 30.0, 'n': 45.0})
        self.assertNotIn('size_pt', styles['n'])
        styles = self.page({**{f'b{k}': 30.0 for k in range(6)}, 't': 30.0, 'n': 15.0})
        self.assertNotIn('size_pt', styles['n'])

    def test_size_stays_in_range(self):
        styles = self.page({**{f'b{k}': 30.0 for k in range(6)}, 't': 120.0, 'n': 30.0})
        self.assertEqual(styles['t']['size_pt'], ps.MAX_PT)

    def test_without_heights_no_size(self):
        styles = self.page(None)
        self.assertFalse(any('size_pt' in s for s in styles.values()))


class RoleTests(unittest.TestCase):
    def test_footer_and_number_near_the_bottom(self):
        self.assertEqual(ps.page_role('footer', [30, 1930, 350, 1975], 2000, 1), 'footer')
        self.assertEqual(ps.page_role('number', [1150, 1880, 1190, 1910], 2000, 1), 'page_number')

    def test_number_in_the_middle_of_the_page_stays_text(self):
        self.assertIsNone(ps.page_role('number', [500, 900, 540, 930], 2000, 1))

    def test_letterhead_labelled_header_stays_text(self):
        """The model labels a document's letterhead (CỘNG HÒA XÃ HỘI ..., two lines) header; only a single line at
        the very top of the page is a running header."""
        self.assertIsNone(ps.page_role('header', [580, 58, 966, 130], 2000, 2))
        self.assertIsNone(ps.page_role('header', [464, 199, 1098, 234], 2000, 1))
        self.assertEqual(ps.page_role('header', [400, 20, 900, 60], 2000, 1), 'header')


def styled_page():
    lines = [{'bbox': [380, 100, 620, 140], 'text': 'CHƯƠNG 3', 'confidence': 0.9},
             {'bbox': [140, 200, 900, 240], 'text': 'Như đã nói ở trên, lớp là khái niệm trung tâm', 'confidence': 0.9},
             {'bbox': [100, 245, 900, 285], 'text': 'của lập trình hướng đối tượng, nó là sự mở rộng', 'confidence': 0.9},
             {'bbox': [100, 290, 500, 330], 'text': 'của các khái niệm cấu trúc.', 'confidence': 0.9},
             {'bbox': [100, 500, 900, 540], 'text': 'Thuộc tính của lớp có thể là các biến, mảng, con trỏ', 'confidence': 0.9},
             {'bbox': [100, 545, 880, 585], 'text': 'hoặc kiểu ngoài chuẩn đã định nghĩa trước.', 'confidence': 0.9},
             {'bbox': [850, 1340, 890, 1370], 'text': '83', 'confidence': 0.9}]
    result = page(0, lines)
    result['regions'] = [{'label': 'paragraph_title', 'bbox': [370, 95, 630, 145]},
                         {'label': 'text', 'bbox': [95, 195, 905, 335]},
                         {'label': 'text', 'bbox': [95, 495, 905, 590]},
                         {'label': 'number', 'bbox': [845, 1335, 895, 1375]}]
    return result


class IrAndDocxTests(unittest.TestCase):
    def setUp(self):
        self.ir = build_test_ir([styled_page(), page(1, [{'bbox': [100, 100, 900, 140], 'text': 'Trang hai.',
                                                           'confidence': 0.9}])])
        self.elements = self.ir['pages'][0]['elements']

    def test_ir_marks_page_number_and_alignment(self):
        kinds = [e['kind'] for e in self.elements]
        self.assertEqual(kinds[-1], 'page_number')
        by_text = {e['text_raw'][:8]: e for e in self.elements}
        self.assertEqual(by_text['CHƯƠNG 3']['style']['alignment'], 'center')
        self.assertEqual(by_text['Như đã n']['style']['alignment'], 'justify')
        self.assertGreater(by_text['Như đã n']['style']['first_line_indent_pt'], 10)
        self.assertEqual(by_text['83']['style']['alignment'], 'right')

    def test_ir_still_validates(self):
        import sys
        from . import ROOT
        sys.path.insert(0, str(ROOT / 'docs/requirements/contracts'))
        from validate_contracts import validate_semantics
        validate_semantics(self.ir)

    def test_word_puts_the_page_number_in_that_page_footer(self):
        document = docx.Document(io.BytesIO(write_docx(self.ir)))
        body = [p.text for p in document.paragraphs]
        self.assertNotIn('83', body)
        self.assertEqual(len(document.sections), 2, 'one section per scanned page')
        footer = document.sections[0].footer
        self.assertEqual([p.text for p in footer.paragraphs if p.text], ['83'])
        self.assertEqual(footer.paragraphs[[p.text for p in footer.paragraphs].index('83')].alignment,
                         WD_ALIGN_PARAGRAPH.RIGHT)
        second = document.sections[1].footer
        self.assertFalse(second.is_linked_to_previous, 'page 2 must not repeat page 1 footer')
        self.assertEqual([p.text for p in second.paragraphs if p.text], [])

    def test_word_paragraphs_take_alignment_and_indent(self):
        document = docx.Document(io.BytesIO(write_docx(self.ir)))
        by_text = {p.text[:8]: p for p in document.paragraphs if p.text}
        self.assertEqual(by_text['CHƯƠNG 3'].alignment, WD_ALIGN_PARAGRAPH.CENTER)
        first = by_text['Như đã n']
        self.assertEqual(first.alignment, WD_ALIGN_PARAGRAPH.JUSTIFY)
        self.assertGreater(first.paragraph_format.first_line_indent.pt, 10)
        self.assertEqual(by_text['Thuộc tí'].alignment, WD_ALIGN_PARAGRAPH.JUSTIFY)
        self.assertIsNone(by_text['Thuộc tí'].paragraph_format.first_line_indent)

    def test_word_takes_a_right_indent(self):
        import copy
        ir = copy.deepcopy(self.ir)
        first = ir['pages'][0]['elements'][0]
        first['style'] = {'alignment': 'center', 'right_indent_pt': 120.0, 'estimated': True}
        document = docx.Document(io.BytesIO(write_docx(ir)))
        paragraph = next(p for p in document.paragraphs if p.text.startswith('CHƯƠNG'))
        self.assertAlmostEqual(paragraph.paragraph_format.right_indent.pt, 120.0, delta=0.5)

    def test_word_takes_the_size(self):
        import copy
        ir = copy.deepcopy(self.ir)
        elements = ir['pages'][0]['elements']
        elements[0]['style'] = {'alignment': 'center', 'size_pt': 17.0, 'estimated': True}
        elements[1]['style'] = {'alignment': 'justify', 'size_pt': 8.0, 'estimated': True}
        document = docx.Document(io.BytesIO(write_docx(ir)))
        by_text = {p.text[:8]: p for p in document.paragraphs if p.text}
        self.assertEqual({r.font.size.pt for r in by_text['CHƯƠNG 3'].runs}, {17.0})
        self.assertEqual({r.font.size.pt for r in by_text['Như đã n'].runs}, {8.0})

    def test_ir_without_style_keeps_the_old_layout(self):
        import copy
        ir = copy.deepcopy(self.ir)
        for p in ir['pages']:
            for e in p['elements']:
                e.pop('style', None)
                if e['kind'] == 'page_number':
                    e['kind'] = 'paragraph'
        document = docx.Document(io.BytesIO(write_docx(ir)))
        self.assertTrue(all(p.alignment is None for p in document.paragraphs))


if __name__ == '__main__':
    unittest.main()
