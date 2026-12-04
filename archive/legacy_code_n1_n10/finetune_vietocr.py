"""N5: fine-tune VietOCR vgg_transformer trên crop dòng có nhãn tự động (N2), ảnh vào từ khâu 1 đã chọn.

  python finetune_vietocr.py --data /content/n2 --out .../checkpoints/vietocr_ft_mix \
      --weights /content/vgg_transformer.pth --train esp_1b_v1:2 esp_raw scan --val esp_1b_v1 --iters 3000

--train nhận danh sách biến thể (thư mục crops/<v>, nhãn labels/train_<v>.txt), hậu tố ":k" lặp mẫu k lần.
Chọn checkpoint theo CER val (đã chuẩn hóa vị trí dấu). best.pth tương thích vietocr Predictor (cfg["weights"]).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
from rapidfuzz.distance import Levenshtein

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n2_eval import normalize_tone  # noqa: E402

H, MIN_W, MAX_W = 32, 32, 512


def target_width(w, h):
    nw = math.ceil(H * w / h / 10) * 10
    return int(min(max(nw, MIN_W), MAX_W))


def augment(img, rng):
    """Biến đổi nhẹ mô phỏng sai khác chụp/căn: lệch khung, nghiêng, mờ, nhiễu, sáng tối, nén JPEG."""
    h, w = img.shape[:2]
    if rng.random() < 0.7:  # lệch khung crop ±10% chiều cao mỗi cạnh
        d = (rng.uniform(-0.1, 0.1, 4) * h).astype(int)
        img = cv2.copyMakeBorder(img, max(-d[0], 0), max(-d[1], 0), max(-d[2], 0), max(-d[3], 0),
                                 cv2.BORDER_REPLICATE)
        hh, ww = img.shape[:2]
        img = img[max(d[0], 0):hh - max(d[1], 0), max(d[2], 0):ww - max(d[3], 0)]
        h, w = img.shape[:2]
    if rng.random() < 0.3:
        M = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-1.5, 1.5), 1.0)
        img = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
    if rng.random() < 0.3:
        f = rng.uniform(0.5, 0.9)
        small = cv2.resize(img, (max(int(w * f), 4), max(int(h * f), 4)), interpolation=cv2.INTER_AREA)
        img = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    if rng.random() < 0.3:
        img = cv2.GaussianBlur(img, (0, 0), rng.uniform(0.3, 1.0))
    img = img.astype(np.float32)
    if rng.random() < 0.5:
        img = (img - 128) * rng.uniform(0.7, 1.3) + 128 + rng.uniform(-30, 30)
    if rng.random() < 0.3:
        img = img + rng.normal(0, rng.uniform(2, 10), img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if rng.random() < 0.3:
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(30, 90))])
        img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    return img


def to_tensor(img_bgr, w):
    img = cv2.resize(img_bgr, (w, H), interpolation=cv2.INTER_LANCZOS4 if img_bgr.shape[1] > w else cv2.INTER_CUBIC)
    return torch.from_numpy(np.ascontiguousarray(img[..., ::-1].transpose(2, 0, 1))).float() / 255


def collate(samples, vocab, mlm=True):
    """Giống vietocr.loader.dataloader.Collator: tgt_input dạng (T, B), che ngẫu nhiên 5% ký tự."""
    imgs = torch.stack([s[0] for s in samples])
    labels = [s[1] for s in samples]
    L = max(len(l) for l in labels)
    tgt = np.zeros((len(labels), L), np.int64)
    pad = np.ones((len(labels), L), bool)
    for i, l in enumerate(labels):
        tgt[i, :len(l)] = l
        pad[i, :len(l) - 1] = False
    tgt_in = tgt.T.copy()
    tgt_out = np.roll(tgt_in, -1, 0).T.copy()
    tgt_out[:, -1] = 0
    if mlm:
        m = (np.random.random(tgt_in.shape) < 0.05) & (tgt_in > 3)
        tgt_in[m] = vocab.mask_token
    return imgs, torch.from_numpy(tgt_in), torch.from_numpy(tgt_out), torch.from_numpy(pad)


def read_split(data: Path, split: str, variant: str, vocab):
    rows, skipped = [], 0
    for ln in (data / "labels" / f"{split}_{variant}.txt").read_text("utf-8").splitlines():
        if not ln:
            continue
        p, text = ln.split("\t", 1)
        if any(c not in vocab.c2i for c in text):
            skipped += 1
            continue
        img = cv2.imread(str(data / p))
        rows.append((img, text, p))
    return rows, skipped


def set_train(model, train_bn=False):
    """model.train() nhưng giữ BatchNorm của CNN ở chế độ eval (thống kê pretrained), trừ khi train_bn."""
    model.train()
    if not train_bn:
        for m in model.cnn.modules():
            if isinstance(m, torch.nn.modules.batchnorm._BatchNorm):
                m.eval()


@torch.no_grad()
def evaluate(model, vocab, rows, device, bs=64, train_bn=False):
    from vietocr.tool.translate import translate
    model.eval()
    groups = defaultdict(list)
    for i, (img, _, _) in enumerate(rows):
        groups[target_width(img.shape[1], img.shape[0])].append(i)
    hyps = [None] * len(rows)
    for w, idx in groups.items():
        for k in range(0, len(idx), bs):
            part = idx[k:k + bs]
            x = torch.stack([to_tensor(rows[i][0], w) for i in part]).to(device)
            s, _ = translate(x, model)
            for i, t in zip(part, vocab.batch_decode(s.tolist())):
                hyps[i] = t
    e = n = 0
    for (_, ref, _), hyp in zip(rows, hyps):
        r, h = normalize_tone(ref), normalize_tone(hyp)
        e += Levenshtein.distance(r, h); n += max(len(r), 1)
    set_train(model, train_bn)
    return e / n, hyps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--weights", required=True, help="vgg_transformer.pth pretrained")
    ap.add_argument("--train", nargs="+", default=["esp_1b_v1"])
    ap.add_argument("--val", default="esp_1b_v1")
    ap.add_argument("--iters", type=int, default=3000)
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--max-lr", type=float, default=1e-4)
    ap.add_argument("--eval-every", type=int, default=250)
    ap.add_argument("--no-aug", action="store_true")
    ap.add_argument("--freeze-cnn", action="store_true")
    ap.add_argument("--train-bn", action="store_true", help="cập nhật thống kê BatchNorm (mặc định giữ nguyên)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--val-limit", type=int, help="chỉ dùng N dòng val (chạy thử)")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    from vietocr.optim.labelsmoothingloss import LabelSmoothingLoss
    from vietocr.tool.config import Cfg
    from vietocr.tool.translate import build_model
    cfg = Cfg.load_config_from_name("vgg_transformer")
    cfg["cnn"]["pretrained"] = False
    cfg["device"] = device
    model, vocab = build_model(cfg)
    model.load_state_dict(torch.load(args.weights, map_location=device, weights_only=True))
    if args.freeze_cnn:
        for p in model.cnn.parameters():
            p.requires_grad_(False)

    train = []
    for spec in args.train:
        v, _, k = spec.partition(":")
        rows, sk = read_split(args.data, "train", v, vocab)
        train += rows * int(k or 1)
        print(f"train {v} x{k or 1}: {len(rows)} dòng (bỏ {sk} dòng có ký tự ngoài vocab)", flush=True)
    val, sk = read_split(args.data, "val", args.val, vocab)
    if args.val_limit:
        val = val[:args.val_limit]
    print(f"val {args.val}: {len(val)} dòng; tổng mẫu train {len(train)}", flush=True)
    enc = [vocab.encode(t) for _, t, _ in train]
    width_of = [target_width(img.shape[1], img.shape[0]) for img, _, _ in train]
    buckets = defaultdict(list)
    for i, w in enumerate(width_of):
        buckets[w].append(i)
    bkeys = list(buckets)
    bprob = np.array([len(buckets[k]) for k in bkeys], float); bprob /= bprob.sum()

    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=args.max_lr, betas=(0.9, 0.98), eps=1e-9, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.max_lr, total_steps=args.iters, pct_start=0.1)
    crit = LabelSmoothingLoss(len(vocab), padding_idx=vocab.pad, smoothing=0.1)

    base_cer, _ = evaluate(model, vocab, val, device)
    best = base_cer
    torch.save(model.state_dict(), args.out / "best.pth")
    cfg_out = {**{k: str(v) for k, v in vars(args).items()}, "device": device, "n_train": len(train),
               "n_val": len(val), "val_cer_pretrained": round(base_cer, 4)}
    (args.out / "config.json").write_text(json.dumps(cfg_out, indent=1, ensure_ascii=False), encoding="utf-8")
    log = open(args.out / "log.jsonl", "a", encoding="utf-8")
    print(f"val CER pretrained {base_cer:.4f}", flush=True)
    t0, run, nrun = time.time(), 0.0, 0
    set_train(model, args.train_bn)
    for it in range(args.iters):
        w = bkeys[rng.choice(len(bkeys), p=bprob)]
        pool = buckets[w]
        idx = rng.choice(pool, size=min(args.bs, len(pool)), replace=False)
        samples = []
        for i in idx:
            img = train[i][0] if args.no_aug else augment(train[i][0], rng)
            samples.append((to_tensor(img, w), enc[i]))
        img, tin, tout, pad = collate(samples, vocab)
        img, tin, tout, pad = img.to(device), tin.to(device), tout.to(device), pad.to(device)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
            out = model(img, tin, tgt_key_padding_mask=pad)
        loss = crit(out.float().view(-1, out.size(2)), tout.view(-1))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step(); sched.step()
        run += loss.item(); nrun += 1
        if (it + 1) % args.eval_every == 0 or it + 1 == args.iters:
            cer, _ = evaluate(model, vocab, val, device, train_bn=args.train_bn)
            rec = {"iter": it + 1, "lr": round(sched.get_last_lr()[0], 7), "loss": round(run / nrun, 4),
                   "val_cer": round(cer, 4), "sec": round(time.time() - t0, 1)}
            run, nrun = 0.0, 0
            if cer < best:
                best = cer
                torch.save(model.state_dict(), args.out / "best.pth")
                rec["best"] = True
            log.write(json.dumps(rec) + "\n"); log.flush()
            print(json.dumps(rec), flush=True)
    model.load_state_dict(torch.load(args.out / "best.pth", map_location=device, weights_only=True))
    _, hyps = evaluate(model, vocab, val, device)
    (args.out / "val_pred.jsonl").write_text("\n".join(
        json.dumps({"path": p, "ref": t, "hyp": h}, ensure_ascii=False) for (_, t, p), h in zip(val, hyps)) + "\n",
        encoding="utf-8")
    print(f"done: val CER pretrained {base_cer:.4f} -> best {best:.4f}", flush=True)


if __name__ == "__main__":
    main()
