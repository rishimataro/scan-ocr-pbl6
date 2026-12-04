"""T024: a corrupt image ends FAILED with a Vietnamese message; the original stays intact; retry re-runs.

Uses the real Processor: decoding fails before any model is loaded, so nothing is mocked.
"""
import hashlib
import time
import unittest

from fastapi.testclient import TestClient

from .support import temp_settings, truncated_jpeg
from scan_service.api import create_app


def wait_status(client, headers, job_id, wanted, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        job = client.get(f'/api/v1/jobs/{job_id}', headers=headers).json()
        if job['status'] in wanted:
            return job
        time.sleep(0.1)
    raise AssertionError(f'job {job_id} did not reach {wanted}')


class JobFailureTests(unittest.TestCase):
    def test_corrupt_image_fails_keeps_original_and_retries(self):
        settings, _ = temp_settings()
        with TestClient(create_app(settings)) as client:
            headers = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
            doc = client.post('/api/v1/documents', json={'title': 'Hỏng', 'locale': 'vi-VN'}, headers=headers).json()
            data = truncated_jpeg()
            upload = client.post(f"/api/v1/documents/{doc['id']}/sources", headers=headers,
                                 files=[('files', ('broken.jpg', data, 'image/jpeg'))])
            self.assertEqual(upload.status_code, 201, upload.text)
            job = client.post(f"/api/v1/documents/{doc['id']}/jobs", headers={**headers, 'Idempotency-Key': 'fail-0001'},
                              json={'profile_id': 'auto-v1'}).json()
            failed = wait_status(client, headers, job['id'], {'FAILED', 'SUCCEEDED', 'PARTIAL'})
            self.assertEqual(failed['status'], 'FAILED')
            self.assertEqual(failed['error_code'], 'ALL_PAGES_FAILED')
            self.assertTrue(any('Không đọc được ảnh' in w for w in failed['warnings']), failed['warnings'])
            store = client.app.state.store
            art_id = upload.json()['pages'][0]['original_artifact_id']
            self.assertEqual(hashlib.sha256(store.read_artifact(art_id)).hexdigest(), hashlib.sha256(data).hexdigest())
            retry = client.post(f"/api/v1/jobs/{job['id']}/retry", headers={**headers, 'Idempotency-Key': 'retry-0001'},
                                json={'failed_pages_only': True})
            self.assertEqual(retry.status_code, 202, retry.text)
            self.assertNotEqual(retry.json()['id'], job['id'])
            again = wait_status(client, headers, retry.json()['id'], {'FAILED', 'SUCCEEDED', 'PARTIAL'})
            self.assertEqual(again['status'], 'FAILED')


if __name__ == '__main__':
    unittest.main()
