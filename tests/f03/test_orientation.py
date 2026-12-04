"""T041: page orientation (spec edge case: page turned 90/180/270 degrees). Unsure -> warning, never a blind rotation.

Light tests use the axis step only (no model). The heavy test reads real DocLayNet *validation* pages with the deployed
VietOCR (F03_RUN_HEAVY=1); it checks the wiring on a few pages, not orientation accuracy.
"""
import unittest

import cv2
import numpy as np

from . import ROOT
from .support import HEAVY, HEAVY_REASON, text_page_png
from scan_service.adapters.orientation import _rotate, axis_score, detect
from scan_service.config import Settings

HOLDOUT = sorted((ROOT / 'data/DocLayNet/Val Set/HR').glob('*.png'))[100:]     # held-out half of the calibration


def synthetic_page():
    data = text_page_png(lines=[f'Dong thu {i} cua trang van ban mau' for i in range(10)], width=900, height=1200)
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


class OrientationLightTests(unittest.TestCase):
    def test_axis_score_sign_follows_line_direction(self):
        img = synthetic_page()
        for rotation in (0, 90, 180, 270):
            with self.subTest(rotation=rotation):
                score = axis_score(_rotate(img, rotation))
                self.assertGreater(score, 0) if rotation in (0, 180) else self.assertLess(score, 0)

    def test_blank_page_is_not_rotated(self):
        blank = np.full((800, 600, 3), 230, np.uint8)
        result = detect(blank, {'axis_margin': 0.1, 'flip_margin': 0.01})
        self.assertEqual((result['rotation'], result['confident'], result['reason']), (0, False, 'blank'))

    def test_inside_axis_margin_is_uncertain(self):
        result = detect(synthetic_page(), {'axis_margin': 1e6, 'flip_margin': 0.01})
        self.assertEqual((result['rotation'], result['confident'], result['reason']), (0, False, 'axis_uncertain'))

    def test_flip_decision_rules_with_scripted_confidences(self):
        """Decision logic only: a scripted reader returns fixed confidences (upright call first, then 180).
        The real VietOCR confidences are exercised by the heavy test below."""
        def reader(up, down):
            calls = []

            def read_boxes(img, boxes):
                calls.append(len(boxes))
                value = up if len(calls) == 1 else down
                return [('x', value) for _ in boxes]
            return read_boxes
        config = {'axis_margin': 0.01, 'flip_margin': 0.05, 'sample_lines': 5}
        img = synthetic_page()
        cases = {
            'upright_wins': (img, 0.9, 0.3, (0, True, 'ok')),
            'flipped_wins': (img, 0.3, 0.9, (180, True, 'ok')),
            'sideways_then_flipped': (_rotate(img, 90), 0.3, 0.9, (270, True, 'ok')),
            'too_close': (img, 0.60, 0.58, (0, False, 'flip_uncertain')),
            'no_confidence': (img, None, None, (0, False, 'no_lines')),
        }
        for name, (page, up, down, expected) in cases.items():
            with self.subTest(name):
                result = detect(page, config, reader(up, down))
                self.assertEqual((result['rotation'], result['confident'], result['reason']), expected, result)
                self.assertGreater(result['lines'], 0)
        self.assertEqual(detect(img, config)['reason'], 'no_recognizer')

    def test_profile_margins_are_fitted_with_evidence(self):
        config = Settings().profile()['orientation']
        self.assertIsNotNone(config['axis_margin'])
        self.assertIsNotNone(config['flip_margin'])
        self.assertIn('orientation_calibration_', config['evidence'])


@unittest.skipUnless(HEAVY, HEAVY_REASON)
class OrientationHeavyTests(unittest.TestCase):
    def test_real_val_pages_rotations_are_recovered_or_flagged(self):
        from scan_service.adapters.recognizer import Recognizer
        config = Settings().profile()['orientation']
        recognizer = Recognizer('cpu', fast_default=True)
        for path in HOLDOUT[:3]:
            img = cv2.imread(str(path))
            for applied in (90, 180, 270):
                with self.subTest(page=path.name[:12], applied=applied):
                    result = detect(_rotate(img, applied), config, recognizer.read_boxes)
                    if result['confident']:
                        self.assertEqual((applied + result['rotation']) % 360, 0, result)
                    else:
                        self.assertEqual(result['rotation'], 0, result)   # unsure: leave it, caller warns


if __name__ == '__main__':
    unittest.main()
