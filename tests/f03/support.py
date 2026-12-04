"""Shared fixtures for F03 tests (test-only; never imported by served code)."""
from __future__ import annotations

import io
import os
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from . import ROOT

HEAVY = os.environ.get('F03_RUN_HEAVY') == '1'
HEAVY_REASON = 'Chạy mô hình thật trên CPU quá chậm cho test thường; đặt F03_RUN_HEAVY=1 (không mock mô hình).'


def temp_settings(**overrides):
    from scan_service.config import Settings
    folder = Path(tempfile.mkdtemp(prefix='f03-test-'))
    values = dict(data_dir=folder, lock_profiles=())
    values.update(overrides)
    if values['lock_profiles'] == ():
        # light tests load no model: perspective-only geometry and projection lines unless a test asks otherwise
        values['profile_overrides'] = {'geometry': {'dewarp': 'none'}, 'lines': {'detector': 'projection'},
                                       **values.get('profile_overrides', {})}
    return Settings(**values), folder


def png_bytes(width=64, height=48, color=(255, 255, 255)):
    buffer = io.BytesIO()
    Image.new('RGB', (width, height), color).save(buffer, format='PNG')
    return buffer.getvalue()


def text_page_png(lines=('Xin chào Việt Nam',), width=800, height=600):
    """Synthetic printed page: black bars imitating text lines on white paper."""
    import cv2
    page = np.full((height, width, 3), 255, np.uint8)
    for index, text in enumerate(lines):
        cv2.putText(page, text.encode('ascii', 'ignore').decode(), (60, 100 + 60 * index),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2, cv2.LINE_AA)
    ok, data = cv2.imencode('.png', page)
    assert ok
    return data.tobytes()


def truncated_jpeg():
    buffer = io.BytesIO()
    Image.new('RGB', (320, 240), (200, 10, 10)).save(buffer, format='JPEG', quality=90)
    data = buffer.getvalue()
    return data[: len(data) // 2]
