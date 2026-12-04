"""Fine-tune VietOCR 0.3.13 and restore the next unconsumed batch from Drive."""
import hashlib
import json
import math
import os
import random
import time
import uuid
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from vietocr_scan_eval import score_predictions
from vietocr_scan_store import checkpoint_path, load_checkpoint, load_latest, save_checkpoint


def _write(path, writer):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.{uuid.uuid4().hex}.part")
    try:
        writer(part)
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def _json(path, obj):
    _write(path, lambda p: p.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False), "utf-8"))


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def image_functions():
    # The 0.3.13 wheel exposes these same functions to its training set and Predictor.
    from vietocr.tool.translate import process_input, resize
    return resize, process_input


def _width_groups(rows, resize, shape):
    from PIL import Image
    by_width = defaultdict(list)
    for index, row in enumerate(rows):
        with Image.open(row["path"]) as im:
            width, _ = resize(*im.size, *shape)
        by_width[width].append(index)
    return list(by_width.values())


def epoch_batches(groups, batch_size, seed, epoch):
    rng = random.Random(f"{seed}/{epoch}")
    batches = []
    for group in groups:
        order = rng.sample(group, len(group))
        batches.extend(order[i:i + batch_size] for i in range(0, len(order), batch_size))
    rng.shuffle(batches)
    return batches


def teacher_forcing(vocab, texts, device):
    ids = [vocab.encode(text) for text in texts]
    pairs = [(torch.tensor(x[:-1]), torch.tensor(x[1:])) for x in ids]
    inputs, targets = (torch.nn.utils.rnn.pad_sequence(seq, batch_first=True, padding_value=vocab.pad)
                       for seq in zip(*pairs))
    # 0.3.13 casts this mask to float. Its Transformer expects additive 0/-inf.
    mask = torch.zeros_like(inputs, dtype=torch.float32).masked_fill(inputs == vocab.pad, -float("inf"))
    return inputs.T.contiguous().to(device), targets.to(device), mask.to(device)


def _step(predictor, rows, process_input, shape, optimizer, scheduler):
    from PIL import Image
    model = predictor.model
    model.train()
    tensors = []
    for row in rows:
        with Image.open(row["path"]) as im:
            tensors.append(process_input(im.convert("RGB"), *shape))
    images = torch.cat(tensors).to(predictor.device)
    inputs, targets, mask = teacher_forcing(predictor.vocab, [r["text"] for r in rows], predictor.device)
    optimizer.zero_grad(set_to_none=True)
    output = model(images, inputs, tgt_key_padding_mask=mask)
    loss = F.cross_entropy(output.reshape(-1, output.size(-1)), targets.flatten(), ignore_index=predictor.vocab.pad)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
    optimizer.step()
    scheduler.step()
    return loss.item()


@torch.inference_mode()
def evaluate(predictor, rows, output: Path, batch_size=16):
    """Greedy predictions and micro-averaged metrics; save raw paired outputs for analysis."""
    from PIL import Image
    predictor.model.eval()
    predictions = []
    for start in range(0, len(rows), batch_size):
        images = []
        for row in rows[start:start + batch_size]:
            with Image.open(row["path"]) as im:
                images.append(im.convert("RGB"))
        predictions.extend(predictor.predict_batch(images))
    scores = score_predictions(rows, predictions)
    records = [{"id": r["id"], "group": r["group"], "ref": r["text"], "hyp": h}
               for r, h in zip(rows, predictions, strict=True)]
    contents = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in records)
    _write(Path(output), lambda p: p.write_text(contents, "utf-8"))
    return scores


def _seed(seed, device):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.device(device).type == "cuda":
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True


def _rng(device):
    name, arr, pos, flag, gaussian = np.random.get_state()
    return {"python": random.getstate(), "numpy": (name, arr.tolist(), pos, flag, gaussian),
            "cpu": torch.get_rng_state(),
            "cuda": torch.cuda.get_rng_state(device) if torch.device(device).type == "cuda" else None}


