"""In-process queue: one worker thread for pages, one for exports (seconds of work that must not wait behind
someone else's long document). Lifecycle follows data-model.md processing_jobs.status."""
from __future__ import annotations

import logging
import queue
import threading

from .store import Store, StoreError

LOG = logging.getLogger('scan_service.jobs')
FAILED_MESSAGE = 'Lỗi hệ thống khi xử lý. Ảnh gốc vẫn được giữ; hãy bấm "Thử lại".'


class JobCancelled(Exception):
    pass


class JobContext:
    """Handed to the processor: progress reporting and cooperative cancellation between stages."""

    def __init__(self, store: Store, job_id: str):
        self.store, self.job_id = store, job_id

    def progress(self, value: int):
        self.store.update_job(self.job_id, progress=max(0, min(99, int(value))))

    def check_cancel(self):
        if self.store.get_job(self.job_id)['status'] == 'CANCEL_REQUESTED':
            raise JobCancelled()


class JobQueue:
    def __init__(self, store: Store, processor):
        self.store, self.processor = store, processor
        self._pages, self._exports = queue.Queue(), queue.Queue()
        self._threads = []
        self._stop = threading.Event()

    def start(self):
        if not self._threads:
            for job in self.store.running_jobs():       # closed, not re-run: a job that kills the server must not loop
                self._close(job['id'])
            for job_id in self.store.queued_job_ids():      # resume work queued before a restart
                self.submit(job_id)
            self._threads = [threading.Thread(target=self._loop, args=(jobs,), name=name, daemon=True)
                             for name, jobs in (('f03-pages', self._pages), ('f03-exports', self._exports))]
            for thread in self._threads:
                thread.start()

    def stop(self, timeout=10):
        self._stop.set()
        for jobs in (self._pages, self._exports):
            jobs.put(None)
        for thread in self._threads:
            thread.join(timeout)
        self._threads = []

    def submit(self, job_id):
        (self._exports if self.store.get_job(job_id)['kind'] == 'export' else self._pages).put(job_id)

    def _close(self, job_id):
        """End a job nobody is working on any more."""
        job = self.store.get_job(job_id)
        if job is not None and job['status'] == 'CANCEL_REQUESTED':
            self.store.update_job(job_id, status='CANCELLED')
        elif job is not None and job['status'] == 'RUNNING':
            self.store.update_job(job_id, status='FAILED', error_code='INTERNAL_ERROR', warnings=[FAILED_MESSAGE])

    def cancel(self, job_id) -> dict:
        job = self.store.get_job(job_id)
        if job['status'] == 'QUEUED':
            return self.store.update_job(job_id, status='CANCELLED')
        if job['status'] == 'RUNNING':
            return self.store.update_job(job_id, status='CANCEL_REQUESTED')
        if job['status'] in ('CANCEL_REQUESTED', 'CANCELLED'):
            return job
        raise StoreError('Job đã kết thúc, không thể hủy.', 'STATE_CONFLICT', 409)

    def retry(self, job_id, user_id, failed_pages_only=True) -> dict:
        """Retry = a new child job (parent_job_id); the finished job and its revision stay immutable."""
        job = self.store.get_job(job_id)
        if job['status'] not in ('FAILED', 'PARTIAL', 'CANCELLED'):
            raise StoreError('Chỉ thử lại job FAILED/PARTIAL/CANCELLED.', 'STATE_CONFLICT', 409)
        spec = dict(job['spec'])
        if failed_pages_only and job['status'] == 'PARTIAL':
            spec['page_ids'] = list(spec.get('failed_page_ids') or spec.get('page_ids') or [])
        spec.pop('failed_page_ids', None)
        child = self.store.create_job(job['document_id'], user_id, job['kind'], spec, job['profile_id'], parent_job_id=job_id)
        self.submit(child['id'])
        return child

    def _loop(self, jobs):
        while not self._stop.is_set():
            job_id = jobs.get()
            if job_id is None:
                break
            try:
                self.run_one(job_id)
            except Exception as error:      # noqa: BLE001 - cancelled or deleted under us, disk error: later jobs must run
                LOG.error('job %s could not be recorded: %s', job_id, type(error).__name__)
                try:
                    self._close(job_id)
                except Exception as again:      # noqa: BLE001
                    LOG.error('job %s could not be closed: %s', job_id, type(again).__name__)

    def run_one(self, job_id):
        job = self.store.get_job(job_id)
        if job is None or job['status'] != 'QUEUED':
            return
        self.store.update_job(job_id, status='RUNNING', progress=1)
        context = JobContext(self.store, job_id)
        try:
            result = self.processor(self.store.get_job(job_id), context)
        except JobCancelled:
            self.store.update_job(job_id, status='CANCELLED')
            return
        except Exception as error:      # noqa: BLE001 - the job must end FAILED, never hang RUNNING
            LOG.error('job %s failed: %s', job_id, type(error).__name__)
            self.store.update_job(job_id, status='FAILED', error_code='INTERNAL_ERROR', warnings=[FAILED_MESSAGE])
            return
        current = self.store.get_job(job_id)['status']
        if current == 'CANCEL_REQUESTED' and result['status'] != 'SUCCEEDED':
            self.store.update_job(job_id, status='CANCELLED')
            return
        fields = {k: result[k] for k in ('warnings', 'error_code', 'revision_id', 'output_id', 'spec') if k in result}
        self.store.update_job(job_id, status=result['status'],
                              progress=100 if result['status'] in ('SUCCEEDED', 'PARTIAL') else
                              self.store.get_job(job_id)['progress'], **fields)
