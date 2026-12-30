"""F03 scan service on Modal, CPU only: one container that starts on the first request and stops when idle.

  .venv/Scripts/modal.exe deploy scripts/modal_app.py        (prints the fixed HTTPS address for SCAN_API_BASE)
"""
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ('models/retrain/m4_nafnet_all/best.pt', 'models/retrain/m4_nafnet_all/config.json',
           'models/ocr/esp32_stage4/best_vietocr.pth', 'models/ocr/esp32_stage4/config_stage3_inference.yml',
           'models/ocr/esp32_stage4/best_validation_metrics.json', 'models/dewarp/uvdoc_best_model.pkl')
PADDLE_MODELS = ('models/text_det/PP-OCRv5_server_det', 'models/layout/PP-DocLayoutV3',
                 'models/table/RT-DETR-L_wired_table_cell_det')
STUCK_SECONDS = 20 * 60       # no progress for this long: let Modal stop the container, the restart closes the job
CODE = ('src', 'configs', 'assets/fonts', 'docs/requirements/contracts')

image = (modal.Image.debian_slim(python_version='3.12')
         .apt_install('libgl1', 'libglib2.0-0', 'libgomp1')
         .pip_install('uv')
         .add_local_file(ROOT / 'requirements/f03.lock.txt', '/tmp/f03.txt', copy=True)
         .add_local_file(ROOT / 'requirements/paddle_det.lock.txt', '/tmp/paddle.txt', copy=True)
         .run_commands('pip install --no-deps -r /tmp/f03.txt --extra-index-url https://download.pytorch.org/whl/cpu',
                       'uv venv --python 3.10 /app/.venv-paddle',
                       'uv pip install --python /app/.venv-paddle/bin/python --no-deps -r /tmp/paddle.txt')
         .env({'PYTHONPATH': '/app/src:/app', 'PYTHONUTF8': '1'}))
for name in WEIGHTS:
    image = image.add_local_file(ROOT / name, f'/app/{name}', copy=True)
for name in PADDLE_MODELS:
    image = image.add_local_dir(ROOT / name, f'/app/{name}', copy=True)
for name in CODE:
    image = image.add_local_dir(ROOT / name, f'/app/{name}', ignore=['**/__pycache__/**'])

app = modal.App('docscan')


# One container only: SQLite and the in-process queue have a single writer, and it caps the cost.
@app.function(image=image, volumes={'/data': modal.Volume.from_name('docscan-data', create_if_missing=True, version=2)},
              cpu=(1.0, 4.0), memory=4096, max_containers=1, scaledown_window=120, timeout=600)
@modal.concurrent(max_inputs=50)
@modal.asgi_app(label='docscan')
def serve():
    import logging
    import threading
    import time
    import urllib.request

    from scan_service.api import create_app
    from scan_service.config import Settings

    logging.basicConfig(level=logging.INFO)
    api = create_app(Settings(data_dir=Path('/data'), warm_up=True))
    url = serve.get_web_url()

    def stay_awake():
        """Modal stops a container without requests, so a running job calls its own address until it ends."""
        store, seen, since = api.state.store, None, time.monotonic()
        while True:
            time.sleep(30)
            now = store.running_jobs(), store.queued_job_ids()
            if now != seen:
                seen, since = now, time.monotonic()
            if any(now) and time.monotonic() - since < STUCK_SECONDS:
                try:
                    urllib.request.urlopen(url, timeout=20).close()
                except OSError:         # the 404 is expected; the request alone counts
                    pass
    threading.Thread(target=stay_awake, daemon=True).start()
    return api


@app.function(schedule=modal.Period(hours=12))
def wake_to_purge():
    """The 24 h retention runs inside the server, which sleeps: wake it so expired scans go even when nobody scans."""
    import urllib.error
    import urllib.request
    try:
        urllib.request.urlopen(serve.get_web_url(), timeout=150).close()
    except urllib.error.HTTPError:      # 404 from the server itself: it is awake
        pass
