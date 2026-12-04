"""Build the T039 fixtures for the Dart corner detector: synthetic photos plus what src/dewarp.py finds on them.

Each fixture records the true page corners and the corners returned by `dewarp.find_page_quad` (the reference
algorithm that mobile/lib/crop/corner_detector.dart ports). The Dart test checks parity with the Python result and
IoU with the truth. Synthetic only: not a measurement of crop accuracy on real photos (SC-003 needs annotated photos).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from dewarp import find_page_quad  # noqa: E402

OUT = ROOT / 'mobile/test/fixtures/crop'
CASES = {
    # name: (canvas w, h, background gray, page corners TL TR BR BL, seed)
    'page_dark_desk': (960, 1280, 60, [[130, 170], [820, 120], [880, 1130], [90, 1180]], 1),
    'page_tilted_wood': (1280, 960, 110, [[260, 90], [1050, 200], [960, 880], [180, 800]], 2),
    'page_small_grey': (900, 1200, 140, [[250, 300], [700, 280], [720, 900], [230, 930]], 3),
    'no_page_texture': (960, 1280, 128, None, 4),
}


def page_texture(w, h, rng):
    page = np.full((h, w, 3), 238, np.uint8)
    y = 60
    while y < h - 60:
        x0 = 50 + int(rng.integers(0, 20))
        x1 = w - 50 - int(rng.integers(0, 120))
        cv2.rectangle(page, (x0, y), (x1, y + 10), (40, 40, 40), -1)
        y += 26 + int(rng.integers(0, 8))
    return page


def make(name, w, h, bg, corners, seed):
    rng = np.random.default_rng(seed)
    img = np.clip(rng.normal(bg, 12, (h, w, 3)), 0, 255).astype(np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), 2)
    if corners is not None:
        pw, ph = 850, 1100
        page = page_texture(pw, ph, rng)
        H = cv2.getPerspectiveTransform(np.float32([[0, 0], [pw - 1, 0], [pw - 1, ph - 1], [0, ph - 1]]),
                                        np.float32(corners))
        warped = cv2.warpPerspective(page, H, (w, h))
        mask = cv2.warpPerspective(np.full((ph, pw), 255, np.uint8), H, (w, h)) > 0
        img[mask] = warped[mask]
    quad = find_page_quad(img)
    return img, {'name': name, 'width': w, 'height': h, 'truth': corners,
                 'python': None if quad is None else np.round(quad, 2).tolist()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = []
    for name, (w, h, bg, corners, seed) in CASES.items():
        img, record = make(name, w, h, bg, corners, seed)
        cv2.imwrite(str(OUT / f'{name}.png'), img)
        meta.append(record)
    (OUT / 'fixtures.json').write_text(json.dumps(meta, indent=1), encoding='utf-8')
    print(json.dumps(meta, indent=1))


if __name__ == '__main__':
    main()
