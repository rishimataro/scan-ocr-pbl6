"""N7 (Colab): phát hiện ô bảng bằng RT-DETR (PaddleOCR TableCellsDetection) trên vùng bảng theo nhãn.

Dùng để ghép với cấu trúc SLANeXt (khung ô của SLANeXt sai lệch nặng), giống PP-StructureV3.

  python n7_celldet.py --data /content/n2 --gt gt.json --out /content/n7 --variants esp_raw esp_1a esp_1b_v1 scan
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--gt", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--variants", nargs="+", default=["esp_raw", "esp_1a", "esp_1b_v1", "scan"])
    ap.add_argument("--models", nargs="+", default=["RT-DETR-L_wireless_table_cell_det", "RT-DETR-L_wired_table_cell_det"])
    ap.add_argument("--threshold", type=float, default=0.3)
    args = ap.parse_args()
    from paddleocr import TableCellsDetection
    gts = json.loads(args.gt.read_text("utf-8"))
    out = {}
    for name in args.models:
        m = TableCellsDetection(model_name=name)
        out[name] = {}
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
                res = m.predict(img[y0:y1, x0:x1], threshold=args.threshold, batch_size=1)[0]
                out[name][f"{v}/{gt['page']:06d}"] = [
                    {"box": [float(b["coordinate"][0]) + x0, float(b["coordinate"][1]) + y0,
                             float(b["coordinate"][2]) + x0, float(b["coordinate"][3]) + y0],
                     "score": round(float(b["score"]), 3)} for b in res["boxes"]]
            print(name, v, flush=True)
    (args.out / "cell_det.json").write_text(json.dumps(out), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
