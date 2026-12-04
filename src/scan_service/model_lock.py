"""Refuse to serve any checkpoint whose SHA-256 differs from configs/research_assets.json (FR-017)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .config import ROOT

MANIFEST = ROOT / 'configs/research_assets.json'
EXTERNAL_MANIFEST = ROOT / 'configs/f03_external_models.json'   # third-party pretrained models (UVDoc, PP-OCRv5 det)


class ModelLockError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_checkpoint(path: Path, expected_sha: str) -> str:
    path = Path(path)
    if not path.is_file():
        raise ModelLockError(f'Thiếu trọng số: {path.name}')
    actual = sha256_file(path)
    if actual != expected_sha:
        raise ModelLockError(f'SHA-256 của {path.name} không khớp manifest; từ chối phục vụ.')
    return actual


def manifest_profiles(manifest_path: Path = MANIFEST) -> dict:
    manifest = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
    return {profile['id']: profile for profile in manifest['profiles']}


def verify_profiles(profile_ids, manifest_path: Path = MANIFEST, root: Path = ROOT,
                    extra_manifests=(EXTERNAL_MANIFEST,)) -> dict:
    """Return {profile_id: {path, sha256, ref}} after hashing every requested checkpoint.

    Ids are looked up in the F01 manifest first, then in `extra_manifests` (an id may not appear twice)."""
    profiles = manifest_profiles(manifest_path)
    for extra in extra_manifests:
        for profile_id, profile in manifest_profiles(extra).items():
            if profile_id in profiles:
                raise ModelLockError(f'Profile mô hình bị khai báo hai lần: {profile_id}')
            profiles[profile_id] = profile
    locked = {}
    for profile_id in profile_ids:
        if profile_id not in profiles:
            raise ModelLockError(f'Profile mô hình không có trong manifest: {profile_id}')
        checkpoint = profiles[profile_id]['checkpoint']
        path = root / checkpoint['path']
        sha = verify_checkpoint(path, checkpoint['sha256'])
        locked[profile_id] = {'path': path, 'sha256': sha, 'ref': f'{profile_id}@sha256:{sha}'}
    return locked
