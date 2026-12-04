import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import vietocr_scan_data as data


class ScanDataTest(unittest.TestCase):
    def test_alignment_recovers_accented_reference_with_independent_lines(self):
        self.assertEqual(data.align_lines(["Một buôi", "sáng đẹp."], "Một buổi sáng đẹp."),
                         ["Một buổi", "sáng đẹp."])
        self.assertEqual(data.align_lines(["X Y Z"], "Một buổi sáng đẹp."), [""])
        self.assertEqual(data.align_lines(["", "x"], "ba"), ["", ""])

    def test_duplicate_scans_and_near_transcripts_share_groups_before_split(self):
        labels = ["Hôm nay trời đẹp nên em đi dạo dọc theo con sông xanh.", 
                  "Hôm nay trời đẹp nên em đi dạo dọc theo con sông Xanh!",
                  "Một văn bản mới hoàn toàn.", "Một bản lạ nhưng trùng ảnh.", 
                  "Những ngày thu lá rơi ngoài hiên.", "Thành phố lúc bình minh."]
        items = [{"source": str(i), "label": text, "pixels": str(2 if i == 3 else i)}
                 for i, text in enumerate(labels)]
        split = data.group_sources(items, seed=42)
        self.assertEqual(split["0"], split["1"])
        self.assertEqual(split["2"], split["3"])
        self.assertEqual({"train","val","test"}, {v[1] for v in split.values()})
        self.assertEqual(split, data.group_sources(list(reversed(items)), seed=42))

    def test_filename_and_checksum_bound_cache_survives_replacing_runtime(self):
        import importlib.util
        if importlib.util.find_spec("PIL") is None:
            self.skipTest("Pillow chưa được cài trong môi trường test")
        cases = [("Monday", "Monday"), ("Tuesday", "Tuesday"), ("Thursday", "Thursday"),
                 ("Friday", "Friday"), ("Sunday", "Sunday"), ("April", "April")]
        rows = []
        for label, rendered in cases:
            page = np.full((80, 250, 3), 255, dtype=np.uint8)
            cv2.putText(page, rendered, (5, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0,0,0), 2)
            rows.append((cv2.imencode(".png", page)[1].tobytes(), label))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw"
            (raw / "data").mkdir(parents=True)
            (raw / "data" / "train-fixture.parquet").write_bytes(b"fixture")
            dataset = root / "drive"
            teacher = iter(label for label, _ in cases)
            with patch.object(data, "_read_shard", side_effect=lambda _: iter(rows)), \
                 patch.object(data, "_boxes", return_value=[(0, 0, 250, 80)]):
                data.prepare_data(raw, dataset, root / "session1",
                                  lambda images: [next(teacher) for _ in images],
                                  "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
                                  recognizer_id="baseline-a")
                result = data.load_rows(dataset, root / "session2")
                self.assertTrue(all(result.values()))
                available = [r for part in result.values() for r in part]
                self.assertEqual({r["text"] for r in available}, {s for s,_ in cases})
                self.assertTrue(all(Path(r["path"]).is_file() for r in available))
                parts = json.loads((dataset/"dataset.json").read_text())["parts"]
                self.assertEqual(len(parts), 1)
                self.assertTrue(all(part["file"].startswith("parts/") for part in parts))
                self.assertFalse(list(dataset.glob("*.zip")))
                with self.assertRaisesRegex(ValueError, "version|cấu hình"):
                    data.prepare_data(raw, dataset, root/"session3", None, "x", recognizer_id="other")
                archive = next(dataset.rglob("*.zip"))
                archive.write_bytes(b"interrupted")
                with self.assertRaises((ValueError, OSError)):
                    data.load_rows(dataset, root/"session3")


if __name__ == "__main__":
    unittest.main()
