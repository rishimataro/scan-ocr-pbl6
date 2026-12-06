"""Layout + table-cell worker (T093): PP-DocLayoutV3 and RT-DETR-L_wired_table_cell_det from local weights only.
Runs in .venv-paddle (Python 3.10). Geometry and labels only: neither model reads text; every region and cell is
read by the user's VietOCR in the server.

Protocol (stdin/stdout, one JSON per line; replies carry the "@@" prefix, see scan_service/adapters/structure.py):
  in : {"id": n, "png": "<base64 PNG>", "cells": true}
  out: @@{"id": n, "size": [w, h],
          "regions": [{"label", "score", "bbox": [x0, y0, x1, y1], "polygon"?: [[x, y], ...]}, ...]   (reading order),
          "tables": [{"region": i, "cells": [[x0, y0, x1, y1, score], ...]}, ...]}
       or @@{"id": n, "error": "..."}
Prints @@READY when both models are loaded. No recognition, no training.

  .venv-paddle/Scripts/python.exe -X utf8 src/structure_worker.py --layout-dir models/layout/PP-DocLayoutV3 \
      --cells-dir models/table/RT-DETR-L_wired_table_cell_det
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys

os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')     # never reach for remote weights
_stdout = sys.stdout
sys.stdout = sys.stderr            # library prints go to stderr; only the protocol uses _stdout

STRIP_RATIO = 0.6      # a tall table is cut into strips at most this share of its width high ...
STRIP_OVERLAP = 0.2    # ... overlapping by this share of a strip, so every cell lies whole inside one strip
TABLE_PAD = 8          # px around the table region before cell detection
EDGE_MARGIN = 3        # px: a cell this close to a window edge inside the table is cut by the window


def reply(payload):
    _stdout.write('@@' + (payload if isinstance(payload, str) else json.dumps(payload)) + '\n')
    _stdout.flush()


def strips(height, width):
    """[(top, bottom, keep_top, keep_bottom)]: windows down a table; a cell is kept from the window whose
    keep zone holds its centre. The cell detector returns at most 300 boxes, too few for a 30-row table."""
    size = max(1, int(STRIP_RATIO * width))
    if height <= size * 1.25:
        return [(0, height, 0, height)]
    step = max(1, int(size * (1 - STRIP_OVERLAP)))
    tops = list(range(0, max(1, height - size), step)) + [max(0, height - size)]
    tops = sorted(set(tops))
    out = []
    for k, top in enumerate(tops):
        bottom = min(height, top + size)
        keep_top = 0 if k == 0 else (top + min(height, tops[k - 1] + size)) // 2
        keep_bottom = height if k == len(tops) - 1 else (tops[k + 1] + bottom) // 2
        out.append((top, bottom, keep_top, keep_bottom))
    return out


def cut_by_window(y0, y1, top, bottom, height, margin=EDGE_MARGIN):
    """True for a cell (y0..y1 inside the window top..bottom) that touches a window edge which is not a table
    edge: the cell runs on into the next window, so its box here is only a piece of it."""
    return (top > 0 and y0 <= margin) or (bottom < height and y1 >= bottom - top - margin)


def table_cells(detector, img, bbox):
    h, w = img.shape[:2]
    x0, y0 = max(0, int(bbox[0]) - TABLE_PAD), max(0, int(bbox[1]) - TABLE_PAD)
    x1, y1 = min(w, int(round(bbox[2])) + TABLE_PAD), min(h, int(round(bbox[3])) + TABLE_PAD)
    crop = img[y0:y1, x0:x1]
    out = []
    for top, bottom, keep_top, keep_bottom in strips(crop.shape[0], crop.shape[1]):
        result = detector.predict(crop[top:bottom], batch_size=1)[0]
        for box in result['boxes']:
            a, b, c, d = (float(v) for v in box['coordinate'])
            if cut_by_window(b, d, top, bottom, crop.shape[0]):
                continue
            centre = top + (b + d) / 2
            if keep_top <= centre < keep_bottom or (keep_bottom == crop.shape[0] and centre == keep_bottom):
                out.append([a + x0, b + top + y0, c + x0, d + top + y0, round(float(box['score']), 4)])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--layout-dir', required=True)
    ap.add_argument('--cells-dir', required=True)
    ap.add_argument('--device', default='cpu')
    args = ap.parse_args()
    import cv2
    import numpy as np
    from paddleocr import LayoutDetection, TableCellsDetection
    # enable_mkldnn=False: oneDNN + PIR raises NotImplementedError on Windows CPU (measured 05/12/2026)
    kw = dict(device=args.device, enable_mkldnn=False)
    layout = LayoutDetection(model_name='PP-DocLayoutV3', model_dir=args.layout_dir, **kw)
    cells = TableCellsDetection(model_name='RT-DETR-L_wired_table_cell_det', model_dir=args.cells_dir, **kw)
    reply('READY')
    for line in sys.stdin:
        if not line.strip():
            continue
        request_id = None
        try:
            request = json.loads(line)
            request_id = request['id']
            img = cv2.imdecode(np.frombuffer(base64.b64decode(request['png']), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                raise ValueError('bad image')
            regions = []
            for box in layout.predict(img, batch_size=1)[0]['boxes']:       # boxes come in reading order
                region = {'label': str(box['label']), 'score': round(float(box['score']), 4),
                          'bbox': [round(float(v), 1) for v in box['coordinate']]}
                if box.get('polygon_points') is not None:
                    region['polygon'] = np.asarray(box['polygon_points'], float).round(1).tolist()
                regions.append(region)
            tables = []
            if request.get('cells', True):
                for index, region in enumerate(regions):
                    if region['label'] == 'table':
                        tables.append({'region': index, 'cells': table_cells(cells, img, region['bbox'])})
            reply({'id': request_id, 'size': [img.shape[1], img.shape[0]], 'regions': regions, 'tables': tables})
        except Exception as error:     # noqa: BLE001 - report and keep serving
            reply({'id': request_id, 'error': type(error).__name__})


if __name__ == '__main__':
    main()
