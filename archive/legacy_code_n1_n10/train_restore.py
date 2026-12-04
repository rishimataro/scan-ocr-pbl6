"""Train khâu 1b (NAFNet nhỏ) trên cặp patch ESP32 → scan của N2. Chạy trên Colab GPU.

  python train_restore.py --data /content/n2 --out /content/drive/MyDrive/PBL6/checkpoints/restore_v1 \
      --iters 20000 [--ocr-loss 0.05 --vietocr-weights .../vgg_transformer.pth]

Dữ liệu: <data>/patches/{train,val}/{esp,scan}/*.png (giải nén n2_patches.zip).
Đầu ra: last.pt, best.pt (theo PSNR val), log.jsonl, config.json.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from restore_model import NAFNet, psnr, ssim  # noqa: E402


def load_split(root: Path):
    names = sorted(os.listdir(root / "esp"))
    esp = np.stack([cv2.imread(str(root / "esp" / n))[..., ::-1] for n in names])
    scan = np.stack([cv2.imread(str(root / "scan" / n))[..., ::-1] for n in names])
    return esp, scan, names


class OCRFeatureLoss(nn.Module):
    """L1 trên feature 3 khối đầu của CNN VGG19-bn trong VietOCR (đóng băng): giữ nét chữ/dấu."""

    def __init__(self, weights_path: str):
        super().__init__()
        import torchvision
        feats = torchvision.models.vgg19_bn().features[:27]
        sd = torch.load(weights_path, map_location="cpu", weights_only=True)
        sub = {k[len("cnn.model.features."):]: v for k, v in sd.items() if k.startswith("cnn.model.features.")}
        sub = {k: v for k, v in sub.items() if int(k.split(".")[0]) < 27}
        missing = feats.load_state_dict(sub, strict=False)
        assert not missing.missing_keys, missing.missing_keys
        self.f = feats.eval()
        for p in self.f.parameters():
            p.requires_grad_(False)

    def forward(self, x, y):
        loss, a, b = 0.0, x, y
        for i, layer in enumerate(self.f):
            a, b = layer(a), layer(b)
            if i in (5, 12, 25):  # relu1_2, relu2_2, relu3_4
                loss = loss + F.l1_loss(a, b)
        return loss


def batch(esp, scan, bs, crop, rng):
    n, H, W, _ = esp.shape
    idx = rng.integers(0, n, bs)
    ys, xs = rng.integers(0, H - crop + 1, bs), rng.integers(0, W - crop + 1, bs)
    a = np.stack([esp[i, y:y + crop, x:x + crop] for i, y, x in zip(idx, ys, xs)])
    b = np.stack([scan[i, y:y + crop, x:x + crop] for i, y, x in zip(idx, ys, xs)])
    if rng.random() < 0.5:
        a, b = a[:, :, ::-1], b[:, :, ::-1]
    if rng.random() < 0.5:
        a, b = a[:, ::-1], b[:, ::-1]
    a = torch.from_numpy(np.ascontiguousarray(a)).permute(0, 3, 1, 2).float() / 255
    b = torch.from_numpy(np.ascontiguousarray(b)).permute(0, 3, 1, 2).float() / 255
    # nhiễu nhẹ điều kiện chụp ở đầu vào: độ sáng/gamma
    g = torch.exp(torch.empty(bs, 1, 1, 1).uniform_(-0.15, 0.15))
    k = torch.empty(bs, 1, 1, 1).uniform_(0.85, 1.15)
    a = (a.clamp(1e-4, 1) ** g * k).clamp(0, 1)
    return a, b


@torch.no_grad()
def evaluate(model, esp, scan, device, bs=16):
    model.eval()
    ps, ss, ps_in, ss_in = [], [], [], []
    for i in range(0, len(esp), bs):
        a = torch.from_numpy(esp[i:i + bs]).permute(0, 3, 1, 2).float().div(255).to(device)
        b = torch.from_numpy(scan[i:i + bs]).permute(0, 3, 1, 2).float().div(255).to(device)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device.startswith("cuda")):
            y = model(a)
        y = y.float().clamp(0, 1)
        for j in range(len(a)):
            ps.append(psnr(y[j:j + 1], b[j:j + 1]).item()); ss.append(ssim(y[j:j + 1], b[j:j + 1]).item())
            ps_in.append(psnr(a[j:j + 1], b[j:j + 1]).item()); ss_in.append(ssim(a[j:j + 1], b[j:j + 1]).item())
    model.train()
    return {"psnr": float(np.mean(ps)), "ssim": float(np.mean(ss)),
            "psnr_input": float(np.mean(ps_in)), "ssim_input": float(np.mean(ss_in))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--iters", type=int, default=20000)
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--crop", type=int, default=192)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--width", type=int, default=32)
    ap.add_argument("--ssim-w", type=float, default=0.2)
    ap.add_argument("--ocr-loss", type=float, default=0.0)
    ap.add_argument("--vietocr-weights", default="")
    ap.add_argument("--eval-every", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(args.seed); rng = np.random.default_rng(args.seed); random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.backends.cudnn.benchmark = True

    tr_e, tr_s, _ = load_split(args.data / "patches" / "train")
    va_e, va_s, _ = load_split(args.data / "patches" / "val")
    print(f"train {len(tr_e)} val {len(va_e)} patches", flush=True)

    model = NAFNet(width=args.width).to(device)
    nparam = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4, betas=(0.9, 0.9))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda it: min(1, (it + 1) / 500) * 0.5 * (1 + math.cos(math.pi * min(it, args.iters) / args.iters)))
    ocr = OCRFeatureLoss(args.vietocr_weights).to(device) if args.ocr_loss > 0 else None
    start, best = 0, -1.0
    if args.resume and (args.out / "last.pt").exists():
        ck = torch.load(args.out / "last.pt", map_location=device, weights_only=False)
        model.load_state_dict(ck["model"]); opt.load_state_dict(ck["opt"]); sched.load_state_dict(ck["sched"])
        start, best = ck["iter"], ck.get("best", -1.0)
    cfg = {**{k: str(v) for k, v in vars(args).items()}, "params": nparam, "device": device}
    (args.out / "config.json").write_text(json.dumps(cfg, indent=1))
    print(f"NAFNet width={args.width} params={nparam/1e6:.2f}M device={device}", flush=True)
    log = open(args.out / "log.jsonl", "a")
    t0, run = time.time(), {"l1": 0.0, "ssim": 0.0, "ocr": 0.0, "n": 0}
    model.train()
    for it in range(start, args.iters):
        a, b = batch(tr_e, tr_s, args.bs, args.crop, rng)
        a, b = a.to(device, non_blocking=True), b.to(device, non_blocking=True)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
            y = model(a)
        y = y.float()
        l1 = F.l1_loss(y, b)
        ls = 1 - ssim(y.clamp(0, 1), b)
        loss = l1 + args.ssim_w * ls
        lo = torch.zeros((), device=device)
        if ocr is not None:
            lo = ocr(y.clamp(0, 1), b)
            loss = loss + args.ocr_loss * lo
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 0.5)
        opt.step(); sched.step()
        run["l1"] += l1.item(); run["ssim"] += ls.item(); run["ocr"] += lo.item(); run["n"] += 1
        if (it + 1) % args.eval_every == 0 or it + 1 == args.iters:
            ev = evaluate(model, va_e, va_s, device)
            rec = {"iter": it + 1, "lr": sched.get_last_lr()[0], "sec": round(time.time() - t0, 1),
                   **{f"train_{k}": round(v / run["n"], 5) for k, v in run.items() if k != "n"},
                   **{f"val_{k}": round(v, 4) for k, v in ev.items()}}
            log.write(json.dumps(rec) + "\n"); log.flush()
            print(json.dumps(rec), flush=True)
            run = {"l1": 0.0, "ssim": 0.0, "ocr": 0.0, "n": 0}
            ck = {"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                  "iter": it + 1, "best": best, "width": args.width}
            if ev["psnr"] > best:
                best = ck["best"] = ev["psnr"]
                torch.save({"model": model.state_dict(), "width": args.width, "iter": it + 1, "val": ev},
                           args.out / "best.pt")
            torch.save(ck, args.out / "last.pt")
    print("done best val psnr", best, flush=True)


if __name__ == "__main__":
    main()
