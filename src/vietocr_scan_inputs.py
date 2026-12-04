"""Pinned Hugging Face inputs and reproducible VietOCR base model snapshots."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path


DATASET_ID = "iAmHieu2012/vietnamese-ocr-dataset-aggregated"
DATASET_REVISION = "2a70c7443c1c71e09d02e91e58758f70ffa8d9e1"
DATASET_ROWS = 3516
WHEEL_SHA256 = "07b3777e5176b0d733cb056b68bd817371605f4b3514795fbf91ad4e181b8ccf"
WEIGHTS_URL = "https://vocr.vn/data/vietocr/vgg_transformer.pth"


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{uuid.uuid4().hex}.part")
    try:
        with Path(source).open("rb") as incoming, tmp.open("xb") as outgoing:
            shutil.copyfileobj(incoming, outgoing, 4 * 1024 * 1024)
            outgoing.flush()
            os.fsync(outgoing.fileno())
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def ensure_snapshot(root: Path) -> Path:
    """Download exactly the four immutable Parquet shards and verify the commit LFS hashes."""
    from huggingface_hub import HfApi, hf_hub_download
    import pyarrow.parquet as pq

    root = Path(root) / "raw" / DATASET_REVISION
    manifest_path = root / "snapshot.json"
    expected_names = [f"data/train-0000{i}-of-00004.parquet" for i in range(4)]
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text("utf-8"))
        if (manifest.get("revision") == DATASET_REVISION
                and [entry.get("name") for entry in manifest.get("files", [])] == expected_names):
            files = [root / name for name in expected_names]
            if all(path.is_file() and _sha(path) == entry["sha256"]
                   for path, entry in zip(files, manifest["files"], strict=True)):
                rows = sum(pq.ParquetFile(p).metadata.num_rows for p in files)
                if rows == DATASET_ROWS:
                    return root

    root.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    entries = api.list_repo_tree(DATASET_ID, repo_type="dataset", revision=DATASET_REVISION,
                                 path_in_repo="data", recursive=False, expand=True)
    files = [item for item in entries if item.path.startswith("data/train-") and item.path.endswith(".parquet")]
    files.sort(key=lambda item: item.path)
    if len(files) != 4 or [Path(item.path).name for item in files] != [
            f"train-0000{i}-of-00004.parquet" for i in range(4)]:
        raise RuntimeError("Cấu trúc dataset trên Hugging Face khác revision đã ghim.")

    records = []
    total_rows = 0
    for item in files:
        expected_hash = getattr(getattr(item, "lfs", None), "sha256", None)
        if expected_hash is None:
            oid = getattr(getattr(item, "lfs", None), "oid", "")
            expected_hash = oid.split(":", 1)[-1] if oid else None
        if not expected_hash or not item.size:
            raise RuntimeError(f"Thiếu SHA-256 hoặc kích thước Git LFS cho {item.path}.")
        local = hf_hub_download(repo_id=DATASET_ID, repo_type="dataset",
                                revision=DATASET_REVISION, filename=item.path)
        actual = _sha(local)
        if actual != expected_hash or Path(local).stat().st_size != item.size:
            raise OSError(f"Checksum hoặc kích thước không khớp với {item.path}.")
        target = root / item.path
        if not target.exists() or _sha(target) != actual:
            _atomic_copy(local, target)
        parquet = pq.ParquetFile(target)
        if set(parquet.schema.names) < {"image", "label"}:
            raise ValueError(f"Thiếu cột image/label trong {item.path}.")
        rows = parquet.metadata.num_rows
        total_rows += rows
        records.append({"name": target.relative_to(root).as_posix(), "sha256": actual,
                        "size": target.stat().st_size, "rows": rows})
    if total_rows != DATASET_ROWS:
        raise ValueError(f"Dataset có {total_rows:,} hàng, mong đợi {DATASET_ROWS:,}.")
    manifest = {"dataset": DATASET_ID, "revision": DATASET_REVISION, "rows": total_rows, "files": records}
    tmp = manifest_path.with_name(f".{manifest_path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, manifest_path)
    return root


def ensure_base_model(root: Path, weights_path: Path | None = None,
                      config_path: Path | None = None) -> tuple[dict, Path, str]:
    """Copy supplied weights or fetch official VietOCR pretrained weights and archive config/hash."""
    import yaml
    from vietocr.tool.config import Cfg

    root = Path(root) / "base_models"
    supplied_weights = Path(weights_path).expanduser() if weights_path else None
    if supplied_weights:
        if not supplied_weights.is_file():
            raise FileNotFoundError(f"Không tìm thấy checkpoint ban đầu: {supplied_weights}")
        weights_id = _sha(supplied_weights)[:16]
    else:
        weights_id = "official"
    config_id = _sha(config_path)[:16] if config_path else "vgg-transformer"
    root = root / f"vgg_transformer-{weights_id}-{config_id}"
    root.mkdir(parents=True, exist_ok=True)
    chosen_weights = root / "vgg_transformer.pth"
    provenance = root / "model.json"

    if (not weights_path and not config_path and provenance.is_file()
            and (root / "config.yml").is_file() and chosen_weights.is_file()):
        record = json.loads(provenance.read_text("utf-8"))
        if record.get("architecture") != "vgg_transformer":
            raise ValueError("Mô hình lưu trên Drive không phải vgg_transformer.")
        if (_sha(root / "config.yml") != record.get("config_sha256")
                or _sha(chosen_weights) != record.get("weights_sha256")
                or chosen_weights.stat().st_size != record.get("weights_size")):
            raise OSError("Checkpoint hoặc config gốc trên Drive không khớp checksum đã lưu.")
        config = Cfg.load_config_from_file(str(root / "config.yml"))
        return dict(config), chosen_weights, record["weights_sha256"]

    if supplied_weights:
        target = root / "vgg_transformer.pth"
        if supplied_weights.resolve() != target.resolve() and (
                not target.exists() or _sha(target) != _sha(supplied_weights)):
            _atomic_copy(supplied_weights, target)
        chosen_weights = target
        if config_path:
            config = Cfg.load_config_from_file(str(config_path))
            config_source = str(Path(config_path).resolve())
        elif (root / "config.yml").is_file():
            config = Cfg.load_config_from_file(str(root / "config.yml"))
            config_source = "previously archived config.yml"
        else:
            config = Cfg.load_config_from_name("vgg_transformer")
            config_source = "vietocr==0.3.13 default config"
    else:
        config = Cfg.load_config_from_name("vgg_transformer")
        config_source = "vietocr==0.3.13 vgg_transformer"
        target = root / "vgg_transformer.pth"
        if not target.is_file():
            import requests

            temp = target.with_name(f".{target.name}.{uuid.uuid4().hex}.part")
            try:
                with requests.get(WEIGHTS_URL, stream=True, timeout=(30, 180)) as response:
                    response.raise_for_status()
                    with temp.open("xb") as handle:
                        for block in response.iter_content(4 * 1024 * 1024):
                            if block:
                                handle.write(block)
                        handle.flush()
                        os.fsync(handle.fileno())
                if temp.stat().st_size < 1_000_000:
                    raise OSError("Tệp trọng số VietOCR tải về nhỏ bất thường.")
                os.replace(temp, target)
            finally:
                temp.unlink(missing_ok=True)
        chosen_weights = target

    config = dict(config)
    config["device"] = "cpu"
    config["weights"] = str(chosen_weights)
    config.setdefault("cnn", {})["pretrained"] = False
    config.setdefault("predictor", {})["beamsearch"] = False
    serializable = yaml.safe_dump(config, allow_unicode=True, sort_keys=False)
    archive_config = root / "config.yml"
    temporary = archive_config.with_name(f".{archive_config.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(serializable, encoding="utf-8")
    os.replace(temporary, archive_config)
    record = {"architecture": "vgg_transformer", "config_source": config_source,
              "config_sha256": _sha(archive_config), "weights_sha256": _sha(chosen_weights),
              "weights_size": chosen_weights.stat().st_size, "wheel_sha256": WHEEL_SHA256}
    part = provenance.with_name(f".{provenance.name}.{uuid.uuid4().hex}.tmp")
    part.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(part, provenance)
    return config, chosen_weights, record["weights_sha256"]
