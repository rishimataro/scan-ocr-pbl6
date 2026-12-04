import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
utility_stub = types.ModuleType("vietocr.tool.utils")
utility_stub.download_config = lambda *_: {}
with patch.dict(sys.modules, {"vietocr.tool.utils": utility_stub}):
    from vietocr.tool.config import Cfg
from vietocr_scan_inputs import ensure_base_model, ensure_snapshot


class Response:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size):
        self.chunk_size = chunk_size
        yield b"official weights " * 70_000


class ScanInputsTests(unittest.TestCase):
    def test_dataset_snapshot_keeps_huggingface_data_paths_for_preparation(self):
        import hashlib
        import json

        import vietocr_scan_data as data

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "download.parquet"
            source.write_bytes(b"same parquet bytes for the four mocked shards")
            checksum = hashlib.sha256(source.read_bytes()).hexdigest()
            entries = [types.SimpleNamespace(
                path=f"data/train-0000{i}-of-00004.parquet", size=source.stat().st_size,
                lfs=types.SimpleNamespace(sha256=checksum)) for i in range(4)]
            hub = types.ModuleType("huggingface_hub")

            class Api:
                def list_repo_tree(self, *_args, **_kwargs):
                    return entries

            hub.HfApi = Api
            hub.hf_hub_download = lambda **_kwargs: str(source)
            arrow = types.ModuleType("pyarrow")
            parquet = types.ModuleType("pyarrow.parquet")

            class FakeParquetFile:
                metadata = types.SimpleNamespace(num_rows=879)
                schema = types.SimpleNamespace(names=["image", "label"])

            parquet.ParquetFile = lambda _path: FakeParquetFile()
            arrow.parquet = parquet
            paths_seen = []

            def fake_index(paths):
                paths = list(paths)
                paths_seen.extend(paths)
                return [{"source": f"{path.stem}-{i:05d}",
                         "label": f"distinct transcript words for shard {path.stem} item {i}",
                         "pixels": f"pixels-{path.stem}-{i}"}
                        for path in paths for i in range(2)]

            def fake_parts(paths, *_args, **_kwargs):
                self.assertEqual(len(paths), 4)
                self.assertTrue(all(path.parent.name == "data" for path in paths))
                return [{"accepted": {"train": 1, "val": 1, "test": 1}, "reason_counts": {}}]

            with patch.dict(sys.modules, {"huggingface_hub": hub, "pyarrow": arrow,
                                          "pyarrow.parquet": parquet}), \
                 patch.object(data, "_index", side_effect=fake_index), \
                 patch.object(data, "_build_parts", side_effect=fake_parts):
                snapshot = ensure_snapshot(root)
                data_dir = root / "prepared"
                data.prepare_data(snapshot, data_dir, root / "work", lambda _images: [], "abc")

            self.assertEqual(len(paths_seen), 4)
            self.assertTrue(all(path.parent == snapshot / "data" for path in paths_seen))
            manifest = json.loads((snapshot / "snapshot.json").read_text("utf-8"))
            self.assertTrue(all((snapshot / item["name"]).is_file() for item in manifest["files"]))
            self.assertTrue((data_dir / "dataset.json").is_file())

    def test_user_checkpoint_isolated_from_official_resume_snapshot(self):
        config = {"device": "cpu", "weights": "unused",
                  "cnn": {"pretrained": True}, "predictor": {"beamsearch": False},
                  "dataset": {"image_height": 32, "image_min_width": 32, "image_max_width": 512},
                  "vocab": "abc"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            request_stub = types.ModuleType("requests")
            request_stub.get = lambda *args, **kwargs: Response()
            with patch.dict(sys.modules, {"requests": request_stub, "vietocr.tool.utils": utility_stub}), \
                 patch.object(Cfg, "load_config_from_name", return_value=config.copy()):
                _, official, official_hash = ensure_base_model(root)
                custom_source = root / "group-finetuned.pth"
                custom_source.write_bytes(b"team's earlier VietOCR checkpoint")
                _, custom, custom_hash = ensure_base_model(root, custom_source)
                _, official_again, official_hash_again = ensure_base_model(root)

            self.assertNotEqual(official.parent, custom.parent)
            self.assertEqual(official, official_again)
            self.assertEqual(official_hash, official_hash_again)
            self.assertNotEqual(custom_hash, official_hash)
            self.assertEqual(official.read_bytes(), b"official weights " * 70_000)
            self.assertEqual(custom.read_bytes(), custom_source.read_bytes())


if __name__ == "__main__":
    unittest.main()
