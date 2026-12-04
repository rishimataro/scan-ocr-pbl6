"""Test-only stand-in for src/text_det_worker.py: same stdin/stdout protocol, fixed answers, no model.

  python fake_text_det_worker.py [--die-after N] [--no-ready] [--error]
Each request {"id": n, "png": "<base64>"} gets @@{"id": n, "polys": [...], "scores": [...], "size": [w, h]}:
two horizontal lines spanning the image, plus one vertical line at the right edge.
"""
import argparse
import base64
import json
import sys

import cv2
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--die-after', type=int, default=-1)
    ap.add_argument('--no-ready', action='store_true')
    ap.add_argument('--error', action='store_true')
    a, _unknown = ap.parse_known_args()
    print('library chatter that is not protocol', flush=True)
    if not a.no_ready:
        print('@@READY', flush=True)
    served = 0
    for line in sys.stdin:
        if a.die_after >= 0 and served >= a.die_after:
            sys.exit(3)
        request = json.loads(line)
        if a.error:
            print('@@' + json.dumps({'id': request['id'], 'error': 'boom'}), flush=True)
            continue
        img = cv2.imdecode(np.frombuffer(base64.b64decode(request['png']), np.uint8), cv2.IMREAD_COLOR)
        h, w = img.shape[:2]
        polys = [[[10, 60], [w - 40, 60], [w - 40, 90], [10, 90]],
                 [[10, 10], [w - 40, 10], [w - 40, 40], [10, 40]],
                 [[w - 30, 10], [w - 10, 10], [w - 10, h - 10], [w - 30, h - 10]]]
        print('@@' + json.dumps({'id': request['id'], 'polys': polys, 'scores': [0.9, 0.8, 0.7], 'size': [w, h]}),
              flush=True)
        served += 1


if __name__ == '__main__':
    main()
