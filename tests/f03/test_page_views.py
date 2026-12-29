"""APP-PREP-01: the server returns one page's image per processing step (cut/flattened/rotated, then M4 scan
enhancement) so the app can show preprocessing. No model is loaded: the enhancer is a stand-in (invert)."""
import sys
import threading
import time
import unittest
from unittest.mock import Mock

import cv2
import numpy as np
from fastapi.testclient import TestClient

from .support import ROOT, png_bytes, temp_settings
from .test_pipeline_lines import fake_lines
from scan_service.api import create_app
from scan_service.export.image_export import write_image_export

sys.path.insert(0, str(ROOT / 'docs/requirements/contracts'))
from validate_contracts import validate_api_schema  # noqa: E402

PREFIX = '/api/v1'


def pixels(data):
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


class PageImageApiTests(unittest.TestCase):
    def setUp(self):
        settings, _ = temp_settings()
        app = create_app(settings, start_worker=False)
        self.client, self.store = TestClient(app), app.state.store
        self.calls = 0

        def invert(image):
            self.calls += 1
            return 255 - image
        app.state.jobs.processor.scan_enhancer = lambda: (invert, 'm4')
        app.state.jobs.processor.orient = lambda image, matrix, prepare: (image, matrix, None)   # needs VietOCR
        self.headers = self.device()
        self.doc = self.client.post(f'{PREFIX}/documents', json={'title': 'Bước', 'locale': 'vi-VN'},
                                    headers=self.headers).json()['id']
        upload = self.client.post(f'{PREFIX}/documents/{self.doc}/sources', headers=self.headers,
                                  files=[('files', ('a.png', png_bytes(), 'image/png'))])
        self.page = upload.json()['pages'][0]['id']

    def device(self):
        token = self.client.post(f'{PREFIX}/auth/device', json={}).json()['token']
        return {'Authorization': f'Bearer {token}'}

    def url(self, stage, page=None):
        return f'{PREFIX}/documents/{self.doc}/pages/{page or self.page}/images/{stage}'

    def processed(self, status='ready'):
        """A finished revision whose page was rectified to a grey 40x30 image."""
        ok, data = cv2.imencode('.png', np.full((30, 40, 3), 200, np.uint8))
        art = self.store.put_artifact(self.doc, 'rectified', data.tobytes(), 'image/png', 40, 30)
        original = self.store.get_page(self.page)['original_artifact_id']
        ir = {'pages': [{'page_id': self.page, 'page_index': 0, 'status': status,
                         'selected': {'artifact_id': art['id'] if status == 'ready' else original},
                         'original': {'artifact_id': original}}]}
        owner = self.store.get_document(self.doc)['owner_id']
        self.store.create_revision(self.doc, None, ir, owner)
        return ir

    def test_processed_is_the_page_the_pipeline_read(self):
        self.processed()
        response = self.client.get(self.url('processed'), headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers['content-type'], 'image/png')
        self.assertEqual(pixels(response.content).shape, (30, 40, 3))
        self.assertEqual(int(pixels(response.content)[0, 0, 0]), 200)

    def test_enhanced_matches_the_png_export_and_is_computed_once(self):
        ir = self.processed()
        first = self.client.get(self.url('enhanced'), headers=self.headers)
        second = self.client.get(self.url('enhanced'), headers=self.headers)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(self.calls, 1)
        self.assertEqual(first.content, second.content)
        exported, _ = write_image_export(ir, self.store.read_artifact, 'png', lambda image: 255 - image)
        np.testing.assert_array_equal(pixels(first.content), pixels(exported))

    def test_exports_reuse_the_enhanced_picture_even_after_a_restart(self):
        ir = self.processed()
        shown = pixels(self.client.get(self.url('enhanced'), headers=self.headers).content)
        app = create_app(self.store.settings, start_worker=False)       # the server slept and woke up again
        processor, store = app.state.jobs.processor, app.state.store

        def again(image):
            raise AssertionError('enhanced twice')
        processor.scan_enhancer = lambda: (again, 'm4')
        revision = store.get_document(self.doc)['current_revision_id']
        for fmt, kind in (('png', None), ('pdf', 'image'), ('pdf', 'searchable')):
            job = store.create_job(self.doc, store.get_document(self.doc)['owner_id'], 'export',
                                   {'revision_id': revision, 'format': fmt, 'mode': 'high_fidelity', 'pdf_kind': kind})
            result = processor.export(job, Mock())
            export = store.get_export(result['output_id'])
            self.assertEqual(export['diagnostics']['enhanced'], 1)
            if fmt == 'png':
                np.testing.assert_array_equal(pixels(store.read_artifact(export['artifact_id'])), shown)
        self.assertEqual(self.calls, 1)

    def test_the_same_export_request_twice_at_once_makes_one_job(self):
        """A phone that times out sends the request again while the first one is still being answered."""
        self.processed()
        body = {'revision_id': self.store.get_document(self.doc)['current_revision_id'], 'format': 'docx',
                'mode': 'editable', 'pdf_kind': None, 'allow_partial': False, 'include_unreviewed': True}
        look, answers = self.store.idem_get, []

        def slow(*args):
            found = look(*args)
            time.sleep(0.2)
            return found
        self.store.idem_get = slow

        def send():
            answers.append(self.client.post(f'{PREFIX}/documents/{self.doc}/exports', json=body,
                                            headers={**self.headers, 'Idempotency-Key': 'same-key-1'}))
        threads = [threading.Thread(target=send) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual([a.status_code for a in answers], [202, 202])
        self.assertEqual(answers[0].json()['id'], answers[1].json()['id'])

    def test_both_pictures_are_ready_before_the_page_is_read(self):
        """APP-FLOW-02: the app offers the enhancement before OCR; no revision exists yet."""
        cut = self.client.get(self.url('processed'), headers=self.headers)
        self.assertEqual(cut.status_code, 200, cut.text)
        enhanced = self.client.get(self.url('enhanced'), headers=self.headers)
        self.assertEqual(enhanced.status_code, 200, enhanced.text)
        np.testing.assert_array_equal(pixels(enhanced.content), 255 - pixels(cut.content))
        self.client.get(self.url('enhanced'), headers=self.headers)
        self.assertEqual(self.calls, 1)

    def test_reading_the_page_does_not_enhance_the_same_picture_again(self):
        cut = self.client.get(self.url('processed'), headers=self.headers).content
        first = self.client.get(self.url('enhanced'), headers=self.headers).content
        art = self.store.put_artifact(self.doc, 'rectified', cut, 'image/png', 1, 1)
        ir = {'pages': [{'page_id': self.page, 'page_index': 0, 'status': 'ready',
                         'selected': {'artifact_id': art['id']}, 'original': {'artifact_id': art['id']}}]}
        self.store.create_revision(self.doc, None, ir, self.store.get_document(self.doc)['owner_id'])
        self.assertEqual(self.client.get(self.url('enhanced'), headers=self.headers).content, first)
        self.assertEqual(self.calls, 1)

    def test_failed_page_says_so(self):
        self.processed(status='failed')
        response = self.client.get(self.url('enhanced'), headers=self.headers)
        self.assertEqual(response.status_code, 409)
        self.assertIn('lỗi', response.json()['detail'])
        self.assertEqual(self.calls, 0)

    def test_only_the_owner_and_known_steps(self):
        self.processed()
        self.assertEqual(self.client.get(self.url('processed')).status_code, 401)
        self.assertEqual(self.client.get(self.url('processed'), headers=self.device()).status_code, 404)
        self.assertEqual(self.client.get(self.url('processed', page='nope'), headers=self.headers).status_code, 404)
        self.assertEqual(self.client.get(self.url('raw'), headers=self.headers).status_code, 422)

    def test_page_list_reports_the_checks_of_a_processed_page(self):
        before = self.client.get(f'{PREFIX}/documents/{self.doc}/pages', headers=self.headers).json()
        self.assertNotIn('processing', before['items'][0])
        self.store.set_prepare(self.page, {'geometry': {'dewarp': 'uvdoc', 'corners_source': 'auto'},
                                           'orientation': {'rotation': 180, 'confident': True},
                                           'quality': {'flags': ['blur']}})
        after = self.client.get(f'{PREFIX}/documents/{self.doc}/pages', headers=self.headers).json()
        self.assertEqual(after['items'][0]['processing'],
                         {'corners_source': 'auto', 'dewarp': 'uvdoc', 'rotation': 180, 'quality_flags': ['blur']})
        validate_api_schema('PageList', after)


class ReadEnhancedTests(unittest.TestCase):
    """APP-FLOW-03: the user chose the enhancement, so VietOCR reads that picture, not the flattened one."""

    def read(self, **extra):
        """Run one job on a light page -> (brightness VietOCR saw, client, urls, stored picture id)."""
        settings, _ = temp_settings()
        app = create_app(settings, start_worker=False)
        self.addCleanup(app.state.jobs.processor.close)
        client, store, processor = TestClient(app), app.state.store, app.state.jobs.processor
        self.calls, seen = 0, []

        def invert(image):
            self.calls += 1
            return 255 - image

        class Reader:
            checkpoint_sha256 = 'a' * 64

            def read_polys(self, image, polys, *args, **kwargs):
                seen.append(float(image.mean()))
                return [('chữ', 0.99)] * len(polys)
        processor.scan_enhancer = lambda: (invert, 'm4')
        processor.orient = lambda image, matrix, prepare: (image, matrix, None)
        processor._recognizer = Reader()
        processor.profile['lines'] = fake_lines()
        processor.profile['layout'] = {'tables': 'none'}
        headers = {'Authorization': f"Bearer {client.post(f'{PREFIX}/auth/device', json={}).json()['token']}"}
        doc = client.post(f'{PREFIX}/documents', json={'title': 'T', 'locale': 'vi-VN'}, headers=headers).json()['id']
        ok, data = cv2.imencode('.png', np.full((200, 300, 3), 240, np.uint8))
        page = client.post(f'{PREFIX}/documents/{doc}/sources', headers=headers,
                           files=[('files', ('a.png', data.tobytes(), 'image/png'))]).json()['pages'][0]['id']
        job = client.post(f'{PREFIX}/documents/{doc}/jobs', headers={**headers, 'Idempotency-Key': 'flow-00001'},
                          json={'profile_id': 'auto-v1', **extra})
        self.assertEqual(job.status_code, 202, job.text)
        result = processor.process(store.get_job(job.json()['id']), Mock())
        self.assertEqual(result['status'], 'SUCCEEDED', result)

        def picture(stage):
            response = client.get(f'{PREFIX}/documents/{doc}/pages/{page}/images/{stage}', headers=headers)
            return float(pixels(response.content).mean())
        return seen, picture

    def test_chosen_enhancement_is_what_gets_read_and_is_not_applied_twice(self):
        seen, picture = self.read(use_enhanced=True)
        self.assertEqual(seen, [15.0])
        self.assertEqual((picture('processed'), picture('enhanced')), (240.0, 15.0))
        self.assertEqual(self.calls, 1)

    def test_without_the_choice_the_flattened_page_is_read(self):
        seen, _picture = self.read()
        self.assertEqual(seen, [240.0])
        self.assertEqual(self.calls, 0)


if __name__ == '__main__':
    unittest.main()
