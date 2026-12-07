"""T104: code blocks keep their lines.

Consecutive paragraphs inside a layout region labelled `algorithm` (PP-DocLayoutV3's label for code) become one
element whose lines stay lines in Word (line breaks, monospace, each line's indent from where it starts on the
photo). Prose the model put inside the region (a justified paragraph, a line running to the right edge of the
text) is left as prose and ends the block. Nothing is read: the text of the block is the lines' text as VietOCR
read it, in the same order.
"""
import io
import unittest

import docx

from scan_service import code_block
from scan_service.export.docx_writer import write_docx
from .test_ir_builder import build_test_ir, page

H = 40


def para(element_id, boxes, texts, alignment='left'):
    return {'element_id': element_id, 'kind': 'paragraph', 'bbox': [min(b[0] for b in boxes), boxes[0][1],
                                                                    max(b[2] for b in boxes), boxes[-1][3]],
            'text_raw': ' '.join(texts), 'text_corrected': None, 'confidence': 0.9,
            'lines': [{'line_id': f'{element_id}-l{k}', 'bbox': b, 'text_raw': t, 'confidence': 0.9}
                      for k, (b, t) in enumerate(zip(boxes, texts), start=1)],
            'review_status': 'unreviewed', 'style': {'alignment': alignment, 'estimated': True}}


def line(x0, x1, y):
    return [x0, y, x1, y + H]


REGIONS = [{'label': 'text', 'bbox': [90, 0, 1010, 290]}, {'label': 'algorithm', 'bbox': [90, 300, 700, 700]}]


def code_page():
    return [para('e1', [line(100, 1000, 100), line(100, 600, 150)], ['Ví dụ sau định nghĩa lớp', 'DIEM:'], 'justify'),
            para('e2', [line(100, 300, 310)], ['class DIEM']),
            para('e3', [line(100, 130, 360)], ['{']),
            para('e4', [line(160, 400, 410)], ['int x, y;'], 'center'),
            para('e5', [line(100, 140, 460)], ['};'])]


class MergeTests(unittest.TestCase):
    def test_lines_in_an_algorithm_region_become_one_code_block(self):
        elements = code_page()
        out = code_block.merge(elements, REGIONS, {'e1': 0, 'e2': 1, 'e3': 1, 'e4': 1, 'e5': 1}, 1000)
        self.assertEqual([e['element_id'] for e in out], ['e1', 'e2'])
        block = out[1]
        self.assertEqual(block['text_raw'], 'class DIEM { int x, y; };')
        self.assertEqual([l['text_raw'] for l in block['lines']], ['class DIEM', '{', 'int x, y;', '};'])
        self.assertTrue(block['style']['keep_lines'])
        self.assertEqual(block['style']['alignment'], 'left')
        self.assertNotIn('indent_pt', block['style'])
        self.assertEqual(block['bbox'], [100, 310, 400, 500])
        self.assertEqual(out[0], code_page()[0], 'prose before the region is untouched')

    def test_prose_inside_the_region_is_not_code(self):
        elements = code_page()[1:3] + [para('p', [line(100, 990, 410), line(100, 500, 460)], ['Một đoạn văn dài',
                                                                                              'hết.'], 'justify'),
                                       code_page()[3], code_page()[4]]
        out = code_block.merge(elements, REGIONS, {e['element_id']: 1 for e in elements}, 1000)
        self.assertEqual([e['element_id'] for e in out], ['e2', 'p', 'e4'])
        self.assertEqual(out[1]['style']['alignment'], 'justify')
        self.assertTrue(out[0]['style']['keep_lines'] and out[2]['style']['keep_lines'])

    def test_a_single_line_alone_is_not_a_block(self):
        elements = [para('e2', [line(100, 300, 310)], ['Hai dòng tin chuẩn khác là:'])]
        out = code_block.merge(elements, REGIONS, {'e2': 1}, 1000)
        self.assertNotIn('keep_lines', out[0]['style'])

    def test_no_regions_nothing_changes(self):
        elements = code_page()
        self.assertEqual(code_block.merge(elements, [], {}, 1000), code_page())

    def test_low_confidence_line_marks_the_block_for_review(self):
        elements = code_page()
        elements[3]['review_status'] = 'needs_review'
        out = code_block.merge(elements, REGIONS, {'e1': 0, 'e2': 1, 'e3': 1, 'e4': 1, 'e5': 1}, 1000)
        self.assertEqual(out[1]['review_status'], 'needs_review')


class IrAndDocxTests(unittest.TestCase):
    def setUp(self):
        lines = [{'bbox': [100, 100, 1000, 140], 'text': 'Ví dụ sau định nghĩa lớp điểm trong mặt phẳng toạ độ', 'confidence': 0.9},
                 {'bbox': [100, 150, 900, 190], 'text': 'với hai thuộc tính và hai phương thức:', 'confidence': 0.9},
                 {'bbox': [100, 310, 300, 350], 'text': 'class DIEM', 'confidence': 0.9},
                 {'bbox': [100, 360, 120, 400], 'text': '{', 'confidence': 0.9},
                 {'bbox': [180, 410, 360, 450], 'text': 'int x, y;', 'confidence': 0.9},
                 {'bbox': [100, 460, 140, 500], 'text': '};', 'confidence': 0.9}]
        result = page(0, lines)
        result['regions'] = REGIONS
        self.ir = build_test_ir([result])

    def test_ir_has_one_code_element_and_validates(self):
        import sys
        from . import ROOT
        elements = self.ir['pages'][0]['elements']
        code = [e for e in elements if (e.get('style') or {}).get('keep_lines')]
        self.assertEqual(len(code), 1)
        self.assertEqual(len(code[0]['lines']), 4)
        self.assertEqual(self.ir['pages'][0]['reading_order'], [e['element_id'] for e in elements])
        sys.path.insert(0, str(ROOT / 'docs/requirements/contracts'))
        from validate_contracts import validate_semantics
        validate_semantics(self.ir)

    def test_word_keeps_the_lines_and_their_indent(self):
        """Monospace letters here are 20 px wide (line width over its length), so a line starting 80 px right of
        the block is indented by four spaces."""
        document = docx.Document(io.BytesIO(write_docx(self.ir)))
        code = next(p for p in document.paragraphs if p.text.startswith('class DIEM'))
        self.assertEqual(code.text.split('\n'), ['class DIEM', '{', '    int x, y;', '};'])
        self.assertEqual({r.font.name for r in code.runs if r.text.strip()}, {'Courier New'})
        self.assertNotIn('\n', next(p for p in document.paragraphs if p.text.startswith('Ví dụ')).text)


if __name__ == '__main__':
    unittest.main()
