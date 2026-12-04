import tempfile
import unittest
import zipfile
from pathlib import Path

from smartdoc_workflow import create_run_dir, extract_verified_zip


class WorkflowTest(unittest.TestCase):
    def test_run_directories_are_unique_and_preserve_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = create_run_dir(Path(tmp))
            (first / "checkpoint.pt").write_bytes(b"previous")
            second = create_run_dir(Path(tmp))
            self.assertNotEqual(first, second)
            self.assertEqual((first / "checkpoint.pt").read_bytes(), b"previous")

    def test_extraction_rejects_path_traversal_without_writing_outside(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "data.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("../escaped.txt", "unsafe")
            with self.assertRaises(ValueError):
                extract_verified_zip(archive, root / "extracted")
            self.assertFalse((root / "escaped.txt").exists())
            self.assertFalse((root / "extracted").exists())

    def test_extract_verifies_bytes_and_reuses_matching_completed_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "data.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("images/a.txt", "one")
            target = root / "extracted"
            first = extract_verified_zip(archive, target)
            self.assertEqual((target / "images/a.txt").read_text(), "one")
            self.assertEqual(first, extract_verified_zip(archive, target))
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("images/a.txt", "different")
            with self.assertRaises(ValueError):
                extract_verified_zip(archive, target)


if __name__ == "__main__":
    unittest.main()
