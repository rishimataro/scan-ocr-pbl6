"""Checkpoint publication and recovery for a single active Colab run on Drive."""
import hashlib
import json
import os
import pickle
import re
import shutil
import tempfile
import time
import uuid
import warnings
from pathlib import Path

import torch


_KINDS = {"initial": 0, "step": 1, "epoch": 2}
_RECORD = re.compile(r"s(\d+)-([012])-(initial|step|epoch)-e(\d+)-(\d+)-([a-f0-9]{32})\.commit\.json")
_WRITERS = {}


class _DifferentRun(ValueError):
    pass


def _json_write(path, data):
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temp.open("x", encoding="utf-8") as target:
            json.dump(data, target, ensure_ascii=False)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _identity(root, signature):
    if not isinstance(signature, str) or not signature.strip():
        raise ValueError("Chữ ký cấu hình/dữ liệu trống.")
    root.mkdir(parents=True, exist_ok=True)
    identity = root / "identity.json"
    if not identity.exists():
        _json_write(identity, {"signature": signature})
    if _read_json(identity).get("signature") != signature:
        raise _DifferentRun("Checkpoint dùng cấu hình/dữ liệu khác. Dùng cấu hình cũ hoặc đổi RUN_ID.")


def _claim(root):
    # A new runtime may take over a disconnected session without a stale-lock timeout.
    token = uuid.uuid4().hex
    _json_write(root / "writer.json", {"token": token})
    _WRITERS[root] = token


def _check_writer(root):
    if _read_json(root / "writer.json").get("token") != _WRITERS.get(root):
        raise RuntimeError("Một runtime khác đã tiếp quản run. Dừng phiên này để giữ lịch sử checkpoint.")


def _position(epoch, step, kind):
    if type(epoch) is not int or epoch < 0 or type(step) is not int or step < 0 or kind not in _KINDS:
        raise ValueError("epoch, step phải là số nguyên không âm với loại checkpoint hợp lệ.")


def _marker_key(marker):
    match = _RECORD.fullmatch(marker.name)
    if not match:
        raise ValueError("Tên bản ghi checkpoint không hợp lệ.")
    step, rank, kind, epoch, stamp, token = match.groups()
    if int(rank) != _KINDS[kind]:
        raise ValueError("Loại checkpoint không khớp tên tệp.")
    return int(step), int(rank), int(epoch), int(stamp), token


def _key_or_oldest(marker):
    try:
        return _marker_key(marker)
    except ValueError:
        return (-1, -1, -1, -1, "")


def _verified_path(marker, signature):
    step, rank, epoch, _, _ = _marker_key(marker)
    record = _read_json(marker)
    if not isinstance(record, dict):
        raise ValueError("Bản ghi checkpoint không hợp lệ.")
    if record.get("signature") != signature:
        if isinstance(record.get("signature"), str):
            raise _DifferentRun("Checkpoint thuộc cấu hình/dữ liệu khác.")
        raise ValueError("Bản ghi checkpoint thiếu chữ ký.")
    stem = marker.name.removesuffix(".commit.json")
    path = marker.with_name(stem + ".pt")
    if (record.get("file") != path.name or record.get("step") != step or record.get("epoch") != epoch
            or _KINDS.get(record.get("kind")) != rank):
        raise ValueError("Thông tin epoch/step/tệp không khớp với tên checkpoint.")
    if path.stat().st_size != record.get("size") or _digest(path) != record.get("sha256"):
        raise ValueError("Dung lượng hoặc SHA-256 của checkpoint không khớp.")
    return path


def _read_state(path):
    state = torch.load(path, weights_only=True, map_location="cpu")
    if not isinstance(state, dict):
        raise ValueError("Payload checkpoint phải là dict.")
    return state


def load_checkpoint(path: Path, signature: str) -> dict:
    """Read an exact committed checkpoint without claiming the writer session."""
    marker = Path(path).with_suffix(".commit.json")
    return _read_state(_verified_path(marker, signature))


