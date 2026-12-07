"""Test-only stand-in for src/structure_worker.py: same stdin/stdout protocol, fixed answers, no model.

  python fake_structure_worker.py [--error] [--miss-column-when-bright]
Each request gets a title region (0-1000 x 20-80), a table region (100-700 x 200-330) with a 3x4 cell grid
(columns at 100/160/400/520/700, rows at 200/250/290/330) and a seal region (750-950 x 400-600).
--miss-column-when-bright: on a page brighter than 250 (mean) the first column's cells are missed and a stray
box overlapping two cells is added, so the grid does not place every detected cell (as on photo 3032).
"""
import argparse
import json
import sys

XS = [100, 160, 400, 520, 700]
YS = [200, 250, 290, 330]


def bright(png_b64):
    import base64
    import cv2
    import numpy as np
    img = cv2.imdecode(np.frombuffer(base64.b64decode(png_b64), np.uint8), cv2.IMREAD_GRAYSCALE)
    return float(img.mean()) > 250


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--error', action='store_true')
    ap.add_argument('--miss-column-when-bright', action='store_true')
    a, _unknown = ap.parse_known_args()
    print('library chatter that is not protocol', flush=True)
    print('@@READY', flush=True)
    for line in sys.stdin:
        request = json.loads(line)
        if a.error:
            print('@@' + json.dumps({'id': request['id'], 'error': 'boom'}), flush=True)
            continue
        regions = [{'label': 'doc_title', 'score': 0.9, 'bbox': [0, 20, 1000, 80]},
                   {'label': 'table', 'score': 0.9, 'bbox': [100, 200, 700, 330]},
                   {'label': 'seal', 'score': 0.9, 'bbox': [750, 400, 950, 600]}]
        cells = [[XS[c], YS[r], XS[c + 1], YS[r + 1], 0.9] for r in range(3) for c in range(4)]
        if a.miss_column_when_bright and bright(request['png']):
            cells = [c for c in cells if c[0] != XS[0]] + [[XS[1], 220, XS[2], 275, 0.5]]
        tables = [{'region': 1, 'cells': cells}] if request.get('cells', True) else []
        print('@@' + json.dumps({'id': request['id'], 'size': [1000, 1000], 'regions': regions, 'tables': tables}),
              flush=True)


if __name__ == '__main__':
    main()
