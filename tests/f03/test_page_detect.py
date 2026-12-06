"""T090: automatic page crop (SC-003) from the colour of the paper, used when the user gave no corners.

Synthetic photos only: a printed page warped onto a cluttered desk (wood-brown, a skin-coloured hand on one edge,
a separate white card). The 13 real demo photos are measured offline (outputs/, personal data, not in git).
"""
import unittest

import cv2
import numpy as np

from .support import text_page_png
from scan_service.adapters import dewarp, page_detect


def printed_page(width=700, height=990):
    data = text_page_png(lines=[f'Dong van ban mau so {i} kiem tra cat trang' for i in range(14)],
                         width=width, height=height)
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def desk(width=1500, height=2000, seed=0):
    """Brown wood with darker streaks and noise, like the demo photos' desk."""
    rng = np.random.default_rng(seed)
    img = np.empty((height, width, 3), np.float32)
    img[:] = (40, 75, 120)                                   # BGR brown
    streaks = (np.sin(np.arange(width) / 23.0) * 18)[None, :, None]
    img += streaks + rng.normal(0, 6, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def place(canvas, page, quad):
    h, w = page.shape[:2]
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]), np.float32(quad))
    size = (canvas.shape[1], canvas.shape[0])
    warped = cv2.warpPerspective(page, H, size, flags=cv2.INTER_LINEAR)
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), H, size, flags=cv2.INTER_NEAREST)
    out = canvas.copy()
    out[mask > 0] = warped[mask > 0]
    return out


def iou(a, b, shape):
    ma = np.zeros(shape[:2], np.uint8)
    mb = ma.copy()
    cv2.fillPoly(ma, [np.int32(np.round(a))], 1)
    cv2.fillPoly(mb, [np.int32(np.round(b))], 1)
    return np.logical_and(ma, mb).sum() / np.logical_or(ma, mb).sum()


QUAD = [[330, 260], [1230, 360], [1130, 1700], [230, 1610]]          # tilted page, tl tr br bl


class DetectPageTests(unittest.TestCase):
    def test_tilted_page_on_a_wooden_desk(self):
        photo = place(desk(), printed_page(), QUAD)
        quad, info = page_detect.detect_page(photo)
        self.assertIsNotNone(quad, info)
        self.assertGreater(iou(quad, QUAD, photo.shape), 0.95)
        self.assertEqual(np.asarray(quad).shape, (4, 2))

    def test_corners_are_ordered_tl_tr_br_bl(self):
        photo = place(desk(), printed_page(), QUAD)
        quad, _ = page_detect.detect_page(photo)
        for got, want in zip(np.asarray(quad), QUAD):
            self.assertLess(np.linalg.norm(got - np.float32(want)), 40)

    def test_a_hand_on_the_edge_and_a_white_card_aside_are_ignored(self):
        photo = place(desk(seed=1), printed_page(), QUAD)
        cv2.ellipse(photo, (250, 900), (170, 90), 15, 0, 360, (150, 175, 225), -1)      # skin-coloured hand
        cv2.rectangle(photo, (1300, 1750), (1480, 1980), (235, 238, 240), -1)           # white card, off-centre
        quad, info = page_detect.detect_page(photo)
        self.assertIsNotNone(quad, info)
        self.assertGreater(iou(quad, QUAD, photo.shape), 0.93)

    def test_dark_frame_without_paper_gives_none(self):
        quad, info = page_detect.detect_page(desk(seed=2))
        self.assertIsNone(quad)
        self.assertIn('reason', info)

    def test_a_white_shape_that_is_not_a_sheet_is_not_trusted(self):
        """Low `fill` (quad mostly not paper, as on demo photo 3040): better no crop (old behaviour) than a wrong one."""
        photo = desk(seed=3)
        cv2.fillPoly(photo, [np.int32([[750, 250], [1350, 1750], [150, 1750]])], (240, 240, 240))
        quad, info = page_detect.detect_page(photo)
        self.assertIsNone(quad, info)
        self.assertLess(info['fill'], page_detect.MIN_FILL)

    def test_tiny_paper_is_not_a_page(self):
        photo = place(desk(seed=4), printed_page(140, 200), [[700, 900], [840, 900], [840, 1100], [700, 1100]])
        quad, info = page_detect.detect_page(photo)
        self.assertIsNone(quad, info)


class PreparePageAutoCornersTests(unittest.TestCase):
    def test_auto_corners_only_when_enabled(self):
        photo = place(desk(), printed_page(), QUAD)
        self.assertIsNone(dewarp.auto_corners(photo, {'dewarp': 'uvdoc'}))
        quad = dewarp.auto_corners(photo, {'dewarp': 'uvdoc', 'auto_corners': 'paper'})
        self.assertGreater(iou(quad, QUAD, photo.shape), 0.95)

    def test_uvdoc_path_uses_the_auto_quad_like_user_corners(self):
        """UVDoc itself is swapped for a pass-through here; the real net is covered in test_dewarp.py."""
        photo = place(desk(), printed_page(), QUAD)
        config = {'dewarp': 'uvdoc', 'auto_corners': 'paper', 'user_corner_margin': 0.06}
        seen = {}

        def fake_uvdoc(image, model=None):
            seen['shape'] = image.shape
            return image
        out, matrix, info = dewarp.prepare_page(photo, None, 0, config, model=object(), _uvdoc=fake_uvdoc)
        self.assertEqual(info['corners_source'], 'auto')
        self.assertAlmostEqual(info['margin'], 0.06)
        self.assertLess(seen['shape'][0], photo.shape[0] * 0.9, 'the photo was cropped before UVDoc')
        self.assertIn('auto', info)

    def test_untrusted_detection_keeps_the_whole_photo(self):
        photo = desk(seed=2)
        config = {'dewarp': 'uvdoc', 'auto_corners': 'paper', 'user_corner_margin': 0.06}
        out, matrix, info = dewarp.prepare_page(photo, None, 0, config, model=object(), _uvdoc=lambda im, model=None: im)
        self.assertEqual(info['corners_source'], 'none')
        np.testing.assert_allclose(matrix, np.eye(3))
        self.assertEqual(out.shape, photo.shape)


if __name__ == '__main__':
    unittest.main()
