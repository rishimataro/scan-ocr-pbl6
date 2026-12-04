"""N8 (Colab): layout + bảng trên vùng bảng *dự đoán* (không dùng nhãn), để chạy đầu-cuối cục bộ.

1. Layout PP-DocLayout_plus-L (và DocLayout-YOLO nếu có) trên trang đã nắn của từng biến thể ảnh.
2. Với mỗi vùng `table` dự đoán: SLANeXt_wireless, SLANet_plus (cấu trúc) + RT-DETR wireless cell det (ô).

  python n8_colab.py --data /content/n2 --out /content/n8 --pages 3 4 7 9 11 14 25 32 38 44 \
      --variants esp_raw esp_1a esp_1b_v1 scan
Kết quả: layout_<model>.json  {model: {variant: {page: [{label, score, box}]}}}
         tables_pred.json     {"variant/page/x0_y0_x1_y1": {SLANeXt_wireless: {...}, SLANet_plus: {...}, cells_det: [...]}}
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def poly_to_box(p):
    p = np.asarray(p, float).reshape(-1, 2)
    return [round(float(p[:, 0].min()), 1), round(float(p[:, 1].min()), 1),
            round(float(p[:, 0].max()), 1), round(float(p[:, 1].max()), 1)]


def run_doclayout_yolo(files, conf=0.2):
    try:
        from doclayout_yolo import YOLOv10
        from huggingface_hub import hf_hub_download
    except ImportError:
        return None
    w = hf_hub_download("juliozhao/DocLayout-YOLO-DocStructBench", "doclayout_yolo_docstructbench_imgsz1024.pt")
    m = YOLOv10(w)
    out = {}
    for f in files:
        r = m.predict(str(f), imgsz=1024, conf=conf, device="cuda:0", verbose=False)[0]
        names = r.names
        out[f.stem] = [{"label": names[int(c)], "score": round(float(s), 3), "box": [round(float(v), 1) for v in b]}
                       for b, c, s in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist())]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--variants", nargs="+", default=["esp_raw", "esp_1a", "esp_1b_v1", "scan"])
    ap.add_argument("--pages", nargs="*", type=int)
    ap.add_argument("--layout-model", default="PP-DocLayout_plus-L")
    ap.add_argument("--threshold", type=float, default=0.3)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    from paddleocr import LayoutDetection, TableCellsDetection, TableStructureRecognition

    files_of = {}
    for v in args.variants:
        fs = sorted((args.data / "pages" / v).glob("*.png"))
        files_of[v] = [f for f in fs if not args.pages or int(f.stem) in args.pages]

    layouts = {args.layout_model: {}}
    lm = LayoutDetection(model_name=args.layout_model)
    for v, files in files_of.items():
        layouts[args.layout_model][v] = {}
        for f in files:
            res = lm.predict(cv2.imread(str(f)), batch_size=1, threshold=args.threshold, layout_nms=True)[0]
            layouts[args.layout_model][v][f.stem] = [
                {"label": b["label"], "score": round(float(b["score"]), 3), "box": [round(float(c), 1) for c in b["coordinate"]]}
                for b in res["boxes"]]
        print("layout", args.layout_model, v, flush=True)
        dy = run_doclayout_yolo(files)
        if dy is not None:
            layouts.setdefault("DocLayout-YOLO", {})[v] = dy
            print("layout DocLayout-YOLO", v, flush=True)
    (args.out / "layouts.json").write_text(json.dumps(layouts), encoding="utf-8")

    # vùng bảng dự đoán (hợp các model layout, bỏ trùng theo khung làm tròn)
    jobs = {}
    for model, by_v in layouts.items():
        for v, by_p in by_v.items():
            for p, regs in by_p.items():
                for r in regs:
                    if r["label"] == "table" and r["score"] >= args.threshold:
                        b = [int(round(c)) for c in r["box"]]
                        jobs[f"{v}/{p}/{b[0]}_{b[1]}_{b[2]}_{b[3]}"] = (v, p, b)
    print("table regions", len(jobs), flush=True)
    imgs = {}
    out = {k: {} for k in jobs}
    pad = 8

    def crop(v, p, b):
        if (v, p) not in imgs:
            imgs[(v, p)] = cv2.imread(str(args.data / "pages" / v / f"{p}.png"))
        img = imgs[(v, p)]
        x0, y0 = max(b[0] - pad, 0), max(b[1] - pad, 0)
        x1, y1 = min(b[2] + pad, img.shape[1]), min(b[3] + pad, img.shape[0])
        return img[y0:y1, x0:x1], x0, y0

    for name in ("SLANeXt_wireless", "SLANet_plus"):
        m = TableStructureRecognition(model_name=name)
        for k, (v, p, b) in jobs.items():
            c, x0, y0 = crop(v, p, b)
            res = m.predict(c, batch_size=1)[0]
            cells = []
            for bb in res["bbox"]:
                q = poly_to_box(bb)
                cells.append([q[0] + x0, q[1] + y0, q[2] + x0, q[3] + y0])
            out[k][name] = {"structure": list(res["structure"]), "cells": cells}
        print("table", name, flush=True)
    m = TableCellsDetection(model_name="RT-DETR-L_wireless_table_cell_det")
    for k, (v, p, b) in jobs.items():
        c, x0, y0 = crop(v, p, b)
        res = m.predict(c, threshold=0.3, batch_size=1)[0]
        out[k]["cells_det"] = [{"box": [float(d["coordinate"][0]) + x0, float(d["coordinate"][1]) + y0,
                                        float(d["coordinate"][2]) + x0, float(d["coordinate"][3]) + y0],
                                "score": round(float(d["score"]), 3)} for d in res["boxes"]]
    print("celldet", flush=True)
    (args.out / "tables_pred.json").write_text(json.dumps(out), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
