"""Small synthetic inventories; never inspect project dataset assets."""
import hashlib
import json
from pathlib import Path

import tempfile
import unittest
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PIL import Image

from dataset_inventory import inventory_doclaynet, inventory_n2
from dataset_contracts import validate_manifest


def n2_fixture(root, rows=None):
    rows = rows or [("000001_000", 1, "train", "Tiếng Việt có dấu.")]
    (root / "labels").mkdir()
    for split in ("train", "val", "test"):
        for variant in ("scan", "esp_raw", "esp_1a"):
            entries = []
            for ident, page, assigned, text in rows:
                if assigned != split:
                    continue
                rel = f"crops/{variant}/{ident}.png"
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (8, 8), (page * 10, 50, 60)).save(path)
                entries.append(f"{rel}\t{text}")
            (root / "labels" / f"{split}_{variant}.txt").write_text(
                "\n".join(entries), encoding="utf-8")
    (root / "lines.jsonl").write_text("\n".join(json.dumps({
        "id": ident, "page": page, "split": split, "text": text
    }) for ident, page, split, text in rows), encoding="utf-8")


def test_n2_preserves_variants_pseudo_labels_and_source_uncertainty(tmp_path):
    n2_fixture(tmp_path)
    before = {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    manifest = inventory_n2(tmp_path, fingerprint_images=True)
    assert len(manifest["samples"]) == 3
    assert len({s["sample_id"] for s in manifest["samples"]}) == 3
    assert len({s["group_id"] for s in manifest["samples"]}) == 1
    assert len({s["page_id"] for s in manifest["samples"]}) == 1
    assert manifest["training_exposure"] == "exposed"
    for sample in manifest["samples"]:
        assert sample["source_verified"] is False
        assert "P17878411dab3c0b918424157e400ddf99c" in sample["source_doc_id"]
        assert sample["rights"]["status"] == "unknown"
        assert sample["annotation"]["kind"] == "pseudo"
        assert sample["annotation"]["label_sha256"] == hashlib.sha256(
            "Tiếng Việt có dấu.".encode()).hexdigest()
        assert "pixel_sha256" in sample["image"]
        assert len(sample["image"]["phash"]) == 16
        assert "text" not in sample
    assert before == {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}


def check_n2_invalid_link(tmp_path, fault):
    n2_fixture(tmp_path)
    path = tmp_path / "labels/train_scan.txt"
    if fault == "missing":
        (tmp_path / "crops/scan/000001_000.png").unlink()
    elif fault == "escape":
        path.write_text("../outside.png\tTiếng Việt có dấu.", encoding="utf-8")
    elif fault == "duplicate":
        path.write_text(path.read_text(encoding="utf-8") * 2, encoding="utf-8")
    elif fault == "label":
        path.write_text("crops/scan/000001_000.png\tKhác", encoding="utf-8")
    else:
        (tmp_path / "labels/val_scan.txt").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.write_text("", encoding="utf-8")
    with unittest.TestCase().assertRaises((ValueError, FileNotFoundError)):
        inventory_n2(tmp_path)


def test_n2_rejects_missing_variant_label(tmp_path):
    n2_fixture(tmp_path)
    (tmp_path / "labels/train_esp_raw.txt").write_text("", encoding="utf-8")
    with unittest.TestCase().assertRaises(ValueError):
        inventory_n2(tmp_path)


def test_n2_manifest_receipts_detect_original_label_or_metadata_changes(tmp_path):
    for relative in ("labels/train_scan.txt", "lines.jsonl"):
        folder = tmp_path / Path(relative).stem
        folder.mkdir()
        n2_fixture(folder)
        manifest = inventory_n2(folder)
        artifacts = manifest.get("metadata", {}).get("source_artifacts", [])
        assert len(artifacts) == 10
        assert {record["path"] for record in artifacts} == {
            "lines.jsonl", *(f"labels/{split}_{variant}.txt"
                             for split in ("train", "val", "test")
                             for variant in ("scan", "esp_raw", "esp_1a"))}
        original = folder / relative
        original.write_bytes(original.read_bytes() + b"\n")
        with unittest.TestCase().assertRaises(ValueError):
            validate_manifest(manifest, folder)


def doclaynet_fixture(root):
    for split in ("Train Set", "Val Set", "Test Set"):
        for variant in ("LR", "HR"):
            folder = root / split / variant
            folder.mkdir(parents=True)
            Image.new("RGB", (8, 8), "white").save(folder / f"{split[0]}-page.png")


def test_doclaynet_pairs_preserve_original_splits_without_inventing_sources(tmp_path):
    doclaynet_fixture(tmp_path)
    manifest = inventory_doclaynet(tmp_path)
    assert len(manifest["samples"]) == 3
    assert {s["split"] for s in manifest["samples"]} == {"train", "val", "test"}
    for sample in manifest["samples"]:
        assert sample["source_doc_id"] is None
        assert sample["source_verified"] is False
        assert sample["task"] == "enhancement"
        assert sample["annotation"]["kind"] == "none"
        assert "/LR/" in sample["image"]["path"]
        assert "/HR/" in sample["reference"]["path"]
    assert manifest["training_exposure"] == "unknown"


def test_doclaynet_missing_pair_fails(tmp_path):
    doclaynet_fixture(tmp_path)
    next((tmp_path / "Train Set/HR").glob("*.png")).unlink()
    with unittest.TestCase().assertRaises(ValueError):
        inventory_doclaynet(tmp_path)


def test_inventory_rejects_corrupted_images_when_decoding(tmp_path):
    n2_fixture(tmp_path)
    (tmp_path / "crops/scan/000001_000.png").write_bytes(b"bad image")
    with unittest.TestCase().assertRaises(ValueError):
        inventory_n2(tmp_path, fingerprint_images=True)


def test_inventory_bounds_decode_before_loading_pixels(tmp_path):
    n2_fixture(tmp_path)
    with patch("dataset_inventory.MAX_IMAGE_PIXELS", 63):
        with unittest.TestCase().assertRaises(ValueError):
            inventory_n2(tmp_path, fingerprint_images=True)


def test_doclaynet_rejects_different_pair_geometry_when_decoding(tmp_path):
    doclaynet_fixture(tmp_path)
    Image.new("RGB", (9, 8), "white").save(tmp_path / "Train Set/HR/T-page.png")
    with unittest.TestCase().assertRaises(ValueError):
        inventory_doclaynet(tmp_path, fingerprint_images=True)


def test_n2_rejects_invalid_original_links(tmp_path):
    for fault in ("missing", "escape", "duplicate", "label", "split"):
        folder = tmp_path / fault
        folder.mkdir()
        check_n2_invalid_link(folder, fault)


def load_tests(loader, suite, pattern):
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            def run(test=test):
                with tempfile.TemporaryDirectory() as directory:
                    test(Path(directory))
            suite.addTest(unittest.FunctionTestCase(run, description=name))
    return suite