def _restore_rng(rng, device):
    random.setstate(rng["python"])
    name, arr, pos, flag, gaussian = rng["numpy"]
    np.random.set_state((name, np.array(arr, dtype=np.uint32), pos, flag, gaussian))
    torch.set_rng_state(rng["cpu"])
    if rng["cuda"] is not None and torch.device(device).type == "cuda":
        torch.cuda.set_rng_state(rng["cuda"], device)


def _score_sets(predictor, sets, root, tag, batch_size):
    return {key: evaluate(predictor, rows, root / "predictions" / f"{tag}_{key}.jsonl", batch_size)
            for key, rows in sets.items()}


def _fingerprint(settings, train, sets):
    h = hashlib.sha256(json.dumps(settings, sort_keys=True).encode())
    for key, rows in [("train", train), *sorted(sets.items())]:
        h.update(json.dumps(key).encode())
        for row in rows:
            h.update(json.dumps([row["id"], row["text"], row["group"]], ensure_ascii=False).encode())
    return h.hexdigest()


def _publish_best(root, progress, signature, live_model):
    for role, selected in progress["best"].items():
        if selected is None:
            continue
        pointer = root / "checkpoints" / f"{role}.json"
        export = root / f"{role}.pth"
        if pointer.is_file() and export.is_file():
            try:
                old = json.loads(pointer.read_text("utf-8"))
                if (old["epoch"], old["step"]) == (selected["epoch"], selected["step"]) and old["sha256"] == _sha(export):
                    continue
            except (ValueError, KeyError):
                pass  # Interrupted or outdated export; the committed checkpoint is authoritative.
        source = checkpoint_path(root / "checkpoints", signature, selected["epoch"], selected["step"], "epoch")
        if selected["step"] == progress["global_step"]:
            weights = live_model.state_dict()
        else:
            weights = load_checkpoint(source, signature)["model"]
        _write(export, lambda p: torch.save(weights, p))
        _json(pointer, {**selected, "checkpoint": source.name, "weights": export.name, "sha256": _sha(export)})


def _complete_epoch(progress, epoch, scores, patience):
    scan_cer = scores["scan"]["cer"]
    selected = {"epoch": epoch, "step": progress["global_step"], "cer": scan_cer}
    best = dict(progress["best"])
    improved = best["best_scan"] is None or scan_cer < best["best_scan"]["cer"]
    if improved:
        best["best_scan"] = selected
    baseline = progress["baseline"]
    camera = ("esp_raw", "m4_nafnet_all")
    joint_ok = (baseline["scan"]["cer"] > 0 and scan_cer <= .9 * baseline["scan"]["cer"]
                and all(key in scores and scores[key]["cer"] <= baseline[key]["cer"] + .005 for key in camera))
    if joint_ok and (best["best_joint"] is None or scan_cer < best["best_joint"]["cer"]):
        best["best_joint"] = selected
    stale = 0 if improved else progress["stale"] + 1
    return {**progress, "epochs": [*progress["epochs"], {"epoch": epoch, "scores": scores}],
            "next_epoch": epoch + 1, "next_batch": 0, "best": best, "stale": stale, "stopped": stale >= patience}


