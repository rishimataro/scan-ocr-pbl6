"""T076: page flattening (UVDoc) in the geometry step (research R2, update 05/12/2026).

The UVDoc weights are local (models/dewarp/, pinned in configs/f03_external_models.json). Tests that need them
skip with a reason when the file is missing; nothing is mocked.
"""
import json
import unittest

import cv2
import numpy as np

from . import ROOT
from .support import text_page_png
from scan_service.adapters import dewarp
from scan_service.adapters.geometry import rectify
from scan_service.adapters.orientation import axis_score
from scan_service import model_lock

EXTERNAL = ROOT / 'configs/f03_external_models.json'
UVDOC = ROOT / 'models/dewarp/uvdoc_best_model.pkl'
CONFIG = {'dewarp': 'uvdoc', 'dewarp_profile': 'uvdocBest', 'user_corner_margin': 0.06}


def page(lines=16):
    data = text_page_png(lines=[f'Dong van ban mau so {i} de kiem tra lam phang' for i in range(lines)],
                         width=900, height=1200)
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def bent_on_desk(img, amplitude=40, border=100):
    """The page bowed like a held sheet, lying on a dark desk (UVDoc expects some background)."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    bent = cv2.remap(img, xx, yy - amplitude * np.sin(np.pi * xx / w), cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    canvas = np.full((h + 2 * border, w + 2 * border, 3), 60, np.uint8)
    canvas[border:border + h, border:border + w] = bent
    return canvas


class ExpandQuadTests(unittest.TestCase):
    def test_expands_about_the_centre_and_clamps(self):
        quad = [[100, 100], [300, 100], [300, 500], [100, 500]]
        out = dewarp.expand_quad(quad, 0.1, 1000, 1000)
        np.testing.assert_allclose(out, [[90, 80], [310, 80], [310, 520], [90, 520]])
        clamped = dewarp.expand_quad([[0, 0], [99, 0], [99, 99], [0, 99]], 0.5, 100, 100)
        self.assertTrue((clamped >= 0).all() and (clamped <= 99).all())

    def test_disabled_is_exactly_the_old_rectify(self):
        img = page()
        corners = [[20, 30], [870, 25], [880, 1180], [15, 1170]]
        for c in (corners, None):
            with self.subTest(corners=c is not None):
                got, matrix, info = dewarp.prepare_page(img, c, 90, {'dewarp': 'none'})
                want, want_matrix, want_info = rectify(img, c, 90, auto=c is None)
                np.testing.assert_array_equal(got, want)
                np.testing.assert_allclose(matrix, want_matrix)
                self.assertEqual(info['dewarp'], 'none')
                self.assertEqual(info['corners_source'], want_info['corners_source'])


class ExternalManifestTests(unittest.TestCase):
    def test_manifest_pins_both_models(self):
        manifest = json.loads(EXTERNAL.read_text(encoding='utf-8'))
        profiles = {p['id']: p for p in manifest['profiles']}
        self.assertEqual(set(profiles), {'uvdocBest', 'ppocrV5ServerDet', 'ppDocLayoutV3', 'slanextWired',
                                         'rtdetrWiredTableCellDet'})
        for key in ('ppDocLayoutV3', 'slanextWired', 'rtdetrWiredTableCellDet'):     # T093: structure only
            self.assertIn('VietOCR', profiles[key]['description'])
            self.assertEqual(profiles[key]['rights']['license'], 'Apache-2.0')
        for profile in profiles.values():
            self.assertRegex(profile['checkpoint']['sha256'], r'^[0-9a-f]{64}$')
            self.assertIn('license', profile['rights'])
            self.assertIn('commit', profile['source'])

    def test_lock_searches_the_external_manifest_and_refuses_a_wrong_hash(self):
        with self.assertRaises(model_lock.ModelLockError):
            model_lock.verify_profiles(('uvdocBest',), extra_manifests=())        # not in the F01 manifest
        broken = json.loads(EXTERNAL.read_text(encoding='utf-8'))
        broken['profiles'][0]['checkpoint']['sha256'] = '0' * 64
        import tempfile
        from pathlib import Path
        path = Path(tempfile.mkdtemp()) / 'external.json'
        path.write_text(json.dumps(broken), encoding='utf-8')
        if (ROOT / broken['profiles'][0]['checkpoint']['path']).is_file():
            with self.assertRaises(model_lock.ModelLockError):
                model_lock.verify_profiles((broken['profiles'][0]['id'],), extra_manifests=(path,))


@unittest.skipUnless(UVDOC.is_file(), 'Thiếu trọng số UVDoc (models/dewarp/uvdoc_best_model.pkl).')
class UvdocTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        locked = model_lock.verify_profiles(('uvdocBest',), extra_manifests=(EXTERNAL,))
        cls.model = dewarp.load_model(locked['uvdocBest']['path'])

    def test_bent_page_lines_become_straight_without_corners(self):
        flat, bent = page(), bent_on_desk(page())
        out, matrix, info = dewarp.prepare_page(bent, None, 0, CONFIG, self.model)
        self.assertLess(axis_score(bent), 0.2)
        self.assertGreater(axis_score(out), 0.6, 'UVDoc should restore straight text lines')
        self.assertGreater(axis_score(out), axis_score(flat) - 0.15)
        self.assertEqual((info['dewarp'], info['corners_source']), ('uvdoc', 'none'))
        np.testing.assert_allclose(matrix, np.eye(3))

    def test_user_corners_are_widened_then_flattened_then_rotated(self):
        bent = bent_on_desk(page())
        h, w = bent.shape[:2]
        corners = [[100, 100], [w - 100, 100], [w - 100, h - 100], [100, h - 100]]
        out, matrix, info = dewarp.prepare_page(bent, corners, 90, CONFIG, self.model)
        self.assertEqual(info['corners_source'], 'user')
        self.assertAlmostEqual(info['margin'], 0.06)
        self.assertGreater(out.shape[1], out.shape[0], 'rotation 90 turns the portrait page to landscape')
        upright = cv2.rotate(out, cv2.ROTATE_90_COUNTERCLOCKWISE)
        self.assertGreater(axis_score(upright), 0.6)
        widened = dewarp.expand_quad(corners, 0.06, w, h)
        src = np.float32([[*widened[0], 1]]).T
        mapped = matrix @ src
        self.assertLess(np.abs(mapped[:2, 0] / mapped[2, 0] - [out.shape[1] - 1, 0]).max(), 2.0,
                        'top-left of the widened quad lands top-right after the 90 degree turn')


if __name__ == '__main__':
    unittest.main()
