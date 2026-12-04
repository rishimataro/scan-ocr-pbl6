"""T010: the 13 F03 operations exist in openapi.yaml, accept deviceBearer, and real responses match schemas."""
import subprocess
import sys
import unittest

from fastapi.testclient import TestClient
import yaml

from . import ROOT
from .support import png_bytes, temp_settings
from scan_service.api import create_app

CONTRACTS = ROOT / 'docs/requirements/contracts'
sys.path.insert(0, str(CONTRACTS))
from validate_contracts import validate_api_schema  # noqa: E402

SUBSET = [('post', '/documents'), ('post', '/documents/{document_id}/sources'),
          ('get', '/documents/{document_id}/pages'), ('patch', '/documents/{document_id}/pages/order'),
          ('patch', '/documents/{document_id}/pages/{page_id}/prepare'),
          ('get', '/documents/{document_id}/pages/{page_id}/quality'),
          ('post', '/documents/{document_id}/pages/{page_id}/quality'),
          ('post', '/documents/{document_id}/jobs'), ('get', '/jobs/{job_id}'), ('post', '/jobs/{job_id}/cancel'),
          ('post', '/jobs/{job_id}/retry'), ('post', '/documents/{document_id}/exports'),
          ('get', '/exports/{export_id}'), ('get', '/exports/{export_id}/download')]


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = yaml.safe_load((CONTRACTS / 'openapi.yaml').read_text(encoding='utf-8'))

    def test_validator_passes_after_delta(self):
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', 'validate_contracts.py'], cwd=CONTRACTS,
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('PASS', result.stdout)

    def test_device_auth_delta_present(self):
        schemes = self.api['components']['securitySchemes']
        self.assertEqual(schemes['deviceBearer'], {'type': 'http', 'scheme': 'bearer'})
        op = self.api['paths']['/auth/device']['post']
        self.assertEqual(op['security'], [])
        self.assertIn('201', op['responses'])

    def test_subset_operations_accept_device_bearer(self):
        for method, path in SUBSET:
            with self.subTest(op=f'{method} {path}'):
                security = self.api['paths'][path][method]['security']
                self.assertIn({'deviceBearer': []}, security)

    def test_live_responses_match_openapi_schemas(self):
        settings, _ = temp_settings()
        app = create_app(settings, start_worker=False)
        client = TestClient(app)
        token = client.post('/api/v1/auth/device', json={}).json()
        validate_api_schema('DeviceSession', token)
        headers = {'Authorization': f"Bearer {token['token']}"}
        doc = client.post('/api/v1/documents', json={'title': 'Hợp đồng', 'locale': 'vi-VN'}, headers=headers)
        self.assertEqual(doc.status_code, 201)
        validate_api_schema('Document', doc.json())
        doc_id = doc.json()['id']
        upload = client.post(f'/api/v1/documents/{doc_id}/sources', headers=headers,
                             files=[('files', ('a.png', png_bytes(), 'image/png'))])
        self.assertEqual(upload.status_code, 201, upload.text)
        validate_api_schema('UploadResult', upload.json())
        page_id = upload.json()['pages'][0]['id']
        prep = client.patch(f'/api/v1/documents/{doc_id}/pages/{page_id}/prepare', headers=headers,
                            json={'rotation': 90, 'corners': [[1, 1], [60, 2], [62, 45], [2, 46]]})
        self.assertEqual(prep.status_code, 200, prep.text)
        validate_api_schema('Page', prep.json())
        job = client.post(f'/api/v1/documents/{doc_id}/jobs', headers={**headers, 'Idempotency-Key': 'key-00001'},
                          json={'profile_id': 'auto-v1'})
        self.assertEqual(job.status_code, 202, job.text)
        validate_api_schema('Job', job.json())
        validate_api_schema('Job', client.get(f"/api/v1/jobs/{job.json()['id']}", headers=headers).json())
        cancel = client.post(f"/api/v1/jobs/{job.json()['id']}/cancel", headers=headers)
        self.assertEqual(cancel.status_code, 202)
        self.assertEqual(cancel.json()['status'], 'CANCELLED')
        validate_api_schema('Job', cancel.json())
        problem = client.get('/api/v1/jobs/00000000-0000-4000-8000-000000000000', headers=headers)
        self.assertEqual(problem.status_code, 404)
        validate_api_schema('Problem', problem.json())

    def test_rejections_follow_contract(self):
        settings, _ = temp_settings()
        client = TestClient(create_app(settings, start_worker=False))
        headers = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
        doc_id = client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'}, headers=headers).json()['id']
        gif = client.post(f'/api/v1/documents/{doc_id}/sources', headers=headers,
                          files=[('files', ('a.gif', b'GIF89a....', 'image/gif'))])
        self.assertEqual(gif.status_code, 415)
        big = client.post(f'/api/v1/documents/{doc_id}/sources', headers=headers,
                          files=[('files', ('big.png', png_bytes(5001, 5001, (0, 0, 0)), 'image/png'))])
        self.assertEqual(big.status_code, 413)
        page_id = client.post(f'/api/v1/documents/{doc_id}/sources', headers=headers,
                              files=[('files', ('a.png', png_bytes(), 'image/png'))]).json()['pages'][0]['id']
        bowtie = client.patch(f'/api/v1/documents/{doc_id}/pages/{page_id}/prepare', headers=headers,
                              json={'rotation': 0, 'corners': [[0, 0], [60, 45], [60, 0], [0, 45]]})
        self.assertEqual(bowtie.status_code, 422)
        self.assertEqual(bowtie.headers['content-type'], 'application/problem+json')
        missing_key = client.post(f'/api/v1/documents/{doc_id}/jobs', headers=headers, json={'profile_id': 'auto-v1'})
        self.assertEqual(missing_key.status_code, 422)

    def test_idempotent_job_creation(self):
        settings, _ = temp_settings()
        client = TestClient(create_app(settings, start_worker=False))
        headers = {'Authorization': f"Bearer {client.post('/api/v1/auth/device', json={}).json()['token']}"}
        doc_id = client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'}, headers=headers).json()['id']
        client.post(f'/api/v1/documents/{doc_id}/sources', headers=headers,
                    files=[('files', ('a.png', png_bytes(), 'image/png'))])
        keyed = {**headers, 'Idempotency-Key': 'same-key-123'}
        first = client.post(f'/api/v1/documents/{doc_id}/jobs', headers=keyed, json={'profile_id': 'auto-v1'})
        second = client.post(f'/api/v1/documents/{doc_id}/jobs', headers=keyed, json={'profile_id': 'auto-v1'})
        self.assertEqual(first.json()['id'], second.json()['id'])
        conflict = client.post(f'/api/v1/documents/{doc_id}/jobs', headers=keyed,
                               json={'profile_id': 'auto-v1', 'strict': True})
        self.assertEqual(conflict.status_code, 409)


if __name__ == '__main__':
    unittest.main()
