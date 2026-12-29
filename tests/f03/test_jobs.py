"""T016: single GPU worker queue lifecycle, cancel and retry. The processor here is a test double."""
import threading
import time
import unittest

from .support import png_bytes, temp_settings
from scan_service.jobs import JobQueue, JobCancelled
from scan_service.store import Store


def wait_for(predicate, timeout=10):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


class JobQueueTests(unittest.TestCase):
    def setUp(self):
        settings, _ = temp_settings()
        self.store = Store(settings)
        self.user = self.store.create_user(kind='device')
        self.doc = self.store.create_document(self.user, 'Doc')
        art = self.store.put_artifact(self.doc['id'], 'original', png_bytes(), 'image/png', 64, 48)
        self.page = self.store.add_page(self.doc['id'], art, 'a.png')

    def start(self, processor):
        queue = JobQueue(self.store, processor)
        queue.start()
        self.addCleanup(queue.stop)
        return queue

    def test_success_records_progress(self):
        def processor(job, ctx):
            ctx.progress(50)
            return {'status': 'SUCCEEDED', 'warnings': []}
        queue = self.start(processor)
        job = self.store.create_job(self.doc['id'], self.user, 'process', {})
        queue.submit(job['id'])
        self.assertTrue(wait_for(lambda: self.store.get_job(job['id'])['status'] == 'SUCCEEDED'))
        done = self.store.get_job(job['id'])
        self.assertEqual(done['progress'], 100)
        self.assertIsNotNone(done['started_at'])
        self.assertIsNotNone(done['finished_at'])

    def test_crash_marks_failed_with_vietnamese_warning(self):
        def processor(job, ctx):
            raise RuntimeError('boom')
        queue = self.start(processor)
        job = self.store.create_job(self.doc['id'], self.user, 'process', {})
        queue.submit(job['id'])
        self.assertTrue(wait_for(lambda: self.store.get_job(job['id'])['status'] == 'FAILED'))
        failed = self.store.get_job(job['id'])
        self.assertEqual(failed['error_code'], 'INTERNAL_ERROR')
        self.assertTrue(any('Lỗi' in w for w in failed['warnings']))

    def test_jobs_cut_off_by_a_server_stop_are_closed_on_restart(self):
        running = self.store.create_job(self.doc['id'], self.user, 'process', {})
        self.store.update_job(running['id'], status='RUNNING')
        cancelling = self.store.create_job(self.doc['id'], self.user, 'export', {})
        self.store.update_job(cancelling['id'], status='RUNNING')
        self.store.update_job(cancelling['id'], status='CANCEL_REQUESTED')
        queue = self.start(lambda job, ctx: {'status': 'SUCCEEDED', 'warnings': []})
        failed = self.store.get_job(running['id'])
        self.assertEqual((failed['status'], failed['error_code']), ('FAILED', 'INTERNAL_ERROR'))
        self.assertEqual(self.store.get_job(cancelling['id'])['status'], 'CANCELLED')
        child = queue.retry(running['id'], self.user)
        self.assertTrue(wait_for(lambda: self.store.get_job(child['id'])['status'] == 'SUCCEEDED'))

    def test_cancel_running_job(self):
        started = threading.Event()

        def processor(job, ctx):
            started.set()
            for _ in range(500):
                ctx.check_cancel()
                time.sleep(0.01)
            return {'status': 'SUCCEEDED', 'warnings': []}
        queue = self.start(processor)
        job = self.store.create_job(self.doc['id'], self.user, 'process', {})
        queue.submit(job['id'])
        self.assertTrue(started.wait(5))
        self.assertEqual(queue.cancel(job['id'])['status'], 'CANCEL_REQUESTED')
        self.assertTrue(wait_for(lambda: self.store.get_job(job['id'])['status'] == 'CANCELLED'))

    def test_cancel_queued_job_is_immediate(self):
        queue = JobQueue(self.store, lambda job, ctx: {'status': 'SUCCEEDED', 'warnings': []})
        job = self.store.create_job(self.doc['id'], self.user, 'process', {})
        self.assertEqual(queue.cancel(job['id'])['status'], 'CANCELLED')

    def test_retry_creates_child_job_for_failed(self):
        queue = JobQueue(self.store, lambda job, ctx: {'status': 'SUCCEEDED', 'warnings': []})
        job = self.store.create_job(self.doc['id'], self.user, 'process', {'page_ids': []})
        self.store.update_job(job['id'], status='RUNNING')
        self.store.update_job(job['id'], status='FAILED')
        child = queue.retry(job['id'], self.user, failed_pages_only=True)
        self.assertEqual(child['status'], 'QUEUED')
        self.assertEqual(child['parent_job_id'], job['id'])

    def test_job_cancelled_exception_type(self):
        self.assertTrue(issubclass(JobCancelled, Exception))


if __name__ == '__main__':
    unittest.main()
