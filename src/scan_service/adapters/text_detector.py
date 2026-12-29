"""Text-line detection with PP-OCRv5_server_det in a persistent .venv-paddle worker (research R4, update 05/12/2026).

Paddle cannot share the server's Python, so `TextDetector` keeps one worker process (src/text_det_worker.py) alive
and talks to it over stdin/stdout, one JSON per line; replies carry the "@@" prefix (library chatter has none):
  in : {"id": n, "png": "<base64 PNG>"}
  out: @@{"id": n, "polys": [[[x, y] x4], ...], "scores": [...], "size": [w, h]}   or   @@{"id": n, "error": "..."}
The worker prints @@READY once the model is loaded. Detection only: every line is still read by VietOCR.
"""
from __future__ import annotations

import base64
from collections import deque
import json
import os
from pathlib import Path
import queue
import subprocess
import threading

import numpy as np

from ..config import ROOT

DEFAULT_SCRIPT = ROOT / 'src/text_det_worker.py'
MIN_SIDE = 4                # px; smaller boxes are noise


class TextDetectorError(RuntimeError):
    pass


def resolve_python(path, root=ROOT) -> Path:
    """A venv's interpreter: `Scripts/python.exe` on Windows, `bin/python` elsewhere. Relative paths are under
    `root`. When the given layout is missing, the other one is tried; if neither exists, the path is returned
    as given (start() then reports it)."""
    path = Path(path)
    path = path if path.is_absolute() else Path(root) / path
    if path.is_file():
        return path
    if path.parent.name == 'Scripts':
        other = path.parent.parent / 'bin' / 'python'
    elif path.parent.name == 'bin':
        other = path.parent.parent / 'Scripts' / 'python.exe'
    else:
        return path
    return other if other.is_file() else path


def _bbox(poly):
    pts = np.asarray(poly, dtype=np.float64)
    x0, y0 = np.floor(pts.min(axis=0)).astype(int)
    x1, y1 = np.ceil(pts.max(axis=0)).astype(int)
    return [int(x0), int(y0), int(x1), int(y1)]


def order_lines(lines):
    """Reading order: rows top-down (a line joins a row when its centre is within half a line height), then
    left-to-right inside the row. Returns new dicts with `poly`, `score`, `bbox`."""
    items = []
    for line in lines:
        box = _bbox(line['poly'])
        items.append({'poly': [[float(x), float(y)] for x, y in line['poly']], 'score': float(line['score']),
                      'bbox': box})
    items.sort(key=lambda it: (it['bbox'][1] + it['bbox'][3]) / 2)
    rows = []
    for item in items:
        centre, height = (item['bbox'][1] + item['bbox'][3]) / 2, item['bbox'][3] - item['bbox'][1]
        if rows:
            row = rows[-1]
            row_centre = float(np.mean([(r['bbox'][1] + r['bbox'][3]) / 2 for r in row]))
            row_height = float(np.median([r['bbox'][3] - r['bbox'][1] for r in row]))
            if abs(centre - row_centre) <= 0.5 * min(row_height, height):
                row.append(item)
                continue
        rows.append([item])
    return [item for row in rows for item in sorted(row, key=lambda it: it['bbox'][0])]


