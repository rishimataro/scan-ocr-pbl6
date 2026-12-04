"""N7 (Colab): chạy PaddleOCR cho module bảng và lưu kết quả để đo cục bộ.

1. PP-OCRv5 det trên toàn trang đã nắn (mọi biến thể ảnh) → khung dòng chữ (dùng cho bảng và cho N8).
2. Nhận dạng cấu trúc bảng học sâu (SLANet_plus, SLANeXt_wireless) trên vùng bảng theo nhãn → token HTML + khung ô.

  python n7_paddle.py --data /content/n2 --gt gt.json --out /content/n7 --variants esp_raw esp_1a esp_1b_v1 scan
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--gt", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--variants", nargs="+", default=["esp_raw", "esp_1a", "esp_1b_v1", "scan"])
    ap.add_argument("--det-model", default="PP-OCRv5_server_det")
    ap.add_argument("--table-models", nargs="*", default=["SLANet_plus", "SLANeXt_wireless"])
    ap.add_argument("--pages", nargs="*", type=int, help="mặc định: mọi trang có trong pages/<variant>")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    from paddleocr import TableStructureRecognition, TextDetection

    det = TextDetection(model_name=args.det_model)
    lines = {}
    for v in args.variants:
        files = sorted((args.data / "pages" / v).glob("*.png"))
        if args.pages:
            files = [f for f in files if int(f.stem) in args.pages]
        lines[v] = {}
        for f in files:
            img = cv2.imread(str(f))
            res = det.predict(img, batch_size=1)[0]
            lines[v][f.stem] = [{"box": poly_to_box(p), "score": round(float(s), 3)}
                                for p, s in zip(res["dt_polys"], res["dt_scores"])]
        print("det", v, len(lines[v]), "trang", flush=True)
    (args.out / f"det_{args.det_model}.json").write_text(json.dumps(lines), encoding="utf-8")

    gts = json.loads(args.gt.read_text("utf-8"))
    tables = {}
    for name in args.table_models:
        m = TableStructureRecognition(model_name=name)
        tables[name] = {}
        for v in args.variants:
            for gt in gts:
                f = args.data / "pages" / v / f"{gt['page']:06d}.png"
                if not f.exists():
                    continue
                img = cv2.imread(str(f))
                x0, y0, x1, y1 = [int(round(c)) for c in gt["bbox"]]
                pad = 8
                x0, y0 = max(x0 - pad, 0), max(y0 - pad, 0)
                x1, y1 = min(x1 + pad, img.shape[1]), min(y1 + pad, img.shape[0])
                res = m.predict(img[y0:y1, x0:x1], batch_size=1)[0]
                cells = []
                for b in res["bbox"]:
                    bb = poly_to_box(b)
                    cells.append([bb[0] + x0, bb[1] + y0, bb[2] + x0, bb[3] + y0])
                tables[name][f"{v}/{gt['page']:06d}"] = {"structure": list(res["structure"]), "cells": cells,
                                                         "score": float(res.get("structure_score", 0))}
            print("table", name, v, flush=True)
    (args.out / "table_structs.json").write_text(json.dumps(tables), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
