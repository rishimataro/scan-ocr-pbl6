"""T017: server data is purged 24 h after export (data-model "Quy tắc dữ liệu")."""
from datetime import datetime, timedelta, timezone
import unittest

from .support import png_bytes, temp_settings
from scan_service.retention import purge_expired
from scan_service.store import Store, iso


class RetentionTests(unittest.TestCase):
    def setUp(self):
        settings, _ = temp_settings()
        self.store = Store(settings)
        self.user = self.store.create_user(kind='device')

    def exported_document(self, exported_at):
        doc = self.store.create_document(self.user, 'Doc')
        art = self.store.put_artifact(doc['id'], 'original', png_bytes(), 'image/png', 64, 48)
        self.store.add_page(doc['id'], art, 'a.png')
        job = self.store.create_job(doc['id'], self.user, 'export', {})
        rev = self.store.create_revision(doc['id'], None, {'pages': []}, self.user)
        out = self.store.put_artifact(doc['id'], 'export', b'PK', 'application/pdf', None, None)
        export = self.store.create_export(doc['id'], rev['id'], job['id'], out['id'], 'pdf', 'editable', 'searchable')
        self.store.db.execute("UPDATE processing_jobs SET status='SUCCEEDED' WHERE id=?", (job['id'],))
        self.store.db.execute('UPDATE export_files SET created_at=? WHERE id=?', (iso(exported_at), export['id']))
        return doc, [art, out]

    def test_purges_after_24_hours_only(self):
        now = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
        old, old_files = self.exported_document(now - timedelta(hours=25))
        fresh, fresh_files = self.exported_document(now - timedelta(hours=1))
        purged = purge_expired(self.store, now=now)
        self.assertEqual(purged, [old['id']])
        self.assertEqual(self.store.get_document(old['id'])['lifecycle'], 'DELETED')
        for art in old_files:
            self.assertFalse(self.store.artifact_path(art['id'], must_exist=False).exists())
        for table in ('artifacts', 'document_revisions', 'export_files', 'document_pages', 'processing_jobs'):
            count = self.store.db.execute(f'SELECT count(*) FROM {table} WHERE document_id=?', (old['id'],)).fetchone()[0]
            self.assertEqual(count, 0, table)
        self.assertEqual(self.store.get_document(fresh['id'])['lifecycle'], 'ACTIVE')
        for art in fresh_files:
            self.assertTrue(self.store.artifact_path(art['id']).exists())

    def test_unexported_upload_older_than_24h_is_also_purged(self):
        now = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
        doc = self.store.create_document(self.user, 'Never exported')
        self.store.db.execute('UPDATE documents SET created_at=?, updated_at=? WHERE id=?',
                              (iso(now - timedelta(hours=30)), iso(now - timedelta(hours=30)), doc['id']))
        self.assertEqual(purge_expired(self.store, now=now), [doc['id']])

    def test_a_document_being_processed_is_kept_until_the_job_ends(self):
        now = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
        doc, _ = self.exported_document(now - timedelta(hours=25))
        job = self.store.create_job(doc['id'], self.user, 'process', {})
        self.assertEqual(purge_expired(self.store, now=now), [])
        self.store.update_job(job['id'], status='CANCELLED')
        self.assertEqual(purge_expired(self.store, now=now), [doc['id']])

    def test_files_without_a_row_go_too(self):
        """A server stopped between writing a file and its row, or between deleting the rows and the files."""
        now = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
        doc, _ = self.exported_document(now - timedelta(hours=25))
        fresh, fresh_files = self.exported_document(now)
        files = self.store.settings.files_dir
        (files / doc['id'] / 'cut-off.png').write_bytes(b'x')
        (files / 'unknown-document').mkdir()
        (files / 'unknown-document' / 'left.png').write_bytes(b'x')
        purge_expired(self.store, now=now)
        self.assertEqual([p.name for p in files.iterdir()], [fresh['id']])
        self.assertTrue(all(self.store.artifact_path(a['id']).exists() for a in fresh_files))


if __name__ == '__main__':
    unittest.main()
