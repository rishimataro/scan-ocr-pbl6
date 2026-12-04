"""T023: end-to-end on one DocLayNet validation page with the real models (no mocks).

Skipped by default on CPU-only machines (measured ~110 s/page in the audit); run with F03_RUN_HEAVY=1.
"""
import io
import time
import unittest

import docx
from fastapi.testclient import TestClient

from . import ROOT
from .support import HEAVY, HEAVY_REASON, temp_settings
from scan_service.api import create_app

VAL_PAGE = sorted((ROOT / 'data/DocLayNet/Val Set/HR').glob('*.png'))[0]


@unittest.skipUnless(HEAVY, HEAVY_REASON)
class SinglePagePipelineTests(unittest.TestCase):
    def test_single_page_to_docx(self):
        settings, _ = temp_settings(lock_profiles=None)
        with TestClient(create_app(settings)) as client:
            headers = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
            doc = client.post('/api/v1/documents', json={'title': 'DocLayNet val', 'locale': 'vi-VN'}, headers=headers).json()
            client.post(f"/api/v1/documents/{doc['id']}/sources", headers=headers,
                        files=[('files', (VAL_PAGE.name, VAL_PAGE.read_bytes(), 'image/png'))])
            job = client.post(f"/api/v1/documents/{doc['id']}/jobs", headers={**headers, 'Idempotency-Key': 'e2e-00001'},
                              json={'profile_id': 'auto-v1'}).json()
            end = time.monotonic() + 1800
            while time.monotonic() < end:
                job = client.get(f"/api/v1/jobs/{job['id']}", headers=headers).json()
                if job['status'] not in ('QUEUED', 'RUNNING'):
                    break
                time.sleep(1)
            self.assertEqual(job['status'], 'SUCCEEDED', job)
            store = client.app.state.store
            revision = store.get_revision(job['revision_id'])
            self.assertTrue(any('@sha256:' in ref for ref in revision['ir']['model_refs']))
            self.assertIn('enhance_uncalibrated', revision['ir']['warnings'])
            stages = {s['stage'] for s in store.stages(job['id'])}
            self.assertTrue({'geometry', 'quality', 'enhance', 'lines', 'recognize', 'ir'} <= stages)
            # US2: quality evaluated (not SKIPPED) and orientation checked on an upright val page
            quality_stage = [s for s in store.stages(job['id']) if s['stage'] == 'quality'][0]
            self.assertEqual(quality_stage['state'], 'SUCCEEDED', quality_stage)
            self.assertNotIn('quality_not_evaluated', revision['ir']['warnings'])
            prepare = store.list_pages(doc['id'])[0]['prepare_json']
            self.assertEqual(prepare['quality']['status'], 'ready')
            self.assertIn(prepare['orientation']['rotation'], (0,), prepare['orientation'])
            export_job = client.post(f"/api/v1/documents/{doc['id']}/exports", headers={**headers, 'Idempotency-Key': 'e2e-exp-1'},
                                     json={'revision_id': job['revision_id'], 'format': 'docx', 'mode': 'editable',
                                           'pdf_kind': None, 'allow_partial': False, 'include_unreviewed': True}).json()
            while export_job['status'] in ('QUEUED', 'RUNNING'):
                time.sleep(0.5)
                export_job = client.get(f"/api/v1/jobs/{export_job['id']}", headers=headers).json()
            self.assertEqual(export_job['status'], 'SUCCEEDED', export_job)
            data = client.get(f"/api/v1/exports/{export_job['output_id']}/download", headers=headers).content
            document = docx.Document(io.BytesIO(data))
            self.assertGreater(sum(len(p.text) for p in document.paragraphs), 0)


if __name__ == '__main__':
    unittest.main()
