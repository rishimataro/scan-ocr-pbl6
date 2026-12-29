"""Runtime settings for the F03 scan service (no secrets live here)."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE_PATH = ROOT / 'configs/f03_profile.json'


def load_profile(path: Path = PROFILE_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding='utf-8'))


def canonical_sha(value) -> str:
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


@dataclass
class Settings:
    data_dir: Path = ROOT / 'outputs/f03/server'
    profile_path: Path = PROFILE_PATH
    manifest_path: Path = ROOT / 'configs/research_assets.json'
    lock_profiles: tuple | None = None          # None = take from profile; () = skip (tests without models)
    device: str = 'cpu'
    retention_hours: int = 24                   # approved 2026-12-04
    token_ttl_days: int = 7
    max_pixels: int = 25_000_000
    max_pages: int = 40
    max_upload_bytes: int = 40 * 1024 * 1024
    warm_up: bool = False                       # load every model at start instead of on the first page
    profile_overrides: dict = field(default_factory=dict)

    def __post_init__(self):
        self.data_dir = Path(self.data_dir)

    @property
    def db_path(self) -> Path:
        return self.data_dir / 'scan.sqlite3'

    @property
    def files_dir(self) -> Path:
        return self.data_dir / 'files'

    def profile(self) -> dict:
        profile = load_profile(self.profile_path)
        profile.update(self.profile_overrides)
        return profile

    def locked_profile_ids(self) -> tuple:
        if self.lock_profiles is not None:
            return tuple(self.lock_profiles)
        profile = self.profile()
        ids = list(profile.get('lock_profiles', ()))
        # third-party models are required only when the profile turns their step on
        geometry, lines = profile.get('geometry') or {}, profile.get('lines') or {}
        if geometry.get('dewarp') == 'uvdoc':
            ids.append(geometry.get('dewarp_profile', 'uvdocBest'))
        if lines.get('detector') == 'ppocr_det' and lines.get('detector_profile'):
            ids.append(lines['detector_profile'])
        layout = profile.get('layout') or {}
        if layout.get('mode') == 'model':
            ids += [layout[key] for key in ('layout_profile', 'cells_profile') if layout.get(key)]
        return tuple(dict.fromkeys(ids))
