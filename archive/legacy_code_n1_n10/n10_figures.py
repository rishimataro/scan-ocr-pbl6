"""N10: hình và biểu đồ cho báo cáo → work/n10/figures/*.png.

Số liệu lấy từ các báo cáo JSON của N5, N8, N9 và phân tích lỗi N10 (không gõ tay), trừ bảng N5 đã chốt.

  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n10_figures.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/n10/figures"
DEMO_SHOT = (Path.home() / ".claude/projects/C--Users-hoang-OneDrive-Documents-TLMonHoc-PBL6"
             / "7e5dffd9-b33e-4774-9a47-2483e3e8b8ae/tool-results/mcp-Claude_Browser-blob-1794334033792-04c9kr.jpg")
# bảng màu tham chiếu (chế độ sáng): xanh, cam, xanh ngọc, vàng, hồng, lục, tím
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6"]
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#ffffff"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
                     "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.dpi": 200})


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight")
    plt.close(fig)
    print("saved", name)


def fmt(v):
    return f"{v:.1f}".replace(".", ",")


def fig_ocr_ablation():
    """N5: CER dòng (317 dòng test) theo ảnh vào × recognizer."""
    inputs = ["ESP32 gốc", "1a cổ điển", "1b NAFNet", "Scan (cận trên)"]
    pre = [21.0, 19.8, 12.3, 2.75]
    ft = [3.26, 3.59, 3.62, 0.47]
    x = np.arange(len(inputs))
    w = 0.36
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    for k, (vals, lab) in enumerate([(pre, "VietOCR pretrained"), (ft, "VietOCR fine-tune (ft_mix)")]):
        bars = ax.bar(x + (k - 0.5) * (w + 0.02), vals, w, color=C[k], label=lab)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.4, (fmt(v) if v >= 10 else f"{v:.2f}".replace(".", ",")) + "%", ha="center", va="bottom", fontsize=9, color=INK)
    ax.set_xticks(x, inputs)
    ax.set_ylabel("CER dòng (%)")
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, loc="upper right")
    ax.set_ylim(0, 24)
    save(fig, "fig_ocr_ablation.png")


def fig_e2e():
    """N8/N9: CER văn bản đầu-cuối theo cấu hình."""
    n8 = json.loads((ROOT / "work/n8/report.json").read_text("utf-8"))
    n9 = json.loads((ROOT / "work/n9/report.json").read_text("utf-8"))
    rows = [("Ảnh gốc (N8)", n8["raw"]["mean"]["cer_doc"], 0), ("1a (N8)", n8["1a"]["mean"]["cer_doc"], 0),
            ("1b (N8)", n8["1b"]["mean"]["cer_doc"], 0), ("1a + 1b (N8)", n8["1a+1b"]["mean"]["cer_doc"], 0),
            ("Demo CPU 1a (N9, ảnh thô)", n9["1a"]["mean"]["cer_doc"], 1),
            ("Demo CPU 1a + 1b (N9, ảnh thô)", n9["1a+1b"]["mean"]["cer_doc"], 1),
            ("Scan, cận trên (N8)", n8["scan"]["mean"]["cer_doc"], 2)]
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    y = np.arange(len(rows))[::-1]
    colors = [C[0], C[1], "#a8a7a2"]
    for yy, (lab, v, g) in zip(y, rows):
        ax.barh(yy, v * 100, 0.62, color=colors[g])
        ax.text(v * 100 + 0.1, yy, fmt(v * 100) + "%", va="center", fontsize=9, color=INK)
    ax.set_yticks(y, [r[0] for r in rows])
    ax.set_xlabel("CER văn bản theo thứ tự đọc (%), 10 trang test")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 7.5)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=C[0], label="Model chạy trên Colab, trang nắn chuẩn N1"),
                       Patch(color=C[1], label="Demo CPU, tự nắn trang từ ảnh thô"),
                       Patch(color="#a8a7a2", label="Ảnh scan (tham chiếu)")],
              frameon=False, loc="upper center", bbox_to_anchor=(0.35, -0.2), ncol=2, fontsize=8.5)
    save(fig, "fig_e2e.png")


def fig_time():
    """N9: thời gian từng khâu trên CPU."""
    n9 = json.loads((ROOT / "work/n9/report.json").read_text("utf-8"))
    stages = [("Hướng + nắn + chỉnh nghiêng", ["orient+rectify"]), ("1a", ["1a"]), ("1b NAFNet", ["1b"]),
              ("Layout", ["paddle_layout"]), ("Detector dòng", ["paddle_det"]), ("Model bảng", ["paddle_table"]),
              ("VietOCR + dựng trang + xuất", ["ocr+assemble", "export"])]
    cfgs = [("1a", "Cấu hình 1a"), ("1a+1b", "Cấu hình 1a + 1b")]
    fig, ax = plt.subplots(figsize=(7.6, 2.6))
    for yy, (cfg, lab) in zip([1, 0], cfgs):
        sec = n9[cfg]["mean"]["sec_mean"]
        left = 0
        for k, (name, keys) in enumerate(stages):
            v = sum(sec.get(key, 0) for key in keys)
            if v <= 0:
                continue
            ax.barh(yy, v, 0.55, left=left, color=C[k], edgecolor=SURF, linewidth=2, label=name if yy == 1 or k == 2 else None)
            if v >= 6:
                ax.text(left + v / 2, yy, fmt(v), ha="center", va="center", fontsize=8.5, color="white")
            left += v
        ax.text(left + 1, yy, f"{fmt(left)} giây", va="center", fontsize=9, color=INK)
    ax.set_yticks([1, 0], [c[1] for c in cfgs])
    ax.set_xlabel("Giây mỗi trang (CPU 16 luồng, trung bình 10 trang test)")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 100)
    h, lab = ax.get_legend_handles_labels()
    order = sorted(range(len(lab)), key=lambda i: [s[0] for s in stages].index(lab[i]))
    ax.legend([h[i] for i in order], [lab[i] for i in order], frameon=False, ncol=4, fontsize=8.2,
              loc="upper center", bbox_to_anchor=(0.5, -0.32))
    save(fig, "fig_time.png")


def fig_errors():
    """N10: lỗi theo loại vùng (demo 1a + 1b)."""
    ea = json.loads((ROOT / "work/n10/error_analysis_1a+1b.json").read_text("utf-8"))
    rows = [(k, v) for k, v in ea["by_category"].items()]
    rows.sort(key=lambda kv: kv[1]["share_of_errors"])
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    y = np.arange(len(rows))
    ax.barh(y, [v["share_of_errors"] * 100 for _, v in rows], 0.6, color=C[0])
    for yy, (k, v) in zip(y, rows):
        n = f"{v['chars']:,}".replace(",", ".")
        cer = f"CER {fmt(v['cer'] * 100)}% trên {n} ký tự" if v["cer"] is not None else "chèn thừa"
        ax.text(v["share_of_errors"] * 100 + 0.8, yy, f"{fmt(v['share_of_errors'] * 100)}% lỗi · {cer}", va="center",
                fontsize=8.5, color=INK)
    ax.set_yticks(y, [k for k, _ in rows])
    ax.set_xlabel("Tỷ lệ trong tổng số lỗi ký tự (%)")
    ax.set_xlim(0, 85)
    ax.grid(axis="y", visible=False)
    save(fig, "fig_errors.png")


def fig_inputs():
    """Cùng một đoạn trang 7 trên 4 loại ảnh."""
    y0, y1, x0, x1 = 360, 520, 190, 760
    ims = []
    for name, lab in [("esp_raw", "ESP32 gốc (đã nắn)"), ("esp_1a", "1a cổ điển"), ("esp_1b_v1_cpu", "1b NAFNet"),
                      ("scan", "Scan (tham chiếu)")]:
        im = cv2.cvtColor(cv2.imread(str(ROOT / "work/n2_data/pages" / name / "000007.png")), cv2.COLOR_BGR2RGB)
        ims.append((im[y0:y1, x0:x1], lab))
    fig, axs = plt.subplots(2, 2, figsize=(9, 3.4))
    for ax, (im, lab) in zip(axs.ravel(), ims):
        ax.imshow(im)
        ax.set_title(lab, fontsize=10, color=INK, loc="left")
        ax.axis("off")
    fig.tight_layout()
    save(fig, "fig_inputs.png")


def fig_deskew():
    """N9: khung dòng của detector trước và sau chỉnh nghiêng theo dòng chữ (trang 32)."""
    before = ROOT / "work/n9/check_lines.jpg"
    r = json.loads((ROOT / "work/n9/1a+1b/000032/result.json").read_text("utf-8"))
    img = cv2.imread(str(ROOT / "work/n9/1a+1b/000032/page_raw.png"))
    for b in r["blocks"]:
        if b["kind"] in ("figure", "table"):
            continue
        for bx, _ in b["lines"]:
            x0, y0, x1, y1 = map(int, bx)
            cv2.rectangle(img, (x0, y0), (x1, y1), (0, 0, 255), 1)
    # cùng vùng đoạn "38." như ảnh trước: tìm theo khối chữ đầu tiên dưới tiêu đề mục
    txt = [b for b in r["blocks"] if b["kind"] == "text"]
    by = int(txt[0]["box"][1]) - 20 if txt else 340
    after = img[by:by + 360, 100:1000]
    fig, axs = plt.subplots(1, 2, figsize=(10, 2.4))
    for ax, im, lab in [(axs[0], cv2.imread(str(before)), "Trước: nắn theo tứ giác trang, mỗi khung phủ 2 dòng"),
                        (axs[1], after, "Sau: chỉnh nghiêng theo dòng chữ, mỗi khung 1 dòng")]:
        ax.imshow(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
        ax.set_title(lab, fontsize=9.5, color=INK, loc="left")
        ax.axis("off")
    fig.tight_layout()
    save(fig, "fig_deskew.png")


def fig_layout():
    """N9: vùng layout + thứ tự đọc trên trang 25 (demo 1a + 1b)."""
    r = json.loads((ROOT / "work/n9/1a+1b/000025/result.json").read_text("utf-8"))
    img = cv2.cvtColor(cv2.imread(str(ROOT / "work/n9/1a+1b/000025/page_1a.png")), cv2.COLOR_BGR2RGB)
    col = {"title": C[6], "text": C[0], "caption": C[1], "furniture": "#a8a7a2", "table": C[5], "figure": C[2]}
    fig, ax = plt.subplots(figsize=(4.4, 6))
    ax.imshow(img)
    for k, b in enumerate(r["blocks"]):
        x0, y0, x1, y1 = b["box"]
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, lw=1.6, ec=col.get(b["kind"], C[0])))
        ax.text(x0 + 4, y0 + 4, str(k + 1), fontsize=8, color="white", va="top",
                bbox=dict(boxstyle="round,pad=0.15", fc=col.get(b["kind"], C[0]), ec="none"))
    from matplotlib.patches import Patch
    names = {"title": "tiêu đề", "text": "đoạn văn", "caption": "chú thích", "furniture": "header/footer", "figure": "hình"}
    kinds = [k for k in names if any(b["kind"] == k for b in r["blocks"])]
    ax.legend(handles=[Patch(fc="none", ec=col[k], lw=1.6, label=names[k]) for k in kinds], loc="upper center",
              bbox_to_anchor=(0.5, -0.01), ncol=3, frameon=False, fontsize=8)
    ax.axis("off")
    save(fig, "fig_layout.png")


def fig_pipeline():
    """Sơ đồ pipeline."""
    steps = [("Ảnh JPEG\nESP32-CAM", "#f1f0ec"), ("0. Hướng trang,\ntìm + nắn trang,\nchỉnh nghiêng", "#e8f0fb"),
             ("1. Nâng ảnh\n1a cổ điển\n(+1b NAFNet)", "#e8f0fb"), ("2. Layout\nPP-DocLayout\n+ XY-cut\n(thứ tự đọc)", "#e8f0fb"),
             ("3. Theo vùng:\ndòng → VietOCR\nbảng → SLANeXt\nhình → cắt ảnh", "#e8f0fb"),
             ("4. DOCX\n+ HTML", "#f1f0ec")]
    fig, ax = plt.subplots(figsize=(7.4, 1.6))
    ax.set_xlim(0, 6 * 1.7)
    ax.set_ylim(0, 1.6)
    ax.axis("off")
    for k, (t, fc) in enumerate(steps):
        x = k * 1.7
        ax.add_patch(FancyBboxPatch((x + 0.05, 0.15), 1.4, 1.3, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    fc=fc, ec="#c9c8c2", lw=1))
        ax.text(x + 0.75, 0.8, t, ha="center", va="center", fontsize=7.3, color=INK)
        if k < len(steps) - 1:
            ax.annotate("", xy=(x + 1.68, 0.8), xytext=(x + 1.47, 0.8),
                        arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.2))
    save(fig, "fig_pipeline.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig_pipeline()
    fig_inputs()
    fig_ocr_ablation()
    fig_e2e()
    fig_time()
    fig_errors()
    fig_deskew()
    fig_layout()
    # ảnh chụp giao diện demo N9 (chụp trong phiên làm N9); chỉ chép khi còn tệp gốc
    if DEMO_SHOT.exists():
        shutil.copy(DEMO_SHOT, OUT / "fig_demo_ui.jpg")
        print("saved fig_demo_ui.jpg")


if __name__ == "__main__":
    main()
