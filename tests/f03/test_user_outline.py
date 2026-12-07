"""T099: the user's page outline (points along each edge, not only 4 corners) from the app crop editor.

The app sends `outline` = 4 edges (top tl->tr, right tr->br, bottom br->bl, left bl->tl) of 2..33 points in
original pixels; the server crops along it (Coons patch, T091) before UVDoc instead of cutting a quad.
"""
import unittest

import numpy as np
from fastapi.testclient import TestClient

from .support import png_bytes, temp_settings
from .test_page_outline import bowed_on_desk, coverage, lined_page
from .test_page_detect import printed_page
from scan_service.adapters import dewarp
from scan_service.adapters.geometry import GeometryError, validate_prepare
from scan_service.api import create_app

W, H = 64, 48


def straight_outline(tl, tr, br, bl, n=3):
    line = lambda a, b: [[a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t] for t in np.linspace(0, 1, n)]
    return [line(tl, tr), line(tr, br), line(br, bl), line(bl, tl)]


OUTLINE = straight_outline([2, 2], [60, 3], [61, 44], [3, 45])


class ValidateTests(unittest.TestCase):
    def test_outline_gives_its_corners(self):
        prepare = validate_prepare(0, None, W, H, outline=OUTLINE)
        self.assertEqual(prepare['corners'], [[2.0, 2.0], [60.0, 3.0], [61.0, 44.0], [3.0, 45.0]])
        self.assertEqual(len(prepare['outline']), 4)
        self.assertEqual(len(prepare['outline'][0]), 3)

    def test_no_outline_keeps_the_quad_contract(self):
        prepare = validate_prepare(0, [[2, 2], [60, 3], [61, 44], [3, 45]], W, H)
        self.assertIsNone(prepare['outline'])

    def test_bad_outlines_are_refused(self):
        gap = [list(e) for e in OUTLINE]
        gap[1] = [[50, 10]] + gap[1][1:]                                  # right edge does not start at TR
        outside = [list(e) for e in OUTLINE]
        outside[0] = [outside[0][0], [30, -5], outside[0][2]]
        three = OUTLINE[:3]
        lonely = [e[:1] for e in OUTLINE]
        many = [[[2 + i * 0.5, 2] for i in range(40)]] + OUTLINE[1:]
        for name, outline in (('gap', gap), ('outside', outside), ('three edges', three), ('one point', lonely),
                              ('too many', many)):
            with self.subTest(name), self.assertRaises(GeometryError):
                validate_prepare(0, None, W, H, outline=outline)

    def test_corners_must_match_the_outline(self):
        with self.assertRaises(GeometryError):
            validate_prepare(0, [[0, 0], [60, 3], [61, 44], [3, 45]], W, H, outline=OUTLINE)


class PreparePageTests(unittest.TestCase):
    CONFIG = {'dewarp': 'uvdoc', 'auto_corners': 'outline', 'user_corner_margin': 0.06}

    def test_user_outline_is_cropped_along_its_curve(self):
        photo, paper = bowed_on_desk(printed_page(800, 1100))
        x0, y0, w, h, bow = 350, 250, 800, 1100, 48
        xs = np.linspace(0, w - 1, 9)
        top = [[x0 + x, y0 - bow * np.sin(np.pi * x / (w - 1))] for x in xs]
        bottom = [[x0 + x, y0 + h - 1 - bow * np.sin(np.pi * x / (w - 1))] for x in xs[::-1]]
        right = [[x0 + w - 1, y0 + y] for y in np.linspace(0, h - 1, 5)]
        left = [[x0, y0 + y] for y in np.linspace(h - 1, 0, 5)]
        outline = [top, right, bottom, left]
        self.assertGreater(coverage(np.vstack([np.array(e[:-1]) for e in outline]), paper), 0.99)
        seen = {}

        def fake_uvdoc(image, model=None):
            seen['shape'] = image.shape
            return image
        out, matrix, info = dewarp.prepare_page(photo, [top[0], right[0], bottom[0], left[0]], 0, self.CONFIG,
                                                model=object(), _uvdoc=fake_uvdoc, outline=outline)
        self.assertEqual((info['corners_source'], info['crop']), ('user', 'outline'))
        self.assertEqual(len(info['outline']), 4)
        self.assertIn('shape', seen)

    def test_user_outline_without_uvdoc(self):
        photo, _ = bowed_on_desk(lined_page())
        outline = straight_outline([350, 250], [1149, 250], [1149, 1349], [350, 1349], n=5)
        out, matrix, info = dewarp.prepare_page(photo, None, 0, {'dewarp': 'none'}, outline=outline)
        self.assertEqual((info['dewarp'], info['crop'], info['corners_source']), ('outline', 'outline', 'user'))
        self.assertEqual(out.shape[:2], (1100, 800))


class ApiTests(unittest.TestCase):
    def test_patch_prepare_with_outline(self):
        settings, _ = temp_settings()
        client = TestClient(create_app(settings, start_worker=False))
        headers = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
        doc_id = client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'}, headers=headers).json()['id']
        page_id = client.post(f'/api/v1/documents/{doc_id}/sources', headers=headers,
                              files=[('files', ('a.png', png_bytes(), 'image/png'))]).json()['pages'][0]['id']
        ok = client.patch(f'/api/v1/documents/{doc_id}/pages/{page_id}/prepare', headers=headers,
                          json={'rotation': 0, 'corners': None, 'outline': OUTLINE})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json()['prepare']['outline'][2][0], [61.0, 44.0])
        self.assertEqual(ok.json()['prepare']['corners'][0], [2.0, 2.0])
        from .test_contracts import validate_api_schema
        validate_api_schema('Page', ok.json())
        quad_only = client.patch(f'/api/v1/documents/{doc_id}/pages/{page_id}/prepare', headers=headers,
                                 json={'rotation': 0, 'corners': [[1, 1], [60, 2], [62, 45], [2, 46]]})
        self.assertEqual(quad_only.status_code, 200, quad_only.text)
        self.assertIsNone(quad_only.json()['prepare'].get('outline'), 'a new quad replaces an old outline')
        gap = [list(e) for e in OUTLINE]
        gap[1] = [[50, 10]] + gap[1][1:]
        bad = client.patch(f'/api/v1/documents/{doc_id}/pages/{page_id}/prepare', headers=headers,
                           json={'rotation': 0, 'corners': None, 'outline': gap})
        self.assertEqual(bad.status_code, 422)


class PipelineTests(unittest.TestCase):
    def test_processor_passes_the_stored_outline(self):
        from scan_service.pipeline import Processor
        settings, _ = temp_settings()
        proc = Processor.__new__(Processor)
        proc.geometry_config = lambda: {'dewarp': 'none'}
        photo, _ = bowed_on_desk(lined_page())
        outline = straight_outline([350, 250], [1149, 250], [1149, 1349], [350, 1349], n=5)
        image, matrix, info = proc.prepare_geometry(photo, {'rotation': 0, 'corners': None, 'outline': outline})
        self.assertEqual(info['crop'], 'outline')
        self.assertEqual(image.shape[:2], (1100, 800))


if __name__ == '__main__':
    unittest.main()
