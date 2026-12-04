"""T022: DOCX opens with python-docx, text is runs (NFC), no text boxes or absolute positioning."""
import io
import unicodedata
import unittest
import zipfile

import docx

from scan_service.export.docx_writer import write_docx
from .test_ir_builder import LINES, build_test_ir, page


class DocxWriterTests(unittest.TestCase):
    def setUp(self):
        decomposed = [dict(line) for line in LINES]
        decomposed[0]['text'] = unicodedata.normalize('NFD', decomposed[0]['text'])
        self.ir = build_test_ir([page(0, decomposed), page(1, LINES)])

    def test_opens_and_keeps_vietnamese_nfc(self):
        data = write_docx(self.ir)
        document = docx.Document(io.BytesIO(data))
        text = '\n'.join(p.text for p in document.paragraphs)
        self.assertIn('Cộng hòa xã hội chủ nghĩa Việt Nam', text)
        self.assertEqual(text, unicodedata.normalize('NFC', text))
        self.assertIn('Đoạn thứ hai', text)

    def test_no_text_boxes_or_anchors(self):
        xml = zipfile.ZipFile(io.BytesIO(write_docx(self.ir))).read('word/document.xml').decode('utf-8')
        for tag in ('w:txbxContent', 'wp:anchor', 'v:textbox', 'w:framePr', 'wps:txbx'):
            self.assertNotIn(tag, xml)

    def test_pages_are_separated_by_page_break(self):
        xml = zipfile.ZipFile(io.BytesIO(write_docx(self.ir))).read('word/document.xml').decode('utf-8')
        self.assertEqual(xml.count('w:type="page"'), 1)


if __name__ == '__main__':
    unittest.main()
