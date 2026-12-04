"""Delete server-side user data 24 h after export (approved 2026-12-04)."""
from __future__ import annotations

from datetime import datetime, timedelta
import logging

from .store import Store, iso, now_utc

LOG = logging.getLogger('scan_service.retention')


def purge_expired(store: Store, now: datetime | None = None) -> list:
    """Purge documents whose first export is older than the TTL, and never-exported ones idle past the TTL."""
    cutoff = iso((now or now_utc()) - timedelta(hours=store.settings.retention_hours))
    rows = store._all(
        "SELECT d.id FROM documents d WHERE d.lifecycle != 'DELETED' AND ("
        " (SELECT min(e.created_at) FROM export_files e WHERE e.document_id=d.id) <= ?"
        " OR (NOT EXISTS (SELECT 1 FROM export_files e WHERE e.document_id=d.id) AND d.updated_at <= ?"
        "     AND NOT EXISTS (SELECT 1 FROM processing_jobs j WHERE j.document_id=d.id"
        "                     AND j.status IN ('QUEUED','RUNNING','CANCEL_REQUESTED'))))"
        " ORDER BY d.created_at", (cutoff, cutoff))
    purged = []
    for row in rows:
        store.purge_document(row['id'])
        purged.append(row['id'])
    if purged:
        LOG.info('retention purged %d documents', len(purged))
    return purged