def fit(predictor, train_rows, val_rows, run_dir, signature, *, epochs=8, batch_size=16, lr=1e-5,
        seed=42, patience=3, checkpoint_minutes=15, camera_val=None):
    """Resume the latest committed optimizer step. Use one run ID per experiment."""
    if not train_rows or not val_rows:
        raise ValueError("Cần có dòng train và validation đã ghép nhãn.")
    if min(epochs, batch_size, patience) < 1 or not math.isfinite(lr) or lr <= 0:
        raise ValueError("epochs, batch_size, patience và learning rate phải dương.")
    if not math.isfinite(checkpoint_minutes) or checkpoint_minutes < 0:
        raise ValueError("checkpoint_minutes phải hữu hạn và không âm.")
    camera_val = camera_val or {}
    if any(name not in ("esp_raw", "m4_nafnet_all") or not rows for name, rows in camera_val.items()):
        raise ValueError("camera_val cần dùng esp_raw/m4_nafnet_all và có ít nhất một dòng cho mỗi tập.")
    sets = {"scan": val_rows, **camera_val}
    root = Path(run_dir)
    cps = root / "checkpoints"
    resize, process_input = image_functions()
    shape = tuple(predictor.config["dataset"][key] for key in ("image_height", "image_min_width", "image_max_width"))
    groups = _width_groups(train_rows, resize, shape)
    batches_per_epoch = sum(math.ceil(len(g) / batch_size) for g in groups)
    settings = dict(epochs=epochs, batch_size=batch_size, lr=lr, seed=seed, patience=patience, shape=shape,
                    device_type=torch.device(predictor.device).type)
    fingerprint = _fingerprint(settings, train_rows, sets)
    _seed(seed, predictor.device)
    opt = torch.optim.AdamW(predictor.model.parameters(), lr=lr, betas=(0.9, 0.98), eps=1e-9)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs * batches_per_epoch, eta_min=lr / 10)
    state = load_latest(cps, signature)
    if state is None:
        metrics = _score_sets(predictor, sets, root, "baseline", batch_size)
        progress = dict(global_step=0, next_epoch=1, next_batch=0, baseline=metrics, best={"best_scan": None, "best_joint": None},
                        epochs=[], steps=[], stale=0, stopped=False)
    else:
        if state["fingerprint"] != fingerprint:
            raise ValueError("Dữ liệu hoặc cấu hình huấn luyện đã đổi. Chọn RUN_ID mới.")
        predictor.model.load_state_dict(state["model"], strict=True)
        opt.load_state_dict(state["optimizer"])
        schedule.load_state_dict(state["scheduler"])
        _restore_rng(state["rng"], predictor.device)
        progress = state["progress"]
        del state
        print(f"Khôi phục step {progress['global_step']}, epoch {progress['next_epoch']}, batch {progress['next_batch'] + 1}.")

    def checkpoint(epoch, kind):
        state = dict(model=predictor.model.state_dict(), optimizer=opt.state_dict(), scheduler=schedule.state_dict(),
                     rng=_rng(predictor.device), fingerprint=fingerprint, progress=progress, sampler_seed=seed)
        save_checkpoint(cps, state, signature, epoch=epoch, step=progress["global_step"], kind=kind)

    if progress["global_step"] == 0 and not progress["epochs"]:
        if not (cps / "latest.json").exists():
            checkpoint(0, "initial")
    last_save = time.monotonic()
    for epoch in range(progress["next_epoch"], epochs + 1):
        if progress["stopped"]:
            break
        batches = epoch_batches(groups, batch_size, seed, epoch)
        for index in range(progress["next_batch"], len(batches)):
            step = progress["global_step"] + 1
            step_lr = opt.param_groups[0]["lr"]
            batch = [train_rows[i] for i in batches[index]]
            loss = _step(predictor, batch, process_input, shape, opt, schedule)
            progress["steps"].append({"step": step, "epoch": epoch, "batch": index + 1, "loss": loss, "lr": step_lr})
            progress = {**progress, "global_step": step, "next_batch": index + 1}
            if step == 1 or step % 50 == 0:
                print(f"Epoch {epoch}/{epochs} · batch {index + 1}/{len(batches)} · loss {loss:.4f}", flush=True)
            if time.monotonic() - last_save >= checkpoint_minutes * 60:
                checkpoint(epoch, "step")
                last_save = time.monotonic()
        scores = _score_sets(predictor, sets, root, f"epoch_{epoch:03}", batch_size)
        progress = _complete_epoch(progress, epoch, scores, patience)
        checkpoint(epoch, "epoch")
        _publish_best(root, progress, signature, predictor.model)
        _json(root / "metrics.json", progress)
        last_save = time.monotonic()
        print(f"Đã lưu epoch {epoch}, CER validation scan {scores['scan']['cer']:.2%}.", flush=True)
    # Repair interrupted writes between the final checkpoint and its derived files.
    _publish_best(root, progress, signature, predictor.model)
    _json(root / "metrics.json", progress)
    return progress
