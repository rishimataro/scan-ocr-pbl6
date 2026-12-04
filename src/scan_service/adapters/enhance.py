"""Enhancement adapter around src/restore_model.py (unchanged). MVP default M4 is PROVISIONAL (FR-004):
prepare_json.enhance.calibrated=false and IR warning enhance_uncalibrated until T052 picks a mode by delta-CER on val."""
from __future__ import annotations

from functools import lru_cache

from .. import model_lock

MODES = {'m4': 'originalM4', 'm4d': 'selectedM4DocLayNet'}


def profile_for(mode: str) -> str | None:
    if mode == 'raw':
        return None
    if mode not in MODES:
        raise ValueError(f'enhance mode không hỗ trợ: {mode}')
    return MODES[mode]


@lru_cache(maxsize=2)
def _load(path: str, sha: str, device: str):
    from restore_model import load_model
    model_lock.verify_checkpoint(path, sha)          # re-check right before deserialising
    return load_model(path, device)                  # weights_only=True, strict=True


def load_locked(mode: str, device: str = 'cpu', locked: dict | None = None):
    profile = profile_for(mode)
    if profile is None:
        return None
    info = (locked or {}).get(profile) or model_lock.verify_profiles((profile,))[profile]
    return _load(str(info['path']), info['sha256'], device)


def enhance(img_bgr, mode: str, device: str = 'cpu', locked: dict | None = None, tile: int | None = None):
    """Return (image, record) where record goes to prepare_json.enhance."""
    model = load_locked(mode, device, locked)
    if model is None:
        return img_bgr.copy(), {'mode': 'raw'}
    import torch
    from restore_model import restore_image
    out = restore_image(model, img_bgr, device, tile=tile, amp=torch.bfloat16 if device.startswith('cuda') else None)
    return out, {'mode': mode, 'profile': MODES[mode]}
