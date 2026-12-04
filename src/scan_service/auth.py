"""Anonymous device tokens (contracts/mobile-auth-delta.md, option a). Only SHA-256 hashes are stored."""
from __future__ import annotations

from datetime import datetime, timedelta
import hashlib
import secrets

from .store import Store, iso, now_utc, parse_iso

TOKEN_BYTES = 32


class AuthError(Exception):
    pass


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def issue_device_token(store: Store, label: str | None = None, now: datetime | None = None) -> dict:
    """Create a kind='device' owner and a session; return the token once (never stored in clear)."""
    if label is not None and not 1 <= len(label) <= 64:
        raise ValueError('device_label phải dài 1–64 ký tự.')
    moment = now or now_utc()
    token = secrets.token_urlsafe(TOKEN_BYTES)
    user_id = store.create_user(kind='device')
    expires = moment + timedelta(days=store.settings.token_ttl_days)
    store.create_session(user_id, hash_token(token), expires)
    return {'token': token, 'expires_at': iso(expires), 'user_id': user_id}


def authenticate(store: Store, token: str | None, now: datetime | None = None) -> str:
    if not token:
        raise AuthError('missing')
    session = store.find_session(hash_token(token))
    if session is None or session['revoked_at'] is not None:
        raise AuthError('invalid')
    if parse_iso(session['expires_at']) <= (now or now_utc()):
        raise AuthError('expired')
    return session['user_id']


def revoke(store: Store, token: str) -> None:
    store.revoke_session(hash_token(token))


def bearer_token(header: str | None) -> str | None:
    if not header:
        return None
    scheme, _, value = header.partition(' ')
    return value.strip() if scheme.lower() == 'bearer' and value.strip() else None
