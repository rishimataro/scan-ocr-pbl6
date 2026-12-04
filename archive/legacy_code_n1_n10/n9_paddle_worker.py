"""N9: tiến trình phụ chạy các model PaddleOCR trên CPU (môi trường .venv-paddle, tách khỏi torch/VietOCR).

Giao tiếp JSON theo dòng qua stdin/stdout, model nạp một lần:
  {"op": "orient", "path": ...}                                  → {"angle": 0|90|180|270}
  {"op": "analyze", "lay": ảnh cho layout+bảng, "det": ảnh cho detector dòng}
      → {"layout": [{label, score, box}], "lines": [box], "tables": {"x0_y0_x1_y1": {SLANeXt_wireless, SLANet_plus, cells_det}},
         "sec": {layout, det, table}}
Mọi log của Paddle đi ra stderr; stdout chỉ chứa phản hồi JSON.
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")


def poly_to_box(p):
    import numpy as np
    p = np.asarray(p, float).reshape(-1, 2)
    return [round(float(p[:, 0].min()), 1), round(float(p[:, 1].min()), 1),
            round(float(p[:, 0].max()), 1), round(float(p[:, 1].max()), 1)]


def main():
    out = sys.stdout
    sys.stdout = sys.stderr   # chặn mọi print của thư viện khỏi kênh giao tiếp
    import cv2
    from paddleocr import (DocImgOrientationClassification, LayoutDetection, TableCellsDetection,
                           TableStructureRecognition, TextDetection)
    m = {
        "ori": DocImgOrientationClassification(model_name="PP-LCNet_x1_0_doc_ori"),
        "layout": LayoutDetection(model_name="PP-DocLayout_plus-L"),
        "det": TextDetection(model_name="PP-OCRv5_server_det"),
        "SLANeXt_wireless": TableStructureRecognition(model_name="SLANeXt_wireless"),
        "SLANet_plus": TableStructureRecognition(model_name="SLANet_plus"),
        "cells": TableCellsDetection(model_name="RT-DETR-L_wireless_table_cell_det"),
    }
    out.write(json.dumps({"ready": True}) + "\n")
    out.flush()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if req["op"] == "orient":
                # nhãn = góc ảnh bị xoay theo chiều kim đồng hồ. Chỉ nhận khi ảnh sau khi sửa được phân loại là "0":
                # trên ảnh ESP32 tối, model đôi khi báo 180 cho cả ảnh gốc lẫn ảnh đã lật (trang 38)
                img = cv2.imread(req["path"])
                r = m["ori"].predict(img, batch_size=1)[0]
                angle = int(r["label_names"][0])
                if angle:
                    fix = {90: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_CLOCKWISE}[angle]
                    r2 = m["ori"].predict(cv2.rotate(img, fix), batch_size=1)[0]
                    if r2["label_names"][0] != "0":
                        angle = 0
                resp = {"angle": angle, "score": round(float(r["scores"][0]), 3)}
            elif req["op"] == "polys":
                r = m["det"].predict(cv2.imread(req["path"]), batch_size=1)[0]
                resp = {"polys": [[[float(x), float(y)] for x, y in p] for p in r["dt_polys"]]}
            elif req["op"] == "analyze":
                sec = {}
                lay = cv2.imread(req["lay"])
                t = time.time()
                r = m["layout"].predict(lay, batch_size=1, threshold=0.3, layout_nms=True)[0]
                layout = [{"label": b["label"], "score": round(float(b["score"]), 3),
                           "box": [round(float(c), 1) for c in b["coordinate"]]} for b in r["boxes"]]
                sec["layout"] = round(time.time() - t, 2)
                t = time.time()
                r = m["det"].predict(cv2.imread(req["det"]), batch_size=1)[0]
                lines = [poly_to_box(p) for p in r["dt_polys"]]
                sec["det"] = round(time.time() - t, 2)
                t = time.time()
                tables = {}
                for reg in layout:
                    if reg["label"] != "table":
                        continue
                    b = [int(round(c)) for c in reg["box"]]
                    x0, y0 = max(b[0] - 8, 0), max(b[1] - 8, 0)
                    x1, y1 = min(b[2] + 8, lay.shape[1]), min(b[3] + 8, lay.shape[0])
                    crop = lay[y0:y1, x0:x1]
                    e = {}
                    for name in ("SLANeXt_wireless", "SLANet_plus"):
                        s = m[name].predict(crop, batch_size=1)[0]
                        cells = []
                        for bb in s["bbox"]:
                            q = poly_to_box(bb)
                            cells.append([q[0] + x0, q[1] + y0, q[2] + x0, q[3] + y0])
                        e[name] = {"structure": list(s["structure"]), "cells": cells}
                    c = m["cells"].predict(crop, threshold=0.3, batch_size=1)[0]
                    e["cells_det"] = [{"box": [float(d["coordinate"][0]) + x0, float(d["coordinate"][1]) + y0,
                                               float(d["coordinate"][2]) + x0, float(d["coordinate"][3]) + y0],
                                       "score": round(float(d["score"]), 3)} for d in c["boxes"]]
                    tables["_".join(map(str, b))] = e
                sec["table"] = round(time.time() - t, 2)
                resp = {"layout": layout, "lines": lines, "tables": tables, "sec": sec}
            else:
                resp = {"error": f"unknown op {req['op']}"}
        except Exception as ex:  # noqa: BLE001
            resp = {"error": repr(ex)}
        out.write(json.dumps(resp) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
