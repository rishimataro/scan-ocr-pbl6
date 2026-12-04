"""T019: the fast greedy decode returns exactly the strings of vietocr translate() (R6, FR-009).

A small subset always runs; the full 555 N2 val crops run with F03_RUN_HEAVY=1 (quickstart V2).
Validation crops only: the test split is never touched.
"""
import unittest

from PIL import Image

from . import ROOT
from .support import HEAVY

LABELS = ROOT / 'data/n2_ocr_lines/labels'


def val_crops(limit=None):
    items = []
    for variant in ('scan', 'esp_raw', 'esp_1a'):
        for line in (LABELS / f'val_{variant}.txt').read_text(encoding='utf-8').splitlines():
            if line.strip():
                items.append(ROOT / 'data/n2_ocr_lines' / line.split('\t', 1)[0])
    return items if limit is None else items[::max(1, len(items) // limit)][:limit]


class RecognizerEquivalenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from scan_service.adapters.recognizer import Recognizer
        cls.recognizer = Recognizer(device='cpu')

    def check(self, paths):
        images = []
        for path in paths:
            with Image.open(path) as image:
                images.append(image.convert('RGB'))
        reference = self.recognizer.predict(images, fast=False)
        fast = self.recognizer.predict(images, fast=True)
        mismatches = [i for i, (a, b) in enumerate(zip(reference, fast)) if a[0] != b[0]]
        self.assertEqual(mismatches, [], f'{len(mismatches)}/{len(paths)} strings differ')
        for _, confidence in fast:
            self.assertTrue(confidence is None or 0.0 <= confidence <= 1.0)
        return len(paths)

    def test_val_set_size(self):
        self.assertEqual(len(val_crops()), 555)

    def test_subset_equivalence(self):
        self.assertEqual(self.check(val_crops(limit=24)), 24)

    @unittest.skipUnless(HEAVY, 'Toàn bộ 555 crop chạy khi F03_RUN_HEAVY=1 (quickstart V2).')
    def test_full_val_equivalence(self):
        self.assertEqual(self.check(val_crops()), 555)


if __name__ == '__main__':
    unittest.main()
