"""Khâu 3 (bảng): nhận dạng cấu trúc bảng không kẻ dòng bằng luật + OCR từng ô bằng VietOCR.

Phù hợp các kiểu bảng trong tài liệu: danh sách nhiều cột không kẻ, cột tô nền xám, hàng sọc xen kẽ,
ô nền xám ngăn bởi khe trắng, tiêu đề chữ trắng trên nền tối.

1. Bản đồ "mực" không phụ thuộc nền: black-hat (chữ tối trên nền sáng/xám) và top-hat trong vùng nền tối
   (chữ trắng ở thanh tiêu đề), ngưỡng theo độ nhiễu cục bộ. Không nhị phân hóa ảnh trực tiếp vì nền sọc/xám.
2. Cột: khe dọc không có mực chạy suốt chiều cao bảng.
3. Dòng chữ trong từng cột: chiếu ngang. Khoảng cách giữa các dòng gom cả bảng; nếu phân bố hai mode
   (giãn dòng nhỏ / giãn đoạn lớn) thì tách khối tại khoảng lớn, nếu đều thì mỗi dòng là một khối.
4. Hàng: gom đỉnh các khối của mọi cột theo y. Ô cột đầu rỗng được gộp vào ô phía trên (rowspan).
5. OCR: cắt từng dòng trong ô (đảo màu nếu nền tối), nhận dạng theo lô bằng VietOCR, nối bằng dấu cách.
"""
from __future__ import annotations

import html
from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Table:
    col_bounds: list
    row_bounds: list
    cells: list = field(default_factory=list)  # {r, c, rowspan, colspan, bbox, lines: [[x0,y0,x1,y1]], dark, text}

    @property
    def n_rows(self):
        return len(self.row_bounds) - 1

    def to_html(self):
        out = ["<table>"]
        for r in range(self.n_rows):
            out.append("<tr>")
            for c in sorted((c for c in self.cells if c["r"] == r), key=lambda c: c["c"]):
                span = f' rowspan="{c["rowspan"]}"' if c["rowspan"] > 1 else ""
                out.append(f"<td{span}>{html.escape(c.get('text', ''))}</td>")
            out.append("</tr>")
        out.append("</table>")
        return "".join(out)


def ink_map(gray: np.ndarray, valid: np.ndarray | None = None, k: int = 15, z: float = 4.0):
    """Trả về (ink 0/1, dark 0/1). dark: vùng nền tối (thanh tiêu đề) nơi chữ sáng hơn nền."""
    g = gray.astype(np.float32)
    ker = cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))
    bg = cv2.morphologyEx(g, cv2.MORPH_CLOSE, ker)          # nền khi chữ tối
    bg_d = cv2.morphologyEx(g, cv2.MORPH_OPEN, ker)         # nền khi chữ sáng
    bh, th = bg - g, g - bg_d
    level = cv2.blur(bg, (61, 61))
    ref = np.percentile(level[valid > 0] if valid is not None else level, 95)
    # nền tối thật sự (thanh tiêu đề): trung vị cục bộ thấp — chữ chiếm < 50% diện tích nên trung vị ≈ nền
    med = cv2.medianBlur(gray.astype(np.uint8), 41).astype(np.float32)
    dark = (med < 0.5 * ref).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((9, 25), np.uint8))
    resp = np.where(dark > 0, th, bh)
    noise = 1.4826 * np.median(np.abs(resp - np.median(resp))) + 1e-3
    ink = (resp > max(z * noise, 0.06 * ref)).astype(np.uint8)
    if valid is not None:
        ink &= valid
    # bỏ chấm nhiễu và nét dài mảnh (đường kẻ, mép vùng tô nền) — không phải chữ
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, 8)
    keep = np.zeros(n, np.uint8)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < 4:
            continue
        if (w > 120 and h <= 4) or (h > 60 and w <= 4):
            continue
        keep[i] = 1
    return keep[lab], dark