def _first_valid(markers, signature, read_state):
    for marker in sorted(markers, key=_key_or_oldest, reverse=True):
        try:
            path = _verified_path(marker, signature)
            return _read_state(path) if read_state else path
        except _DifferentRun:
            raise
        except (FileNotFoundError, ValueError, TypeError, EOFError, pickle.UnpicklingError, RuntimeError) as exc:
            warnings.warn(f"Bỏ qua bản ghi lỗi {marker.name}: {exc}", RuntimeWarning)
    raise RuntimeError("Đã có bản ghi hoàn tất nhưng không còn checkpoint hợp lệ để khôi phục.")


def checkpoint_path(checkpoint_dir: Path, signature: str, epoch: int, step: int, kind: str) -> Path:
    """Find the newest valid generation for one logical save, e.g. a best epoch."""
    _position(epoch, step, kind)
    pattern = f"s{step:012d}-{_KINDS[kind]}-{kind}-e{epoch:06d}-*.commit.json"
    markers = list(Path(checkpoint_dir).resolve().glob(pattern))
    if not markers:
        raise FileNotFoundError(f"Không tìm thấy checkpoint epoch {epoch}, step {step}, {kind}.")
    return _first_valid(markers, signature, read_state=False)


def load_latest(checkpoint_dir: Path, signature: str) -> dict | None:
    """Claim a run, then restore its newest valid commit; an empty run returns None."""
    root = Path(checkpoint_dir).resolve()
    _identity(root, signature)
    _claim(root)
    markers = list(root.glob("*.commit.json"))
    if not markers and not (root / "latest.json").exists():
        return None
    state = _first_valid(markers, signature, read_state=True)
    _check_writer(root)
    return state


def save_checkpoint(checkpoint_dir: Path, state: dict, signature: str, epoch: int, step: int, kind: str) -> Path:
    """Publish a verified commit and retain only the two newest timed step checkpoints."""
    _position(epoch, step, kind)
    if not isinstance(state, dict):
        raise TypeError("Trạng thái checkpoint phải là dict.")
    root = Path(checkpoint_dir).resolve()
    _identity(root, signature)
    if root not in _WRITERS:
        if (root / "writer.json").exists():
            raise RuntimeError("Gọi load_latest để khôi phục run trước khi ghi.")
        _claim(root)
    _check_writer(root)
    prefix = f"s{step:012d}-{_KINDS[kind]}-{kind}-e{epoch:06d}"
    path = root / f"{prefix}-{time.time_ns()}-{uuid.uuid4().hex}.pt"
    # Always compare the Drive readback against bytes originally produced on local SSD.
    with tempfile.TemporaryDirectory() as temp:
        local = Path(temp) / "checkpoint.pt"
        torch.save(state, local)
        record = {"file": path.name, "signature": signature, "kind": kind, "epoch": epoch,
                  "step": step, "size": local.stat().st_size, "sha256": _digest(local)}
        with local.open("rb") as source, path.open("xb") as target:
            shutil.copyfileobj(source, target, length=4 * 1024 * 1024)
            target.flush()
            os.fsync(target.fileno())
    if path.stat().st_size != record["size"] or _digest(path) != record["sha256"]:
        raise OSError("Checkpoint trên Drive không khớp với bản local. Chưa công bố.")
    _read_state(path)
    _check_writer(root)
    _json_write(path.with_suffix(".commit.json"), record)
    _json_write(root / "latest.json", record)
    if kind == "step":
        step_markers = sorted(
            root.glob("*-1-step-*.commit.json"),
            key=_marker_key,
            reverse=True,
        )
        for stale in step_markers[2:]:
            stem = stale.name.removesuffix(".commit.json")
            stale.unlink(missing_ok=True)
            stale.with_name(stem + ".pt").unlink(missing_ok=True)
    return path
