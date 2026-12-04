"""N9: demo chạy trọn trên CPU — ảnh JPEG ESP32 → nắn trang → nâng ảnh → layout/dòng/bảng → VietOCR → DOCX.

Hai tiến trình:
- tiến trình chính (.venv-ocr): nắn trang, 1a, 1b (NAFNet, tùy chọn), VietOCR, dựng trang, xuất DOCX/HTML;
- tiến trình phụ (.venv-paddle, `n9_paddle_worker.py`): hướng trang, layout, detector dòng, model bảng.

Dùng:
  # một ảnh
  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n9_demo.py run data/esp32/000009.jpg --config 1a
  # đo trên 10 trang test (so với lớp text PDF như N8, qua homography N1)
  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n9_demo.py eval --config 1a 1a+1b
  # server web: tải ảnh lên, hoặc kéo ảnh từ ESP32-CAM (http://<ip>/hires), hoặc ESP32 POST ảnh vào /ocr_raw
  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n9_demo.py serve --port 8000
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from enhance import enhance_1a  # noqa: E402
from n1_align import detect_page  # noqa: E402
from n8_pipeline import assemble, write_docx, write_html  # noqa: E402

try:   # chỉ cần cho `serve`; nhập ở mức module để FastAPI phân giải được chú thích kiểu (do `from __future__ import annotations`)
    from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
    from fastapi.responses import HTMLResponse
    from fastapi.staticfiles import StaticFiles
except ImportError:  # pragma: no cover
    FastAPI = None

ROOT = Path(__file__).resolve().parents[1]
PAGE_W = 1180   # bề rộng khung chuẩn (render 144 DPI), mọi model đã được đo ở cỡ này
CONFIGS = {
    "1a": dict(lay="1a", det="1a"),          # bản CPU nhẹ: không cần NAFNet
    "1a+1b": dict(lay="1a", det="1b"),       # tốt nhất ở N8: detector dòng trên ảnh phục hồi 1b
}


class PaddleWorker:
    def __init__(self, python=ROOT / ".venv-paddle/Scripts/python.exe"):
        self.p = subprocess.Popen([str(python), "-X", "utf8", str(Path(__file__).parent / "n9_paddle_worker.py")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding="utf-8", bufsize=1)
        ready = json.loads(self.p.stdout.readline())
        assert ready.get("ready"), ready
        self.lock = threading.Lock()

    def call(self, **req):
        with self.lock:
            self.p.stdin.write(json.dumps(req) + "\n")
            self.p.stdin.flush()
            resp = json.loads(self.p.stdout.readline())
        if "error" in resp:
            raise RuntimeError(resp["error"])
        return resp

    def close(self):
        self.p.terminate()


def decode_jpeg(data: bytes) -> np.ndarray:
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(BytesIO(data))).convert("RGB")
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


# nhãn PP-LCNet_doc_ori = góc ảnh đã bị xoay theo chiều kim đồng hồ (kiểm tra: xoay ảnh 90° cùng chiều → nhãn "90");
# sửa bằng cách xoay ngược lại
ROT = {90: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_CLOCKWISE}


def rectify(img: np.ndarray):
    """Tìm tứ giác trang (N1) và nắn về bề rộng PAGE_W, giữ tỉ lệ của tứ giác.
    Trang thường bị cắt mép trên/dưới bởi khung ảnh, nên không ép về tỉ lệ A4.
    Trả về (ảnh nắn, mặt nạ vùng có dữ liệu, homography ảnh gốc → ảnh nắn, tứ giác)."""
    q = detect_page(img)
    h0, w0 = img.shape[:2]
    if q is None:
        q = np.float32([[0, 0], [w0 - 1, 0], [w0 - 1, h0 - 1], [0, h0 - 1]])
    tl, tr, br, bl = q
    w = (np.linalg.norm(tr - tl) + np.linalg.norm(br - bl)) / 2
    h = (np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2
    W, H = PAGE_W, int(round(h * PAGE_W / max(w, 1)))
    M = cv2.getPerspectiveTransform(np.float32(q), np.float32([[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]]))
    rect = cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=0)
    valid = cv2.warpPerspective(np.ones((h0, w0), np.uint8), M, (W, H), flags=cv2.INTER_NEAREST)
    return rect, valid, M, q


def fit_text_horizontal(polys, W):
    """Ước lượng hiệu chỉnh phối cảnh nhỏ làm mọi dòng chữ nằm ngang.
    Nắn theo tứ giác trang chưa đủ: mép trang hay bị khung ảnh cắt nên dòng chữ vẫn nghiêng 1–2°, nghiêng khác nhau
    theo vị trí dọc (phối cảnh), đủ để khung dòng trục-thẳng của detector phủ hai dòng.
    Mô hình y' = (s·x + y) / (g·x + 1): dòng tâm (xc, yc), độ dốc m nằm ngang khi m·(1 + g·xc) = g·yc − s,
    tuyến tính theo (g, s) → bình phương tối thiểu có cắt ngoại lai. Trả về ma trận 3×3 (hoặc đơn vị nếu thiếu dòng)."""
    rows = []
    for p in polys:
        p = np.asarray(p, float).reshape(-1, 2)
        if len(p) != 4:
            continue
        a, b = (p[0] + p[3]) / 2, (p[1] + p[2]) / 2   # trung điểm cạnh trái, cạnh phải
        L = b[0] - a[0]
        h = (np.linalg.norm(p[3] - p[0]) + np.linalg.norm(p[2] - p[1])) / 2
        if L < 0.15 * W or L < 6 * h:
            continue
        m = (b[1] - a[1]) / L
        xc, yc = (a + b) / 2
        rows.append((m, xc, yc, L))
    if len(rows) < 6:
        return np.eye(3)
    r = np.array(rows)
    m, xc, yc, w = r[:, 0], r[:, 1], r[:, 2], np.sqrt(r[:, 3])
    keep = np.ones(len(r), bool)
    for _ in range(3):
        A = np.c_[yc - m * xc, -np.ones(len(r))]   # m = g·(yc − m·xc) − s
        sol, *_ = np.linalg.lstsq(A[keep] * w[keep, None], m[keep] * w[keep], rcond=None)
        res = np.abs(A @ sol - m)
        keep = res <= max(3 * np.median(res[keep]), 2e-3)
    g, s_ = sol
    return np.array([[1, 0, 0], [s_, 1, 0], [g, 0, 1]], float)


def apply_correction(img, M, W, H, C):
    """Ghép hiệu chỉnh C (trong khung đã nắn) vào M, rồi đưa trang về lại bề rộng W. Trả về (ảnh, mặt nạ, M mới)."""
    c = cv2.perspectiveTransform(np.float32([[[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]]]), C)[0]
    x0, y0 = c.min(0)
    x1, y1 = c.max(0)
    k = W / max(x1 - x0, 1)
    S = np.array([[k, 0, -k * x0], [0, k, -k * y0], [0, 0, 1]], float)
    M2 = S @ C @ M
    H2 = int(round(k * (y1 - y0)))
    rect = cv2.warpPerspective(img, M2, (W, H2), flags=cv2.INTER_CUBIC, borderValue=0)
    valid = cv2.warpPerspective(np.ones(img.shape[:2], np.uint8), M2, (W, H2), flags=cv2.INTER_NEAREST)
    return rect, valid, M2


class Pipeline:
    def __init__(self, weights=ROOT / "work/n5/ckpt/vietocr_ft_mix.pth", restore=ROOT / "work/n3/ckpt/v1/best.pt",
                 threads=None):
        import torch
        if threads:
            torch.set_num_threads(threads)
        from n2_eval import load_model
        t = time.time()
        self.pred = load_model("vgg_transformer", "cpu", weights)
        self.restore_path = restore
        self.nafnet = None
        self.worker = PaddleWorker()
        self.load_sec = round(time.time() - t, 1)
        self.lock = threading.Lock()

    def restore_1b(self, img):
        import torch
        from restore_model import NAFNet, restore_image
        if self.nafnet is None:
            ck = torch.load(self.restore_path, map_location="cpu", weights_only=False)
            self.nafnet = NAFNet(width=ck.get("width", 32)).eval()
            self.nafnet.load_state_dict(ck["model"])
        with torch.no_grad():
            return restore_image(self.nafnet, img, "cpu")

    def run(self, data: bytes, config="1a", out_dir: Path | None = None, name="page"):
        with self.lock:
            return self._run(data, config, out_dir, name)

    def _run(self, data, config, out_dir, name):
        cfg = CONFIGS[config]
        out_dir = Path(out_dir or tempfile.mkdtemp(prefix="n9_"))
        (out_dir / "figures").mkdir(parents=True, exist_ok=True)
        sec = {}
        t = time.time()
        img = decode_jpeg(data)
        tmp = out_dir / "input.jpg"
        tmp.write_bytes(data)
        angle = self.worker.call(op="orient", path=str(tmp))["angle"]
        if angle in ROT:
            img = cv2.rotate(img, ROT[angle])
        raw, valid, M, quad = rectify(img)
        # chỉnh nghiêng theo dòng chữ: detector chạy trên ảnh nửa cỡ (nhanh), đo độ dốc từng dòng
        half = out_dir / "deskew_half.png"
        cv2.imwrite(str(half), cv2.resize(raw, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
        polys = [np.asarray(p, float) * 2 for p in self.worker.call(op="polys", path=str(half))["polys"]]
        C = fit_text_horizontal(polys, raw.shape[1])
        if not np.allclose(C, np.eye(3)):
            raw, valid, M = apply_correction(img, M, raw.shape[1], raw.shape[0], C)
        sec["orient+rectify"] = round(time.time() - t, 2)
        t = time.time()
        e1a = enhance_1a(raw)
        e1a[valid == 0] = 0
        imgs = {"raw": raw, "1a": e1a}
        sec["1a"] = round(time.time() - t, 2)
        if "1b" in cfg.values():
            t = time.time()
            imgs["1b"] = self.restore_1b(raw)
            imgs["1b"][valid == 0] = 0
            sec["1b"] = round(time.time() - t, 2)
        paths = {}
        for k in set(cfg.values()):
            paths[k] = out_dir / f"page_{k}.png"
            cv2.imwrite(str(paths[k]), imgs[k])
        cv2.imwrite(str(out_dir / "page_raw.png"), raw)
        r = self.worker.call(op="analyze", lay=str(paths[cfg["lay"]]), det=str(paths[cfg["det"]]))
        sec.update({f"paddle_{k}": v for k, v in r["sec"].items()})
        t = time.time()
        tables = r["tables"]
        blocks = assemble(name, imgs[cfg["lay"]], raw, imgs["1a"], r["layout"], r["lines"],
                          lambda box: tables.get("_".join(str(int(round(c))) for c in box)), self.pred, out_dir / "figures")
        sec["ocr+assemble"] = round(time.time() - t, 2)
        t = time.time()
        page = {"page": name, "blocks": blocks}
        write_docx([page], out_dir / "output.docx", out_dir / "figures")
        write_html([page], out_dir / "output.html")
        sec["export"] = round(time.time() - t, 2)
        sec["total"] = round(sum(v for k, v in sec.items()), 2)
        res = {"config": config, "angle": angle, "quad": np.round(quad, 1).tolist(), "M": M.tolist(),
               "deskew": np.round(C, 7).tolist(),
               "size": [raw.shape[1], raw.shape[0]], "sec": sec, "n_blocks": len(blocks),
               "counts": {k: sum(b["kind"] == k for b in blocks) for k in ("title", "text", "caption", "furniture",
                                                                            "table", "figure")}}
        (out_dir / "result.json").write_text(json.dumps({**res, "blocks": blocks}, ensure_ascii=False), encoding="utf-8")
        return {**res, "dir": str(out_dir), "blocks": blocks}


# ----------------------------------------------------------------------------- đo trên trang test

def to_render(blocks, H):
    """Đổi khung trong ảnh nắn N9 sang khung render N1 (để chấm bằng cùng tham chiếu PDF như N8)."""
    def tb(b):
        q = cv2.perspectiveTransform(np.float32([[[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]]]), H)[0]
        return [float(q[:, 0].min()), float(q[:, 1].min()), float(q[:, 0].max()), float(q[:, 1].max())]
    out = []
    for b in blocks:
        nb = dict(b, box=tb(b["box"]))
        if b["kind"] not in ("figure", "table"):
            nb["lines"] = [(tb(x), t) for x, t in b["lines"]]
        out.append(nb)
    return out


def evaluate(args):
    import pypdfium2 as pdfium
    from n7_eval import valid_mask
    from n8_pipeline import TEST, evaluate_page, gt_page
    pipe = Pipeline(threads=args.threads)
    print("load", pipe.load_sec, "s", flush=True)
    align = {int(Path(r["image"]).stem): r for r in json.loads((ROOT / "work/n1_alignment/alignment.json").read_text("utf-8"))}
    layout_draft = json.loads((ROOT / "work/n2_data/layout/layout_draft.json").read_text("utf-8"))["pages"]
    tables_gt = {}
    for g in json.loads((ROOT / "work/n7_tables/gt.json").read_text("utf-8")):
        tables_gt.setdefault(g["page"], []).append(g)
    pdf = pdfium.PdfDocument(str(ROOT / "data/P17878411dab3c0b918424157e400ddf99c.pdf"))
    report = {}
    for config in args.config:
        rows = []
        for page in args.pages or TEST:
            out = ROOT / "work/n9" / config / f"{page:06d}"
            res = pipe.run((ROOT / "data/esp32" / f"{page:06d}.jpg").read_bytes(), config, out, f"{page:06d}")
            if res["angle"]:
                print("  cảnh báo: trang bị xoay", res["angle"], "độ — bỏ qua chấm điểm", flush=True)
                continue
            # ảnh nắn N9 → ảnh ESP32 gốc → khung render
            H = np.array(align[page]["H_esp_to_render"]) @ np.linalg.inv(np.array(res["M"]))
            blocks = to_render(res["blocks"], H)
            valid = valid_mask(cv2.imread(str(ROOT / "work/n2_data/pages/esp_raw" / f"{page:06d}.png")))
            gl, gf = gt_page(page, pdf, align, layout_draft, tables_gt, valid)
            ev = evaluate_page({"page": page, "blocks": blocks, "sec": res["sec"]["total"]}, gl, gf,
                               tables_gt.get(page, []), valid)
            ev["sec_detail"] = res["sec"]
            rows.append(ev)
            print(config, page, "cer_doc", round(ev["cer_doc"][0] / max(ev["cer_doc"][1], 1), 4),
                  "cer_loc", round(ev["cer_loc"][0] / max(ev["cer_loc"][1], 1), 4), "tables", ev["tables"],
                  "fig", ev["fig"], "sec", res["sec"], flush=True)
        tabs = [t for r in rows for t in r["tables"]]
        stages = {}
        for r in rows:
            for k, v in r["sec_detail"].items():
                stages.setdefault(k, []).append(v)
        agg = {"pages": len(rows),
               "cer_doc": round(sum(r["cer_doc"][0] for r in rows) / sum(r["cer_doc"][1] for r in rows), 4),
               "cer_loc": round(sum(r["cer_loc"][0] for r in rows) / sum(r["cer_loc"][1] for r in rows), 4),
               "teds": round(float(np.mean([t["teds"] for t in tabs])), 4) if tabs else None,
               "fig_recall": round(sum(r["fig"][0] for r in rows) / max(sum(r["fig"][1] for r in rows), 1), 3),
               "fig_precision": round(sum(r["fig"][2] for r in rows) / max(sum(r["fig"][3] for r in rows), 1), 3),
               "sec_mean": {k: round(float(np.mean(v)), 2) for k, v in stages.items()}}
        report[config] = {"mean": agg, "pages": rows}
        print(config, "MEAN", json.dumps(agg, ensure_ascii=False), flush=True)
    (ROOT / "work/n9").mkdir(parents=True, exist_ok=True)
    (ROOT / f"work/n9/report{args.tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    pipe.worker.close()


# ----------------------------------------------------------------------------- server web

PAGE = """<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PBL6 OCR demo</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#f5f5f4;color:#1c1917}
header{padding:16px 20px;background:#1c1917;color:#fafaf9}header h1{margin:0;font-size:18px}
main{display:grid;grid-template-columns:340px 1fr;gap:16px;padding:16px;max-width:1400px;margin:auto}
@media(max-width:800px){main{grid-template-columns:1fr}}
section{background:#fff;border:1px solid #e7e5e4;border-radius:8px;padding:14px}
h2{font-size:14px;margin:0 0 10px}label{display:block;font-size:13px;margin:8px 0 4px}
input,select,button{font:inherit;width:100%;box-sizing:border-box;padding:7px;border:1px solid #d6d3d1;border-radius:6px}
button{background:#1c1917;color:#fff;border:0;margin-top:10px;cursor:pointer}button:disabled{opacity:.5}
#status{font-size:13px;margin-top:10px;white-space:pre-wrap}#times td{padding:2px 8px;font-size:13px}
iframe{width:100%;height:75vh;border:1px solid #e7e5e4;border-radius:6px;background:#fff}
.row{display:flex;gap:8px;align-items:center}.row a{white-space:nowrap}
</style>
<header><h1>PBL6 — OCR tài liệu tiếng Việt từ ảnh ESP32-CAM</h1></header>
<main>
<div>
<section><h2>1. Chọn ảnh</h2>
<label>Tải ảnh JPEG lên</label><input type="file" id="file" accept="image/jpeg">
<label>…hoặc chụp từ ESP32-CAM (địa chỉ IP)</label><input id="host" placeholder="192.168.1.50">
<label>Cấu hình</label><select id="config"><option value="1a">1a — nhanh (CPU)</option><option value="1a+1b">1a+1b — chính xác hơn (thêm NAFNet)</option></select>
<button id="go">Nhận dạng</button><div id="status"></div></section>
<section style="margin-top:16px"><h2>Thời gian từng khâu (giây)</h2><table id="times"></table></section>
</div>
<section><div class="row"><h2 style="flex:1">2. Kết quả</h2><a id="docx" href="#" hidden>Tải DOCX</a></div>
<iframe id="view" title="Kết quả"></iframe></section>
</main>
<script>
const $=id=>document.getElementById(id);
$('go').onclick=async()=>{
  const f=$('file').files[0], host=$('host').value.trim(), cfg=$('config').value;
  if(!f&&!host){$('status').textContent='Chọn ảnh hoặc nhập IP ESP32.';return}
  $('go').disabled=true;$('status').textContent='Đang xử lý…';$('docx').hidden=true;
  try{
    let r;
    if(f){const fd=new FormData();fd.append('file',f);fd.append('config',cfg);r=await fetch('ocr',{method:'POST',body:fd})}
    else r=await fetch('capture?host='+encodeURIComponent(host)+'&config='+encodeURIComponent(cfg),{method:'POST'});
    const j=await r.json(); if(!r.ok) throw new Error(j.detail||r.status);
    $('view').src=j.html_url; $('docx').href=j.docx_url; $('docx').hidden=false;
    $('times').innerHTML=Object.entries(j.sec).map(([k,v])=>`<tr><td>${k}</td><td>${v}</td></tr>`).join('');
    $('status').textContent=`Xong: ${j.counts.text+j.counts.title} khối chữ, ${j.counts.table} bảng, ${j.counts.figure} hình.`;
  }catch(e){$('status').textContent='Lỗi: '+e.message}
  $('go').disabled=false;
};
</script></html>"""


def serve(args):
    import requests
    import uvicorn
    jobs = ROOT / "work/n9/jobs"
    jobs.mkdir(parents=True, exist_ok=True)
    pipe = Pipeline(threads=args.threads)
    app = FastAPI(title="PBL6 OCR demo")
    app.mount("/jobs", StaticFiles(directory=jobs), name="jobs")

    def process(data: bytes, config: str):
        if config not in CONFIGS:
            raise HTTPException(400, f"config phải là một trong {list(CONFIGS)}")
        if not data.startswith(b"\xff\xd8"):
            raise HTTPException(400, "Chỉ nhận ảnh JPEG")
        if len(data) > 10 * 1024 * 1024:
            raise HTTPException(400, "Ảnh lớn hơn 10 MB")
        jid = time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
        res = pipe.run(data, config, jobs / jid, "1")
        return {"job": jid, "config": config, "sec": res["sec"], "counts": res["counts"],
                "html_url": f"jobs/{jid}/output.html", "docx_url": f"jobs/{jid}/output.docx"}

    @app.get("/", response_class=HTMLResponse)
    def home():
        return PAGE

    @app.get("/health")
    def health():
        return {"status": "ok", "configs": list(CONFIGS)}

    @app.post("/ocr")
    def ocr(file: UploadFile = File(...), config: str = Form("1a")):
        return process(file.file.read(), config)

    @app.post("/ocr_raw")
    async def ocr_raw(request: Request, config: str = "1a"):
        """Cho ESP32 POST thẳng ảnh JPEG (Content-Type: image/jpeg), giống /upload_raw của backend nhóm."""
        data = await request.body()
        from starlette.concurrency import run_in_threadpool
        return await run_in_threadpool(process, data, config)

    @app.post("/capture")
    def capture(host: str, config: str = "1a"):
        """Server kéo một ảnh 1600×1200 từ firmware CameraWebServer (endpoint /hires)."""
        try:
            r = requests.get(f"http://{host}/hires", timeout=20)
            r.raise_for_status()
        except requests.RequestException as ex:
            raise HTTPException(502, f"Không lấy được ảnh từ ESP32: {ex}") from ex
        return process(r.content, config)

    print(f"Model nạp trong {pipe.load_sec} s. Mở http://127.0.0.1:{args.port}/", flush=True)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("image", type=Path)
    r.add_argument("--config", default="1a", choices=list(CONFIGS))
    r.add_argument("--out", type=Path)
    e = sub.add_parser("eval")
    e.add_argument("--config", nargs="+", default=["1a", "1a+1b"], choices=list(CONFIGS))
    e.add_argument("--pages", nargs="*", type=int)
    e.add_argument("--tag", default="")
    s = sub.add_parser("serve")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    for p in (r, e, s):
        p.add_argument("--threads", type=int, default=None)
    args = ap.parse_args()
    if args.cmd == "run":
        pipe = Pipeline(threads=args.threads)
        res = pipe.run(args.image.read_bytes(), args.config, args.out or ROOT / "work/n9/run" / args.image.stem,
                       args.image.stem)
        print(json.dumps({k: res[k] for k in ("dir", "sec", "counts", "angle")}, ensure_ascii=False))
        pipe.worker.close()
    elif args.cmd == "eval":
        evaluate(args)
    else:
        serve(args)


if __name__ == "__main__":
    main()
