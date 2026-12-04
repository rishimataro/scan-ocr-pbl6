"""T020: corner validation and rectification (data-model.md document_pages.prepare_json)."""
import unittest

import numpy as np

from scan_service.adapters.geometry import GeometryError, rectify, validate_prepare

W, H = 400, 300
GOOD = [[20, 10], [380, 30], [370, 290], [30, 280]]


class GeometryTests(unittest.TestCase):
    def test_valid_corners_and_rotations(self):
        for rotation in (0, 90, 180, 270):
            self.assertEqual(validate_prepare(rotation, GOOD, W, H)['rotation'], rotation)
        self.assertIsNone(validate_prepare(0, None, W, H)['corners'])

    def test_invalid_inputs_raise(self):
        bad = {'rotation': (45, GOOD), 'outside': (0, [[-5, 0], [380, 30], [370, 290], [30, 280]]),
               'bowtie': (0, [[20, 10], [370, 290], [380, 30], [30, 280]]),
               'wrong_order': (0, [[380, 30], [370, 290], [30, 280], [20, 10]]),
               'three': (0, GOOD[:3]), 'tiny': (0, [[0, 0], [10, 0], [10, 10], [0, 10]])}
        for name, (rotation, corners) in bad.items():
            with self.subTest(name), self.assertRaises(GeometryError):
                validate_prepare(rotation, corners, W, H)

    def test_rectify_maps_corners_to_canonical_frame(self):
        img = np.full((H, W, 3), 255, np.uint8)
        out, matrix, info = rectify(img, GOOD, 0)
        self.assertEqual(info['corners_source'], 'user')
        h, w = out.shape[:2]
        for (x, y), (cx, cy) in zip(GOOD, [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)]):
            p = matrix @ np.array([x, y, 1.0])
            self.assertAlmostEqual(p[0] / p[2], cx, delta=0.5)
            self.assertAlmostEqual(p[1] / p[2], cy, delta=0.5)
        self.assertEqual(img.min(), 255)       # input untouched

    def test_rotation_matrix_matches_rotated_pixels(self):
        img = np.zeros((H, W, 3), np.uint8)
        img[5, 7] = 255
        for rotation in (90, 180, 270):
            out, matrix, _ = rectify(img, None, rotation, auto=False)
            p = matrix @ np.array([7, 5, 1.0])
            with self.subTest(rotation=rotation):
                self.assertEqual(out[int(round(p[1])), int(round(p[0]))].max(), 255)


if __name__ == '__main__':
    unittest.main()
