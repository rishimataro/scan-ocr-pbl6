"""Delete server-side user data 24 h after export (approved 2026-12-04)."""
from __future__ import annotations

from datetime import datetime, timedelta
import logging
import shutil

from .store import Store, iso, now_utc

LOG = logging.getLogger('scan_service.retention')


def purge_expired(store: Store, now: datetime | None = None) -> list:
    """Purge documents whose first export is older than the TTL, and never-exported ones idle past the TTL.
    One with an active job waits for the job to end."""
    cutoff = iso((now or now_utc()) - timedelta(hours=store.settings.retention_hours))
    rows = store._all(
        "SELECT d.id FROM documents d WHERE d.lifecycle != 'DELETED'"
        " AND coalesce((SELECT min(e.created_at) FROM export_files e WHERE e.document_id=d.id), d.updated_at) <= ?"
        " AND NOT EXISTS (SELECT 1 FROM processing_jobs j WHERE j.document_id=d.id"
        "                 AND j.status IN ('QUEUED','RUNNING','CANCEL_REQUESTED'))"
        " ORDER BY d.created_at", (cutoff,))
    purged = []
    for row in rows:
        store.purge_document(row['id'])
        purged.append(row['id'])
    for folder in list(store.settings.files_dir.iterdir()):     # left by a server stopped in the middle of a delete
        doc = store.get_document(folder.name)
        if doc is None or doc['lifecycle'] == 'DELETED':
            shutil.rmtree(folder, ignore_errors=True)
    if purged:
        LOG.info('retention purged %d documents', len(purged))
    return purged
