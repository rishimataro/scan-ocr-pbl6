"""T009: device bearer token; only the SHA-256 is stored; owner checks (FR-016)."""
from datetime import datetime, timedelta, timezone
import hashlib
import unittest

from fastapi.testclient import TestClient

from .support import temp_settings
from scan_service import auth
from scan_service.api import create_app


class AuthTests(unittest.TestCase):
    def setUp(self):
        settings, _ = temp_settings()
        self.app = create_app(settings, start_worker=False)
        self.client = TestClient(self.app)
        self.store = self.app.state.store

    def device(self):
        response = self.client.post('/api/v1/auth/device', json={'device_label': 'Pixel'})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_device_token_is_issued_and_only_hash_stored(self):
        body = self.device()
        self.assertGreaterEqual(len(body['token']), 43)
        rows = self.store.db.execute('SELECT token_hash FROM sessions').fetchall()
        self.assertEqual([r[0] for r in rows], [hashlib.sha256(body['token'].encode()).hexdigest()])
        dump = '\n'.join(self.store.db.iterdump())
        self.assertNotIn(body['token'], dump)
        user = self.store.db.execute('SELECT kind,email,password_hash FROM users').fetchone()
        self.assertEqual(tuple(user), ('device', None, None))

    def test_missing_wrong_expired_revoked_tokens_get_401(self):
        token = self.device()['token']
        cases = {'missing': {}, 'wrong': {'Authorization': 'Bearer nope'},
                 'scheme': {'Authorization': f'Basic {token}'}}
        for name, headers in cases.items():
            with self.subTest(name):
                response = self.client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'}, headers=headers)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers['content-type'], 'application/problem+json')
                self.assertEqual(response.json()['code'], 'AUTH_REQUIRED')
        headers = {'Authorization': f'Bearer {token}'}
        self.assertEqual(self.client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'},
                                          headers=headers).status_code, 201)
        self.store.db.execute('UPDATE sessions SET expires_at=?', ('2000-01-01T00:00:00Z',))
        self.assertEqual(self.client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'},
                                          headers=headers).status_code, 401)
        token2 = self.device()['token']
        auth.revoke(self.store, token2)
        self.assertEqual(self.client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'},
                                          headers={'Authorization': f'Bearer {token2}'}).status_code, 401)

    def test_other_device_cannot_reach_document(self):
        owner = {'Authorization': f"Bearer {self.device()['token']}"}
        other = {'Authorization': f"Bearer {self.device()['token']}"}
        doc = self.client.post('/api/v1/documents', json={'title': 'A', 'locale': 'vi-VN'}, headers=owner).json()
        response = self.client.patch(f"/api/v1/documents/{doc['id']}/pages/00000000-0000-4000-8000-000000000000/prepare",
                                     json={'rotation': 0, 'corners': None}, headers=other)
        self.assertIn(response.status_code, (403, 404))

    def test_authenticate_unit(self):
        issued = auth.issue_device_token(self.store, 'x', now=datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(auth.authenticate(self.store, issued['token'], now=datetime(2026, 1, 2, tzinfo=timezone.utc)),
                         issued['user_id'])
        with self.assertRaises(auth.AuthError):
            auth.authenticate(self.store, issued['token'], now=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=400))


if __name__ == '__main__':
    unittest.main()