def runs(mask_1d: np.ndarray):
    """Các đoạn liên tiếp giá trị True: list (start, end) với end không bao gồm."""
    m = np.concatenate([[0], mask_1d.astype(np.int8), [0]])
    d = np.diff(m)
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def word_boxes(ink: np.ndarray, line_h: float):
    """Gộp chữ cái thành khối từ (giãn ngang ~0,5 dòng, dọc ~0,3 dòng); bỏ chấm nhiễu nhỏ."""
    kx, ky = max(3, int(0.5 * line_h)) | 1, max(3, int(0.3 * line_h)) | 1
    d = cv2.dilate(ink, np.ones((ky, kx), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(d, 8)
    out = []
    for x, y, w, h, a in st[1:]:
        if h < 0.5 * line_h and w < 1.2 * line_h:   # mảnh nhỏ lẻ: nhiễu, mép vùng tô nền
            continue
        out.append((x + kx // 2, y + ky // 2, x + w - kx // 2, y + h - ky // 2))
    return out


def find_columns(ink: np.ndarray, line_h: float):
    """Ranh giới cột = khe dọc không khối từ nào phủ, rộng ≥ 0,5 chiều cao dòng."""
    boxes = word_boxes(ink, line_h)
    cover = np.zeros(ink.shape[1], np.int32)
    for x0, _, x1, _ in boxes:
        cover[x0:x1] += 1
    empty = cover == 0
    min_gap = max(6, int(0.5 * line_h))
    occupied = runs(~empty)
    if not occupied:
        return [0, ink.shape[1]]
    x_first, x_last = occupied[0][0], occupied[-1][1]
    seps = [(a + b) / 2 for a, b in runs(empty) if b - a >= min_gap and a > x_first and b < x_last]
    return [0] + seps + [ink.shape[1]]


def text_lines(ink_col: np.ndarray, line_h: float):
    """Dòng chữ trong một dải cột: [(y0, y1, x0, x1)] theo tọa độ dải.
    Dấu tiếng Việt chồng tầng làm các dòng gần như dính nhau, nên dải cao hơn ~1,5 dòng được cắt tại các cực tiểu
    sâu nhất của hình chiếu ngang, cách nhau khoảng một bước dòng."""
    prof = ink_col.sum(1).astype(np.float32)
    rr = runs(prof > 0)
    merged = []  # nối mảnh dấu tách rời thân chữ
    for a, b in rr:
        if merged and a - merged[-1][1] < 0.4 * line_h and (
                (b - a) < 0.35 * line_h or (merged[-1][1] - merged[-1][0]) < 0.35 * line_h):
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    singles = [b - a for a, b in merged if 0.6 * line_h <= b - a <= 1.5 * line_h]
    h1 = float(np.median(singles)) if singles else line_h
    sm = np.convolve(prof, np.ones(3) / 3, mode="same")
    pieces = []
    for a, b in merged:
        H = b - a
        k = int(round(H / (1.25 * h1))) if H > 1.5 * h1 else 1
        if k <= 1:
            pieces.append((a, b)); continue
        cuts, seg = [], sm[a:b].copy()
        lo = int(0.6 * h1)
        seg[:lo] = np.inf; seg[-lo:] = np.inf
        for _ in range(k - 1):
            i = int(np.argmin(seg))
            if not np.isfinite(seg[i]):
                break
            cuts.append(a + i)
            seg[max(i - lo, 0):i + lo] = np.inf
        edges = [a] + sorted(cuts) + [b]
        pieces += list(zip(edges, edges[1:]))
    out = []
    for a, b in pieces:
        if b - a < 0.3 * line_h:
            continue
        xs = np.where(ink_col[a:b].sum(0) > 0)[0]
        if len(xs) == 0 or ink_col[a:b].sum() < 2.5 * line_h:
            continue
        out.append((int(a), int(b), int(xs[0]), int(xs[-1] + 1)))
    return out


def remove_rules(ink: np.ndarray, line_h: float):
    """Xóa nét dạng đường kẻ mảnh (dọc dài > 1,5 dòng, ngang dài > 3 dòng): vách ngăn ô, mép vùng tô nền.
    Chỉ xóa phần mảnh (≤ 0,25 dòng) để không xóa nhầm dòng chữ bị nhòe dính thành vệt trên ảnh ESP32."""
    out = ink.copy()
    for ker, thin_axis in [(np.ones((int(1.5 * line_h), 1), np.uint8), 2), (np.ones((1, int(3 * line_h)), np.uint8), 3)]:
        cand = cv2.morphologyEx(ink, cv2.MORPH_OPEN, ker)
        n, lab, st, _ = cv2.connectedComponentsWithStats(cand, 8)
        thin = np.zeros(n, np.uint8)
        thin[1:] = st[1:, thin_axis] <= max(3, 0.25 * line_h)
        out[thin[lab] > 0] = 0
    return out


def estimate_line_height(ink: np.ndarray):
    n, _, st, _ = cv2.connectedComponentsWithStats(ink, 8)
    hs = st[1:, 3][(st[1:, 4] > 15) & (st[1:, 3] > 5) & (st[1:, 3] < 60)]
    return float(np.percentile(hs, 75)) if len(hs) else 15.0


def block_threshold(gaps):
    """Ngưỡng tách khối theo khoảng cách dòng; None nếu khoảng cách đều (mỗi dòng một hàng)."""
    g = np.sort(np.asarray(gaps, float))
    if len(g) < 3 or g[int(0.9 * (len(g) - 1))] < 1.8 * max(g[int(0.1 * (len(g) - 1))], 1.0):
        return None
    lg = np.log(np.maximum(g, 1.0))
    best, thr = -1, None
    for i in range(1, len(lg)):          # Otsu 1 chiều trên log khoảng cách
        a, b = lg[:i], lg[i:]
        v = len(a) * len(b) * (a.mean() - b.mean()) ** 2
        if v > best:
            best, thr = v, (g[i - 1] + g[i]) / 2
    return thr


def dark_mask(gray: np.ndarray, valid: np.ndarray | None = None):
    """Vùng nền tối (thanh tiêu đề chữ trắng): trung vị cục bộ < 50% mức nền trắng."""
    g = gray.astype(np.uint8)
    bg = cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    level = cv2.blur(bg, (61, 61))
    ref = np.percentile(level[valid > 0] if valid is not None else level, 95)
    dark = (cv2.medianBlur(g, 41) < 0.5 * ref).astype(np.uint8)
    return cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((9, 25), np.uint8))


def columns_from_boxes(boxes, width, lh):
    """Cột từ độ phủ ngang của các khung dòng (detector): khe không khung nào phủ, rộng ≥ 0,5 dòng."""
    cover = np.zeros(width, np.int32)
    for b in boxes:
        cover[max(int(b[0]), 0):min(int(np.ceil(b[2])), width)] += 1
    empty = cover == 0
    occ = runs(~empty)
    if not occ:
        return [0, width]
    seps = [(a + b) / 2 for a, b in runs(empty) if b - a >= max(6, 0.5 * lh) and a > occ[0][0] and b < occ[-1][1]]
    return [0] + seps + [width]


def recognize_structure(img_bgr: np.ndarray, bbox, valid: np.ndarray | None = None, line_boxes=None) -> Table:
    """line_boxes: khung dòng chữ (tọa độ trang) từ detector; None → dùng bản đồ mực (dự phòng)."""
    x0, y0, x1, y1 = [int(round(v)) for v in bbox]
    crop = img_bgr[y0:y1, x0:x1]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    vcrop = valid[y0:y1, x0:x1] if valid is not None else None
    H, W = gray.shape
    if line_boxes is not None:
        dark = dark_mask(gray, vcrop)
        bs = []
        for b in line_boxes:
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                bs.append([max(b[0] - x0, 0), max(b[1] - y0, 0), min(b[2] - x0, W), min(b[3] - y0, H)])
        if not bs:
            return Table([x0, x1], [y0, y1])
        lh = float(np.median([b[3] - b[1] for b in bs]))
        xs = columns_from_boxes(bs, W, lh)
        cols = [[] for _ in range(len(xs) - 1)]
        for b in bs:
            c = int(np.searchsorted(xs, (b[0] + b[2]) / 2, side="right") - 1)
            cols[min(max(c, 0), len(cols) - 1)].append((int(b[1]), int(b[3]), int(b[0]), int(b[2])))
        cols = [sorted(ls) for ls in cols]
    else:
        ink, dark = ink_map(gray, vcrop)
        lh = estimate_line_height(ink)
        ink = remove_rules(ink, lh)
        xs = find_columns(ink, lh)
        cols = []
        for c in range(len(xs) - 1):
            a, b = int(xs[c]), int(xs[c + 1])
            cols.append([(ya, yb, a + xa, a + xb) for ya, yb, xa, xb in text_lines(ink[:, a:b], lh)])
    return build_table(cols, xs, lh, dark, (x0, y0), H)


def build_table(cols, xs, lh, dark, origin, height) -> Table:
    """cols: mỗi cột một list dòng (y0, y1, x0, x1) theo tọa độ khung bảng."""
    x0, y0 = origin
    # bỏ cột rỗng (khe nhiễu bị tách thành nhiều đoạn) bằng cách gộp vào cột kế bên
    keep = [i for i, ls in enumerate(cols) if ls]
    if keep and len(keep) < len(cols):
        xs = [0] + [(xs[keep[j] + 1] + xs[keep[j + 1]]) / 2 for j in range(len(keep) - 1)] + [xs[-1]]
        cols = [cols[i] for i in keep]
    gaps = [l2[0] - l1[1] for ls in cols for l1, l2 in zip(ls, ls[1:])]
    thr = block_threshold(gaps)
    blocks = []  # (đỉnh khối, cột)
    for c, ls in enumerate(cols):
        for i, l in enumerate(ls):
            if i == 0 or thr is None or l[0] - ls[i - 1][1] > thr:
                blocks.append((l[0], c))
    blocks.sort()
    # gom đỉnh khối theo y; một hàng mới cần ≥ 2 cột cùng bắt đầu khối (khi bảng có ≥ 2 cột)
    clusters = []
    for y, c in blocks:
        if clusters and y - clusters[-1]["y"][0] < 0.8 * lh:
            clusters[-1]["y"].append(y); clusters[-1]["c"].add(c)
        else:
            clusters.append({"y": [y], "c": {c}})
    need = 2 if len(cols) >= 2 else 1
    rows = [min(k["y"]) for k in clusters if len(k["c"]) >= need]
    if clusters and (not rows or rows[0] > min(clusters[0]["y"])):
        rows = [min(clusters[0]["y"])] + rows   # hàng đầu luôn giữ
    if not rows:
        return Table([x0 + xs[0], x0 + xs[-1]], [y0, y0 + height])
    rb = [0] + [r - 0.25 * lh for r in rows[1:]] + [height]
    grid = {}
    for c, ls in enumerate(cols):
        for l in ls:
            yc = (l[0] + l[1]) / 2
            r = int(np.searchsorted(rb, yc, side="right") - 1)
            r = min(max(r, 0), len(rb) - 2)
            grid.setdefault((r, c), []).append(l)
    n_rows, n_cols = len(rb) - 1, len(xs) - 1
    # rowspan ở cột đầu: ô rỗng gộp vào ô có nội dung phía trên
    owner = {}
    for r in range(n_rows):
        if (r, 0) not in grid and r > 0 and any((r, c) in grid for c in range(1, n_cols)):
            owner[r] = owner.get(r - 1, r - 1)
    t = Table([x0 + v for v in xs], [y0 + v for v in rb])
    for r in range(n_rows):
        for c in range(n_cols):
            if c == 0 and r in owner:
                continue
            rs = 1
            if c == 0:
                while r + rs < n_rows and owner.get(r + rs) == r:
                    rs += 1
            lines = []
            for rr in range(r, r + rs):
                lines += grid.get((rr, c), [])
            lines.sort(key=lambda l: (l[0], l[2]))
            boxes = [[x0 + l[2], y0 + l[0], x0 + l[3], y0 + l[1]] for l in lines]
            is_dark = [bool(dark[l[0]:l[1], l[2]:l[3]].mean() > 0.5) if l[1] > l[0] and l[3] > l[2] else False
                       for l in lines]
            t.cells.append({"r": r, "c": c, "rowspan": rs, "colspan": 1,
                            "bbox": [x0 + xs[c], y0 + rb[r], x0 + xs[c + 1], y0 + rb[r + rs]],
                            "lines": boxes, "dark": is_dark})
    return t


def crop_line(img, box, invert=False):
    """Cắt dòng với lề như khi tạo dữ liệu train (0,2h dọc, 0,25h ngang) để khớp phân bố của VietOCR fine-tune."""
    x0, y0, x1, y1 = box
    h = max(y1 - y0, 8)
    py, px = 0.2 * h, 0.25 * h
    H, W = img.shape[:2]
    c = img[int(max(y0 - py, 0)):int(min(y1 + py, H)), int(max(x0 - px, 0)):int(min(x1 + px, W))]
    return 255 - c if invert else c


def ocr_table(table: Table, img_bgr: np.ndarray, predictor, bs: int = 32):
    from PIL import Image
    jobs = []
    for ci, cell in enumerate(table.cells):
        for li, (box, dk) in enumerate(zip(cell["lines"], cell["dark"])):
            crop = crop_line(img_bgr, box, dk)
            if crop.size and crop.shape[0] >= 4 and crop.shape[1] >= 4:   # bỏ khung suy biến (ô cao/rộng ~0)
                jobs.append((ci, li, crop))
    texts = {}
    for i in range(0, len(jobs), bs):
        part = jobs[i:i + bs]
        imgs = [Image.fromarray(cv2.cvtColor(j[2], cv2.COLOR_BGR2RGB)) for j in part]
        for (ci, li, _), t in zip(part, predictor.predict_batch(imgs)):
            texts[(ci, li)] = t
    for ci, cell in enumerate(table.cells):
        cell["text"] = " ".join(texts.get((ci, li), "") for li in range(len(cell["lines"]))).split()
        cell["text"] = " ".join(cell["text"])
    return table
