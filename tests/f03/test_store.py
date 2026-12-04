"""T008: SQLite store enforces data-model.md constraints with schema.sql names."""
import hashlib
import sqlite3
import unittest

from .support import png_bytes, temp_settings
from scan_service.store import Store, StoreError


class StoreTests(unittest.TestCase):
    def setUp(self):
        settings, self.folder = temp_settings()
        self.store = Store(settings)
        self.user = self.store.create_user(kind='device')
        self.doc = self.store.create_document(self.user, 'Tài liệu')

    def test_users_kind_rules(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.db.execute("INSERT INTO users(id,email,password_hash,role,kind) VALUES('x','a@b.c',NULL,'owner','account')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.db.execute("INSERT INTO users(id,email,password_hash,role,kind) VALUES('y','a@b.c','h','owner','device')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.db.execute("INSERT INTO users(id,email,password_hash,role,kind) VALUES('z',NULL,NULL,'owner','robot')")

    def test_document_title_length(self):
        for title in ('', 'x' * 201):
            with self.subTest(length=len(title)), self.assertRaises(StoreError):
                self.store.create_document(self.user, title)
        self.assertEqual(self.store.create_document(self.user, 'x' * 200)['title'], 'x' * 200)

    def test_artifact_hash_mime_and_pixel_limit(self):
        data = png_bytes()
        art = self.store.put_artifact(self.doc['id'], 'original', data, 'image/png', 64, 48)
        self.assertEqual(art['sha256'], hashlib.sha256(data).hexdigest())
        self.assertEqual(self.store.read_artifact(art['id']), data)
        with self.assertRaises(StoreError):
            self.store.put_artifact(self.doc['id'], 'original', data, 'image/gif', 64, 48)
        with self.assertRaises(StoreError):
            self.store.put_artifact(self.doc['id'], 'original', data, 'image/png', 5001, 5000)
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.db.execute("UPDATE artifacts SET sha256='XYZ' WHERE id=?", (art['id'],))

    def test_files_are_never_overwritten(self):
        art = self.store.put_artifact(self.doc['id'], 'original', png_bytes(), 'image/png', 64, 48)
        path = self.store.artifact_path(art['id'])
        with self.assertRaises(FileExistsError):
            self.store._write_new(path, b'other')
        self.assertEqual(self.store.read_artifact(art['id']), png_bytes())

    def test_page_index_unique_and_max_forty_pages(self):
        pages = [self.store.add_page(self.doc['id'], self.store.put_artifact(
            self.doc['id'], 'original', png_bytes(8 + i, 8), 'image/png', 8 + i, 8), 'p.png')
            for i in range(40)]
        self.assertEqual([p['page_index'] for p in pages], list(range(40)))
        extra = self.store.put_artifact(self.doc['id'], 'original', png_bytes(99, 9), 'image/png', 99, 9)
        with self.assertRaises(StoreError):
            self.store.add_page(self.doc['id'], extra, 'p41.png')

    def test_job_status_progress_and_transitions(self):
        job = self.store.create_job(self.doc['id'], self.user, 'process', {'page_ids': []})
        self.assertEqual((job['status'], job['progress']), ('QUEUED', 0))
        with self.assertRaises(StoreError):
            self.store.update_job(job['id'], status='SUCCEEDED')
        self.store.update_job(job['id'], status='RUNNING', progress=50)
        with self.assertRaises(StoreError):
            self.store.update_job(job['id'], progress=101)
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.db.execute("UPDATE processing_jobs SET status='DONE' WHERE id=?", (job['id'],))
        self.assertEqual(self.store.update_job(job['id'], status='SUCCEEDED')['status'], 'SUCCEEDED')

    def test_one_active_process_job_per_document(self):
        self.store.create_job(self.doc['id'], self.user, 'process', {})
        with self.assertRaises(StoreError):
            self.store.create_job(self.doc['id'], self.user, 'process', {})

    def test_stage_names_are_the_seven_listed(self):
        job = self.store.create_job(self.doc['id'], self.user, 'process', {})
        art = self.store.put_artifact(self.doc['id'], 'original', png_bytes(), 'image/png', 64, 48)
        page = self.store.add_page(self.doc['id'], art, 'a.png')
        self.store.add_stage(job['id'], page['id'], 'geometry', 'SUCCEEDED', {'ms': 1})
        with self.assertRaises(StoreError):
            self.store.add_stage(job['id'], page['id'], 'magic', 'SUCCEEDED', {})

    def test_export_format_mode_and_pdf_kind(self):
        job = self.store.create_job(self.doc['id'], self.user, 'export', {})
        rev = self.store.create_revision(self.doc['id'], None, {'pages': []}, self.user)
        art = self.store.put_artifact(self.doc['id'], 'export', b'PK..', 'application/pdf', None, None)
        with self.assertRaises(StoreError):
            self.store.create_export(self.doc['id'], rev['id'], job['id'], art['id'], 'docx', 'editable', 'searchable')
        with self.assertRaises(StoreError):
            self.store.create_export(self.doc['id'], rev['id'], job['id'], art['id'], 'pdf', 'editable', None)
        with self.assertRaises(StoreError):
            self.store.create_export(self.doc['id'], rev['id'], job['id'], art['id'], 'odt', 'editable', None)
        export = self.store.create_export(self.doc['id'], rev['id'], job['id'], art['id'], 'pdf', 'editable', 'searchable')
        self.assertEqual(export['pdf_kind'], 'searchable')

    def test_revisions_number_and_hash(self):
        first = self.store.create_revision(self.doc['id'], None, {'a': 1}, self.user)
        second = self.store.create_revision(self.doc['id'], None, {'a': 1}, self.user)
        self.assertEqual((first['revision_no'], second['revision_no']), (1, 2))
        self.assertEqual(first['ir_sha'], second['ir_sha'])
        self.assertRegex(first['ir_sha'], '^[0-9a-f]{64}$')
        self.assertEqual(self.store.get_document(self.doc['id'])['current_revision_id'], second['id'])


if __name__ == '__main__':
    unittest.main()
