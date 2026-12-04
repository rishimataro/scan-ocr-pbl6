"""Read-only inventories of the legacy N2 and paired DocLayNet folders.

No source images, labels or split assignments are changed. File hashes identify
bytes; the optional bounded image decode adds RGBA pixel hashes and 64-bit DCT
pHashes, which are similarity candidates rather than proof of common provenance.
"""
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from dataset_contracts import artifact_path, artifact_record, validate_manifest


VARIANTS = ("scan", "esp_raw", "esp_1a")
SPLITS = ("train", "val", "test")
N2_REPORTED_SOURCE = "reported:P17878411dab3c0b918424157e400ddf99c.pdf"
MAX_IMAGE_PIXELS = 25_000_000


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _text_fingerprint(text):
    normalized = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    return _sha(normalized)


def _phash(image):
    import numpy as np
    from PIL import Image

    values = np.asarray(image.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=float)
    positions = np.arange(32)
    basis = np.cos(np.pi * np.outer(np.arange(8), 2 * positions + 1) / 64)
    frequencies = (basis @ values @ basis.T).ravel()
    median = np.median(frequencies[1:])
    bits = frequencies > median
    bits[0] = False
    return f"{sum(int(bit) << (63 - index) for index, bit in enumerate(bits)):016x}"


def _image_record(path, root, fingerprint):
    record = artifact_record(path, root)
    if not fingerprint:
        return record
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(path) as image:
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                raise ValueError(f"Image exceeds bounded decode limit: {record['path']}")
            if image.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
                raise ValueError(f"Unsupported image channels: {record['path']}")
            image.load()
            pixels = image.convert("RGBA")
            digest = hashlib.sha256(f"RGBA:{width}:{height}:".encode() + pixels.tobytes()).hexdigest()
            return {**record, "width": width, "height": height,
                    "pixel_sha256": digest, "phash": _phash(image)}
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise ValueError(f"Cannot decode image: {record['path']}") from error


def _base(dataset_id, exposure):
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise ValueError("dataset_id must be nonempty")
    return {"schema_version": "1.0.0", "dataset_id": dataset_id,
            "dataset_version": "legacy-inventory-v1", "data_kind": "legacy",
            "purpose": "inventory", "training_exposure": exposure,
            "samples": [], "duplicate_edges": []}


def _finish(manifest, root, fingerprint):
    indexes = {key: {} for key in ("sha256", "pixel_sha256")}
    edges = []
    for sample in manifest["samples"]:
        for field, index in indexes.items():
            digest = sample["image"].get(field)
            if digest and digest in index:
                edges.append({"a": index[digest], "b": sample["sample_id"],
                              "kind": "raw_sha256" if field == "sha256" else field,
                              "status": "confirmed"})
            elif digest:
                index[digest] = sample["sample_id"]
    count = len(manifest["samples"])
    result = {**manifest, "duplicate_edges": edges, "fingerprint_coverage": {
        "sample_count": count, "raw_sha256": count,
        "pixel_sha256": count if fingerprint else 0,
        "phash": count if fingerprint else 0,
        "text": sum("text_fingerprint" in s for s in manifest["samples"]),
        "image_decode_enabled": fingerprint, "pixel_mode": "RGBA",
        "phash_algorithm": "32x32 grayscale DCT, 8x8 coefficients, DC excluded",
        "max_image_pixels": MAX_IMAGE_PIXELS,
        "text_scope": "normalized line equality only; not document-level minhash",
    }}
    validate_manifest(result, root)
    return result


def _n2_metadata(root):
    path = artifact_path(root, {"path": "lines.jsonl"})
    rows = {}
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            ident = record.get("id")
            if not isinstance(ident, str) or not re.fullmatch(r"\d{6}_\d+", ident):
                raise ValueError(f"Invalid logical line ID at lines.jsonl:{number}")
            if ident in rows:
                raise ValueError(f"Duplicate logical line ID: {ident}")
            if record.get("split") not in SPLITS or type(record.get("page")) is not int:
                raise ValueError(f"Invalid logical line metadata: {ident}")
            text = record.get("text")
            if not isinstance(text, str) or not text.strip() or text != unicodedata.normalize("NFC", text):
                raise ValueError(f"Invalid or non-NFC line text: {ident}")
            if record["page"] != int(ident.split("_")[0]):
                raise ValueError(f"Logical line page mismatch: {ident}")
            rows[ident] = record
    if not rows:
        raise ValueError("N2 inventory contains no logical lines")
    return rows


