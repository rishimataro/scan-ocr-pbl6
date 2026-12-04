"""Check the uploaded .ipynb and its persistent Colab run configuration."""
import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "notebooks"))


class NotebookTest(unittest.TestCase):
    def test_uploaded_notebook_contains_compilable_current_sources(self):
        import make_vietocr_scan_notebook as builder

        notebook = json.loads((ROOT / "notebooks/PBL6_Colab_VietOCR_Scan.ipynb").read_text("utf-8"))
        self.assertEqual(notebook, builder.build())
        files = {}
        for cell in notebook["cells"]:
            if cell["cell_type"] != "code":
                continue
            code = "".join(cell["source"])
            if code.startswith("%%writefile"):
                command, code = code.split("\n", 1)
                files[Path(command.split()[-1]).name] = code
            ast.parse(code)
        for name in ("inputs", "data", "eval", "store", "train", "run", "synthetic"):
            filename = f"vietocr_scan_{name}.py"
            self.assertEqual(files[filename].strip(), (ROOT / "src" / filename).read_text("utf-8").strip())
        namespace = {}
        exec(files["ocr_pipeline.py"], namespace)
        self.assertTrue(callable(namespace["detect_lines"]))

    def test_restart_reuses_run_and_prevents_mixing_changed_inputs(self):
        from vietocr_scan_run import archive_run, run_directory

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            code = root / "code"
            code.mkdir()
            (code / "worker.py").write_text("value = 42\n", "utf-8")
            run = run_directory(root, "scan-ft1")
            settings = {"epochs": 8, "base": "initial-model"}
            first = archive_run(run, settings, code)
            self.assertEqual(archive_run(run, settings, code), first)
            with self.assertRaises(ValueError):
                archive_run(run, {**settings, "epochs": 9}, code)
            (code / "worker.py").write_text("value = 43\n", "utf-8")
            with self.assertRaises(ValueError):
                archive_run(run, settings, code)
            self.assertEqual((run / "code/worker.py").read_text(), "value = 42\n")
            with self.assertRaises(ValueError):
                run_directory(root, "../previous")


if __name__ == "__main__":
    unittest.main()
