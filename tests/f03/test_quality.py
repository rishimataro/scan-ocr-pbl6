"""T040: quality flags (FR-003) in document_pages.prepare_json.quality, and operation 6 (GET/POST .../quality).

Thresholds come from the real profile (fitted on validation by scripts/calibrate_quality.py). The images here are
synthetic and clearly degraded; this checks the wiring and the direction of each flag, not detection accuracy.
"""
import io
import time
import unittest

import cv2
import numpy as np

from .support import temp_settings, text_page_png
from scan_service.adapters.quality import FLAGS, assess, report
from scan_service.config import Settings


def page(lines=8):
    img = cv2.imdecode(np.frombuffer(text_page_png(lines=[f'Dong chu so {i} kiem tra chat luong anh' for i in range(lines)],
                                                   width=900, height=1200), np.uint8), cv2.IMREAD_COLOR)
    return (img.astype(np.float32) * 0.8).astype(np.uint8)          # paper ~205, like a phone photo


def blurred(img):
    return cv2.GaussianBlur(img, (0, 0), 3.0)


def dark(img):
    return (img.astype(np.float32) * 0.25).astype(np.uint8)


def glare(img):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    spot = np.exp(-((yy - 0.4 * h) ** 2 + (xx - 0.5 * w) ** 2) / (2 * (0.12 * max(h, w)) ** 2))
    return np.clip(img.astype(np.float32) + 255 * 0.9 * spot[..., None], 0, 255).astype(np.uint8)


def png(img):
    ok, data = cv2.imencode('.png', img)
    assert ok
    return data.tobytes()


class QualityFlagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = Settings().profile()['quality']

    def test_profile_thresholds_are_fitted_with_evidence(self):
        self.assertEqual(set(self.config['thresholds']), {'blur_sharpness_below', 'dark_p95_below', 'glare_frac_above'})
        self.assertIn('quality_calibration_', self.config['evidence'])

    def test_each_degradation_sets_its_flag(self):
        base = page()
        cases = {'clean': (base, set()), 'blur': (blurred(base), {'blur'}), 'dark': (dark(base), {'dark'}),
                 'glare': (glare(base), {'glare'})}
        for name, (img, expected) in cases.items():
            with self.subTest(name):
                record = assess(img, self.config)
                self.assertEqual(set(record['flags']), expected, record['features'])
                self.assertEqual(record['status'], 'ready')
                for flag in FLAGS:
                    self.assertEqual(record[flag], flag in expected)
                self.assertEqual(record['severity'], 'clean' if not expected else 'mild')
                self.assertAlmostEqual(record['score'], 1 - len(expected) / 3, places=4)

    def test_missing_thresholds_refuse(self):
        with self.assertRaises(ValueError):
            assess(page(), {'thresholds': None})

    def test_report_matches_quality_schema(self):
        import sys
        from . import ROOT
        sys.path.insert(0, str(ROOT / 'docs/requirements/contracts'))
        from validate_contracts import validate_api_schema
        pending = report('00000000-0000-4000-8000-000000000002', None)
        self.assertEqual(pending['status'], 'pending')
        ready = report('00000000-0000-4000-8000-000000000002', assess(blurred(page()), self.config))
        for body in (pending, ready):
            validate_api_schema('Quality', body)


def wait_job(client, headers, job_id, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        job = client.get(f'/api/v1/jobs/{job_id}', headers=headers).json()
        if job['status'] not in ('QUEUED', 'RUNNING'):
            return job
        time.sleep(0.05)
    raise AssertionError('quality job did not finish')


class QualityApiTests(unittest.TestCase):
    def test_operation_6_queue_then_read(self):
        from fastapi.testclient import TestClient
        from scan_service.api import create_app
        settings, _ = temp_settings()
        with TestClient(create_app(settings)) as client:
            headers = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
            doc = client.post('/api/v1/documents', json={'title': 'Mờ', 'locale': 'vi-VN'}, headers=headers).json()
            up = client.post(f"/api/v1/documents/{doc['id']}/sources", headers=headers,
                             files=[('files', ('mo.png', png(blurred(page())), 'image/png'))]).json()
            page_id = up['pages'][0]['id']
            url = f"/api/v1/documents/{doc['id']}/pages/{page_id}/quality"
            first = client.get(url, headers=headers)
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json()['status'], 'pending')
            queued = client.post(url, headers=headers)
            self.assertEqual(queued.status_code, 202, queued.text)
            self.assertEqual(queued.json()['kind'], 'quality')
            self.assertEqual(wait_job(client, headers, queued.json()['id'])['status'], 'SUCCEEDED')
            ready = client.get(url, headers=headers).json()
            self.assertEqual(ready['status'], 'ready')
            self.assertIn('blur', ready['flags'])
            self.assertEqual(ready['severity'], 'mild')
            stored = client.app.state.store.get_page(page_id)['prepare_json']['quality']
            self.assertTrue(stored['blur'])
            self.assertIn('score', stored)
            # re-cropping invalidates the stored assessment (operation 5)
            client.patch(f"/api/v1/documents/{doc['id']}/pages/{page_id}/prepare", headers=headers,
                         json={'rotation': 0, 'corners': [[10, 10], [880, 12], [885, 1180], [8, 1190]]})
            self.assertEqual(client.get(url, headers=headers).json()['status'], 'pending')
            # another device cannot read it
            other = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
            self.assertEqual(client.get(url, headers=other).status_code, 404)
            self.assertEqual(client.post(url, headers=other).status_code, 404)

    def test_corrupt_page_quality_job_fails_with_status_failed(self):
        from fastapi.testclient import TestClient
        from scan_service.api import create_app
        from .support import truncated_jpeg
        settings, _ = temp_settings()
        with TestClient(create_app(settings)) as client:
            headers = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
            doc = client.post('/api/v1/documents', json={'title': 'Hỏng', 'locale': 'vi-VN'}, headers=headers).json()
            up = client.post(f"/api/v1/documents/{doc['id']}/sources", headers=headers,
                             files=[('files', ('broken.jpg', truncated_jpeg(), 'image/jpeg'))]).json()
            url = f"/api/v1/documents/{doc['id']}/pages/{up['pages'][0]['id']}/quality"
            job = wait_job(client, headers, client.post(url, headers=headers).json()['id'])
            self.assertEqual(job['status'], 'FAILED')
            self.assertTrue(job['warnings'])
            self.assertEqual(client.get(url, headers=headers).json()['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
