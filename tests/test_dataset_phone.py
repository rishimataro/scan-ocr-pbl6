"""Phone-photo val/test inventory (F02 tooling, step 0 of the 05/12/2026 accuracy plan). Synthetic images only."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from PIL import Image

from dataset_contracts import validate_manifest
from dataset_inventory import CATALOG_FIELDS, inventory_phone, phone_split, select_split
from dataset_leakage import leakage_report

ROW = {"rights_status": "approved", "rights_evidence": "Chủ tài liệu tự chụp, đồng ý dùng đánh giá 2026-12-05",
       "source_evidence": "Bản giấy gốc, chụp 2026-12-05", "personal_data": "no", "used_for_tuning": "no",
       "doc_type": "van_ban", "has_table": "no"}


def make(root, rows, colors=None):
    """rows: [(file, document_id, page_no, overrides)]; every image gets its own colour pattern."""
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "documents.csv", "w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, CATALOG_FIELDS)
        writer.writeheader()
        for index, (name, doc, page, extra) in enumerate(rows):
            image = Image.new("RGB", (64, 48), (255, 255, 255))
            for x in range(64):
                for y in range(48):
                    if (x * (index + 3) + y * (index + 5)) % (7 + index) < 2:
                        image.putpixel((x, y), (0, 0, 0))
            if name.endswith(".heic"):
                (root / name).write_bytes(b"not decodable here")        # format check happens before decoding
            else:
                image.save(root / name)
            writer.writerow({"file": name, "document_id": doc, "page_no": page, **ROW, **(extra or {})})


class PhoneInventoryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "phone"

    def test_manifest_groups_pages_by_document_and_records_rights(self):
        make(self.root, [("a1.jpg", "docA", 1, None), ("a2.jpg", "docA", 2, None), ("b1.png", "docB", 1, None)])
        manifest = inventory_phone(self.root, training_exposure="unexposed", fingerprint_images=True)
        validate_manifest(manifest, self.root)
        self.assertEqual(manifest["training_exposure"], "unexposed")
        self.assertEqual(manifest["data_kind"], "real")
        by_file = {s["image"]["path"]: s for s in manifest["samples"]}
        self.assertEqual(by_file["a1.jpg"]["group_id"], by_file["a2.jpg"]["group_id"])
        self.assertEqual(by_file["a1.jpg"]["split"], by_file["a2.jpg"]["split"], "pages of one document share a split")
        self.assertTrue(all(s["task"] == "page_ocr" and s["source_verified"] for s in manifest["samples"]))
        self.assertEqual(by_file["b1.png"]["rights"]["status"], "approved")
        self.assertEqual(by_file["b1.png"]["strata"]["doc_type"], "van_ban")

    def test_table_flag_may_be_unknown_but_not_free_text(self):
        make(self.root, [("a1.jpg", "docA", 1, {"has_table": "unknown"})])
        self.assertEqual(inventory_phone(self.root)["samples"][0]["strata"]["has_table"], "unknown")
        make(self.root, [("a1.jpg", "docA", 1, {"has_table": "maybe"})])
        with self.assertRaises(ValueError):
            inventory_phone(self.root)

    def test_split_is_deterministic_by_document_and_tuned_photos_stay_in_val(self):
        self.assertEqual(phone_split("docX", "phone-v1", 0.5, False), phone_split("docX", "phone-v1", 0.5, False))
        self.assertEqual(phone_split("docX", "phone-v1", 1.0, False), "test")
        self.assertEqual(phone_split("docX", "phone-v1", 0.0, False), "val")
        self.assertEqual(phone_split("docX", "phone-v1", 1.0, True), "val", "photos used for tuning never go to test")
        splits = {phone_split(f"doc{i}", "phone-v1", 0.5, False) for i in range(40)}
        self.assertEqual(splits, {"val", "test"})

    def test_bad_catalogs_are_refused(self):
        cases = {
            "missing image": [("nope.jpg", "docA", 1, None)],
            "heic": [("a.heic", "docA", 1, None)],
            "bad rights": [("a.jpg", "docA", 1, {"rights_status": "maybe"})],
            "approved without evidence": [("a.jpg", "docA", 1, {"rights_evidence": ""})],
            "duplicate page": [("a.jpg", "docA", 1, None), ("b.jpg", "docA", 1, None)],
        }
        for name, rows in cases.items():
            with self.subTest(name):
                root = Path(tempfile.mkdtemp()) / "phone"
                make(root, [r for r in rows if r[0] != "nope.jpg"])
                if name == "missing image":
                    with open(root / "documents.csv", "a", encoding="utf-8", newline="") as stream:
                        csv.DictWriter(stream, CATALOG_FIELDS).writerow(
                            {"file": "nope.jpg", "document_id": "docA", "page_no": 1, **ROW})
                with self.assertRaises(ValueError):
                    inventory_phone(root)

    def test_photos_not_in_the_catalog_are_refused(self):
        make(self.root, [("a1.jpg", "docA", 1, None)])
        Image.new("RGB", (8, 8)).save(self.root / "stray.jpg")
        with self.assertRaises(ValueError):
            inventory_phone(self.root)

    def test_test_subset_requires_clean_cross_split_screening(self):
        make(self.root, [("a1.jpg", "docA", 1, {"used_for_tuning": "yes"}), ("b1.jpg", "docB", 1, None)])
        manifest = inventory_phone(self.root, training_exposure="unexposed", fingerprint_images=True,
                                   test_fraction=1.0)
        test = select_split(manifest, self.root, "test")
        self.assertEqual([s["split"] for s in test["samples"]], ["test"])
        self.assertEqual(test["purpose"], "independent_test")
        self.assertTrue(leakage_report(test)["independent_eligible"], leakage_report(test)["blockers"])
        val = select_split(manifest, self.root, "val")
        self.assertEqual([s["image"]["path"] for s in val["samples"]], ["a1.jpg"])
        self.assertEqual(val["purpose"], "inventory")
        # the same photo filed under two documents: confirmed duplicate across splits -> refuse to split
        (self.root / "b2.jpg").write_bytes((self.root / "a1.jpg").read_bytes())
        with open(self.root / "documents.csv", "a", encoding="utf-8", newline="") as stream:
            csv.DictWriter(stream, CATALOG_FIELDS).writerow({"file": "b2.jpg", "document_id": "docB", "page_no": 2, **ROW})
        dirty = inventory_phone(self.root, training_exposure="unexposed", fingerprint_images=True, test_fraction=1.0)
        with self.assertRaises(ValueError):
            select_split(dirty, self.root, "test")

    def test_cli_writes_split_manifests(self):
        from dataset_f02 import main
        make(self.root, [("a1.jpg", "docA", 1, None)])
        out = self.root.parent / "derived" / "phone_test.json"
        code = main(["inventory", "phone", "--dataset-root", str(self.root), "--out", str(out), "--fingerprints",
                     "--training-exposure", "unexposed", "--test-fraction", "1.0", "--only-split", "test"])
        self.assertEqual(code, 0)
        manifest = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual({s["split"] for s in manifest["samples"]}, {"test"})


if __name__ == "__main__":
    unittest.main()