def poly_crop(img, poly, pad: float = 0.15):
    """Perspective-crop one detected line, padded by `pad` x line height on every side; tall boxes are turned
    to read left to right. Returns None for boxes under MIN_SIDE px."""
    import cv2
    q = np.float32(poly)
    w = int(round(max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3]))))
    h = int(round(max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1]))))
    if w < MIN_SIDE or h < MIN_SIDE:
        return None
    p = pad * h
    dst = np.float32([[p, p], [w - 1 + p, p], [w - 1 + p, h - 1 + p], [p, h - 1 + p]])
    size = (int(round(w + 2 * p)), int(round(h + 2 * p)))
    out = cv2.warpPerspective(img, cv2.getPerspectiveTransform(q, dst), size, flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)
    if out.shape[0] > out.shape[1] * 1.5:
        out = cv2.rotate(out, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return out


class TextDetector:
    def __init__(self, python, script=DEFAULT_SCRIPT, model_dir=None, extra_args=(), timeout: float = 300):
        self.python, self.script = Path(python), Path(script)
        self.model_dir = Path(model_dir) if model_dir else None
        self.extra_args, self.timeout = tuple(str(a) for a in extra_args), float(timeout)
        self._proc, self._replies, self._stderr = None, None, deque(maxlen=40)
        self._lock, self._next_id, self._readers = threading.Lock(), 0, []

    # ---------------------------------------------------------------- process
    def start(self):
        if self._proc is not None and self._proc.poll() is None:
            return self
        if not self.python.is_file():
            raise TextDetectorError(f'Không tìm thấy Python của bộ phát hiện dòng ({self.python.parent.parent.name}/.../{self.python.name}).')
        cmd = [str(self.python), '-X', 'utf8', str(self.script)]
        if self.model_dir is not None:
            cmd += ['--model-dir', str(self.model_dir)]
        cmd += list(self.extra_args)
        env = {**os.environ, 'PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK': 'True', 'PYTHONIOENCODING': 'utf-8'}
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      cwd=str(ROOT), env=env, creationflags=flags)
        self._replies = queue.Queue()
        self._readers = [threading.Thread(target=self._read_stdout, args=(self._proc, self._replies), daemon=True),
                         threading.Thread(target=self._read_stderr, args=(self._proc,), daemon=True)]
        for reader in self._readers:
            reader.start()
        reply = self._wait(lambda r: r == 'READY', 'khởi động')
        if reply != 'READY':
            raise TextDetectorError('Bộ phát hiện dòng không khởi động được.')
        return self

    def warm_up(self):
        with self._lock:                # as request(): two threads must not start two workers
            self.start()

    @staticmethod
    def _read_stdout(proc, replies):
        for raw in proc.stdout:
            line = raw.decode('utf-8', 'replace').strip()
            if line.startswith('@@'):
                replies.put(line[2:])
        replies.put(None)                                    # EOF: the worker exited

    def _read_stderr(self, proc):
        for raw in proc.stderr:
            self._stderr.append(raw.decode('utf-8', 'replace').rstrip())

    def _wait(self, accept, what):
        try:
            while True:
                reply = self._replies.get(timeout=self.timeout)
                if reply is None:
                    code = self._proc.wait(timeout=5)
                    self.close()
                    raise TextDetectorError(f'Bộ phát hiện dòng đã dừng ({what}, mã {code}).')
                if accept(reply):
                    return reply
        except queue.Empty:
            self.close()
            raise TextDetectorError(f'Bộ phát hiện dòng quá {self.timeout:.0f} s ({what}).') from None

    def close(self):
        proc, self._proc = self._proc, None
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
            proc.wait(timeout=5)
        except Exception:        # noqa: BLE001 - stop the worker whatever state it is in
            proc.kill()
            proc.wait(timeout=5)
        for reader in self._readers:
            reader.join(timeout=2)
        for stream in (proc.stdout, proc.stderr):
            try:
                stream.close()
            except OSError:
                pass

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.close()

    # -------------------------------------------------------------- detection
    def request(self, img_bgr, what='phát hiện dòng', **fields) -> dict:
        """Send one page (plus extra JSON fields) to the worker and wait for its reply (shared with the
        structure worker, T093)."""
        import cv2
        with self._lock:
            self.start()
            ok, data = cv2.imencode('.png', img_bgr)
            if not ok:
                raise TextDetectorError('Không mã hóa được ảnh trang.')
            self._next_id += 1
            request_id = self._next_id
            message = json.dumps({'id': request_id, 'png': base64.b64encode(data.tobytes()).decode('ascii'), **fields})
            try:
                self._proc.stdin.write((message + '\n').encode('utf-8'))
                self._proc.stdin.flush()
            except OSError:
                self.close()
                raise TextDetectorError(f'Worker {what} đã dừng (gửi ảnh).') from None

            def mine(raw):
                return raw != 'READY' and json.loads(raw).get('id') == request_id
            reply = json.loads(self._wait(mine, what))
        if 'error' in reply:
            raise TextDetectorError(f"Worker {what} báo lỗi: {reply['error']}")
        return reply

    def detect(self, img_bgr):
        """BGR page -> [{'poly', 'score', 'bbox'}] in reading order, in the page's pixel coordinates."""
        reply = self.request(img_bgr)
        return order_lines([{'poly': p, 'score': s} for p, s in zip(reply['polys'], reply['scores'])])