def _n2_labels(root, rows):
    labels = []
    seen = set()
    for split in SPLITS:
        for variant in VARIANTS:
            path = artifact_path(root, {"path": f"labels/{split}_{variant}.txt"})
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if not line:
                    continue
                if "\t" not in line:
                    raise ValueError(f"Malformed label at {path.name}:{number}")
                relative, text = line.split("\t", 1)
                image = artifact_path(root, {"path": relative})
                ident = image.stem
                expected = f"crops/{variant}/{ident}.png"
                if relative != expected or ident not in rows:
                    raise ValueError(f"Unexpected N2 crop path: {relative}")
                key = (ident, variant)
                if key in seen:
                    raise ValueError(f"Duplicate crop ID: {ident}/{variant}")
                if rows[ident]["split"] != split or rows[ident]["text"] != text:
                    raise ValueError(f"Split or label differs from logical line: {ident}")
                seen.add(key)
                labels.append((ident, variant, split, text, image))
    if len(seen) != len(rows) * len(VARIANTS):
        raise ValueError("N2 logical lines must have exactly three labeled variants")
    return labels


def inventory_n2(dataset_root, dataset_id="n2-legacy", fingerprint_images=False):
    """Inventory nine original TSV labels and their lines.jsonl linkage.

    All pages conservatively retain the common source PDF reported in paths.py;
    this attribution is unverified and cannot establish independent evaluation.
    """
    root = Path(dataset_root).resolve(strict=True)
    rows = _n2_metadata(root)
    manifest = _base(dataset_id, "exposed")
    samples = []
    for ident, variant, split, text, image in _n2_labels(root, rows):
        page = f"n2:page:{rows[ident]['page']:06d}"
        samples.append({
            "sample_id": f"n2:{variant}:{ident}", "source_doc_id": N2_REPORTED_SOURCE,
            "source_verified": False,
            "source_evidence": "src/paths.py SOURCE_PDF default; attribution not verified against original PDF",
            "group_id": page, "page_id": page, "split": split,
            "task": "line_recognition", "image": _image_record(image, root, fingerprint_images),
            "reference": None,
            "annotation": {"kind": "pseudo", "status": "unreviewed", "label_sha256": _sha(text)},
            "rights": {"status": "unknown", "evidence": None},
            "text_fingerprint": _text_fingerprint(text),
            "strata": {"variant": variant, "logical_line_id": ident},
        })
    source_paths = ["lines.jsonl", *(f"labels/{split}_{variant}.txt"
                                   for split in SPLITS for variant in VARIANTS)]
    source_artifacts = [artifact_record(artifact_path(root, {"path": path}), root)
                        for path in source_paths]
    return _finish({**manifest, "samples": samples,
                    "metadata": {"source_artifacts": source_artifacts}}, root, fingerprint_images)


def inventory_doclaynet(dataset_root, dataset_id="doclaynet-legacy", fingerprint_images=False):
    """Inventory paired PNGs; pair names do not establish original document IDs."""
    root = Path(dataset_root).resolve(strict=True)
    manifest = _base(dataset_id, "unknown")
    samples = []
    for directory, split in zip(("Train Set", "Val Set", "Test Set"), SPLITS):
        pair_files = {}
        for variant in ("LR", "HR"):
            folder = root / directory / variant
            if not folder.is_dir():
                raise ValueError(f"Missing pair directory: {directory}/{variant}")
            pair_files[variant] = {p.name: p for p in folder.iterdir() if p.is_file()}
        if not pair_files["LR"] or set(pair_files["LR"]) != set(pair_files["HR"]):
            raise ValueError(f"Missing or unmatched LR/HR pairs: {directory}")
        for name in sorted(pair_files["LR"]):
            if Path(name).suffix.lower() != ".png":
                raise ValueError(f"Unexpected paired image extension: {name}")
            image = _image_record(pair_files["LR"][name], root, fingerprint_images)
            reference = _image_record(pair_files["HR"][name], root, fingerprint_images)
            if fingerprint_images and (image["width"], image["height"]) != (reference["width"], reference["height"]):
                raise ValueError(f"LR/HR geometry differs: {directory}/{name}")
            page = f"doclaynet:pair:{Path(name).stem}"
            samples.append({
                "sample_id": f"doclaynet:{split}:{Path(name).stem}",
                "source_doc_id": None, "source_verified": False,
                "source_evidence": None, "group_id": page, "page_id": page,
                "split": split, "task": "enhancement", "image": image,
                "reference": reference,
                "annotation": {"kind": "none", "status": "unreviewed", "label_sha256": None},
                "rights": {"status": "unknown", "evidence": None},
            })
    return _finish({**manifest, "samples": samples}, root, fingerprint_images)
