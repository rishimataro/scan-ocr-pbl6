"""T025: lines under the configured threshold -> IR warning low_confidence + yellow highlight in DOCX (FR-009)."""
import io
import json
import unittest

import docx
from docx.enum.text import WD_COLOR_INDEX

from . import ROOT
from scan_service.export.docx_writer import write_docx
from .test_ir_builder import LINES, build_test_ir, page


class LowConfidenceTests(unittest.TestCase):
    def test_profile_declares_threshold_key(self):
        profile = json.loads((ROOT / 'configs/f03_profile.json').read_text(encoding='utf-8'))
        self.assertIn('low_confidence_threshold', profile)
        threshold = profile['low_confidence_threshold']
        if threshold is not None:
            self.assertTrue(0 < threshold < 1)
            self.assertTrue(profile['low_confidence_evidence'], 'calibrated threshold needs an evidence path')

    def test_warning_and_highlight(self):
        lines = [dict(line) for line in LINES]
        lines[1]['confidence'] = 0.42
        ir = build_test_ir([page(0, lines)], low_confidence_threshold=0.8)
        flagged = [w for w in ir['pages'][0]['warnings'] if w.startswith('low_confidence:')]
        self.assertEqual(len(flagged), 1)
        self.assertEqual(ir['pages'][0]['elements'][0]['review_status'], 'needs_review')
        document = docx.Document(io.BytesIO(write_docx(ir, low_confidence_threshold=0.8)))
        runs = [run for p in document.paragraphs for run in p.runs]
        yellow = [run.text for run in runs if run.font.highlight_color == WD_COLOR_INDEX.YELLOW]
        self.assertEqual([t.strip() for t in yellow], ['Độc lập - Tự do - Hạnh phúc'])
        from scan_service.pipeline import low_confidence_lines
        listed = low_confidence_lines(ir)
        self.assertEqual([(l['text'], l['confidence']) for l in listed], [('Độc lập - Tự do - Hạnh phúc', 0.42)])

    def test_no_threshold_means_no_flags(self):
        ir = build_test_ir([page(0, LINES)], low_confidence_threshold=None)
        self.assertFalse(any(w.startswith('low_confidence') for w in ir['pages'][0]['warnings']))


if __name__ == '__main__':
    unittest.main()


class CalibrationSelectionTests(unittest.TestCase):
    def test_choose_threshold_maximises_f1_on_synthetic_rows(self):
        from calibrate_confidence import choose_threshold, line_cer
        rows = [(0.95, 0.0), (0.9, 0.02), (0.85, 0.0), (0.6, 0.5), (0.55, 0.3), (0.7, 0.05)]
        best = choose_threshold(rows, bad_cer=0.1)
        self.assertEqual(best['threshold'], 0.7)
        self.assertEqual((best['precision'], best['recall']), (1.0, 1.0))
        self.assertAlmostEqual(line_cer('Việt Nam', 'Viet Nam'), 1 / 8)

    def test_calibration_refuses_test_split(self):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/calibrate_confidence.py'), '--split', 'test',
                                 '--report', str(ROOT / 'outputs/f03/never.json')], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
