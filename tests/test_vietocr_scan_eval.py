import csv
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import vietocr_scan_eval as ev


class ScanEvalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        crop = self.root / "crop.png"
        crop.write_bytes(b"encoded image")
        self.rows = [
            {"id": str(i), "group": str(i % 2), "source": str(i),
             "path": str(crop), "text": txt}
            for i, txt in enumerate(["pseudo only", "", "sách", "Việt"])
        ]

    def sheet(self, split, fn):
        path = self.root / f"{split}.csv"
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            fields, rows = reader.fieldnames, list(reader)
        fn(rows)
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fields)
            writer.writeheader()
            writer.writerows(rows)

    def test_review_blind_includes_hard_rows_and_preserves_edits(self):
        splits = {"val": self.rows}
        ev.prepare_reviews(splits, self.root, gold_n=4)
        self.assertNotIn("pseudo only", (self.root / "val.csv").read_text("utf-8-sig"))
        html = (self.root / "val.html").read_text("utf-8")
        self.assertIn("data:image/png;base64,", html)
        self.assertNotIn("pseudo only", html)

        def transcribe(records):
            for record in records:
                record.update(status="ok", transcription="Chuẩn " + record["id"])
            records[0].update(status="skip", transcription="", note="cắt hai dòng")
        self.sheet("val", transcribe)
        ev.prepare_reviews(splits, self.root, gold_n=4)
        rows, label = ev.select_evaluation(self.rows, self.root, "val")
        self.assertEqual((label, len(rows)), ("gold", 3))
        self.assertTrue(all(row["text"] == "Chuẩn " + row["id"] for row in rows))
        self.assertEqual(self.rows[1]["text"], "")

    def test_reject_changed_population_and_edited_ids(self):
        ev.prepare_reviews({"val": self.rows}, self.root)
        with self.assertRaises(ValueError):
            ev.prepare_reviews({"val": self.rows[:-1]}, self.root)
        self.sheet("val", lambda r: r.pop())
        with self.assertRaises(ValueError):
            ev.select_evaluation(self.rows, self.root, "val", allow_pseudo=True)

    def test_pseudo_fallback_only_on_validation(self):
        ev.prepare_reviews({"val": self.rows, "test": self.rows}, self.root)
        rows, label = ev.select_evaluation(self.rows, self.root, "val", allow_pseudo=True)
        self.assertEqual((label, len(rows)), ("pseudo", 3))
        with self.assertRaises(ValueError):
            ev.select_evaluation(self.rows, self.root, "test", allow_pseudo=True)
        with self.assertRaises(ValueError):
            ev.select_evaluation(self.rows, self.root, "val")

    def test_invalid_reviews_cannot_be_used_silently(self):
        ev.prepare_reviews({"test": self.rows}, self.root)
        self.sheet("test", lambda r: r[0].update(status="skip"))
        with self.assertRaises(ValueError):
            ev.select_evaluation(self.rows, self.root, "test")
        self.sheet("test", lambda r: r[0].update(status="ok", transcription=" \t "))
        with self.assertRaises(ValueError):
            ev.select_evaluation(self.rows, self.root, "test")

    def test_train_audit_counts_skips_as_incorrect(self):
        rows = [row for row in self.rows if row["text"]]
        ev.prepare_reviews({"train": rows}, self.root, train_n=3)
        def audit(records):
            for record in records:
                record.update(status="ok", transcription=self.rows[int(record["id"])]["text"])
            records[0].update(status="skip", transcription="", note="Không đọc được")
        self.sheet("train", audit)
        report = ev.audit_summary(rows, self.root)
        self.assertEqual((report["complete"], report["exact"], report["accepted"]), (True, 2/3, False))

    def test_micro_counts_and_vietnamese_normalization(self):
        rows = [dict(self.rows[0], text="hoà"), dict(self.rows[1], text="ở đâu")]
        result = ev.score_predictions(rows, ["ho\u0300a", "o đau"])
        self.assertEqual(result["cer"], 2 / 8)
        self.assertEqual(result["cer_no_accents"], 0)
        self.assertEqual(result["wer"], 2 / 3)
        self.assertEqual(result["exact"], .5)
        with self.assertRaises(ValueError):
            ev.score_predictions(rows, ["hoà"])

    def test_paired_group_ci_and_guard(self):
        rows = [dict(self.rows[0], text="ab", group=str(i//100), id=str(i)) for i in range(300)]
        result = ev.compare_predictions(rows, ["ac"] * 300, ["ab"] * 300)
        self.assertEqual(result["delta_cer_ci95"], [-.5, -.5])
        self.assertTrue(result["passed"])
        small = ev.compare_predictions(rows[:2], ["ac", "ac"], ["ab", "ab"])
        self.assertFalse(small["passed"])
        self.assertIsNone(small["delta_cer_ci95"])

    def test_unaccented_counts_recomposed_characters(self):
        row = dict(self.rows[0], text="Sách 각")
        metrics = ev.score_predictions([row], ["Sach 간"])
        self.assertEqual(metrics["cer_no_accents"], 1 / 6)

    def test_camera_refs_and_split_scoped_variant(self):
        self.assertEqual(ev.load_camera_rows(None, "val"), {})
        labels = self.root / "labels"
        labels.mkdir()
        manifest = labels / "val_esp_raw.txt"
        crop = self.root / "crops/esp_raw/000003_021.png"
        crop.parent.mkdir(parents=True)
        crop.write_bytes(b"img")
        manifest.write_text("crops/esp_raw/000003_021.png\tSách\n", "utf-8")
        self.assertEqual(ev.load_camera_rows(self.root, "val")["esp_raw"][0]["group"], "000003")
        with self.assertRaises(ValueError):
            ev.load_camera_rows(self.root, "train")
        manifest.write_text("../outside.png\tSách\n", "utf-8")
        with self.assertRaises(ValueError):
            ev.load_camera_rows(self.root, "val")


if __name__ == "__main__":
    unittest.main()
