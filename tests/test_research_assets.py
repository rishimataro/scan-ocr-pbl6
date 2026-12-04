"""Read-only asset contracts and restricted restoration checkpoint loading."""
import copy
import hashlib
import importlib
import json
import pickle
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DEPLOYED_VOCAB = (
    "aAàÀảẢãÃáÁạẠăĂằẰẳẲẵẴắẮặẶâÂầẦẩẨẫẪấẤậẬbBcCdDđĐeEèÈẻẺẽẼéÉẹẸêÊềỀểỂễỄếẾệỆ"
    "fFgGhHiIìÌỉỈĩĨíÍịỊjJkKlLmMnNoOòÒỏỎõÕóÓọỌôÔồỒổỔỗỖốỐộỘơƠờỜởỞỡỠớỚợỢpPqQrRsStT"
    "uUùÙủỦũŨúÚụỤưƯừỪửỬữỮứỨựỰvVwWxXyYỳỲỷỶỹỸýÝỵỴzZ0123456789!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~ "
)


class ResearchAssetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "models").mkdir()
        self.weights = self.root / "models" / "weights.pt"
        self.weights.write_bytes(b"opaque checkpoint; verifier must not deserialize")
        self.config = self.root / "models" / "config.json"
        self.config.write_text('{"arch":"nafnet","width":"32"}', encoding="utf-8")
        self.profile = {
            "id": "originalM4", "kind": "restoration",
            "checkpoint": self.artifact(self.weights),
            "config": self.artifact(self.config),
            "architecture": {"name": "nafnet", "width": 32,
                             "enc_blocks": [1, 1, 1, 2], "middle_blocks": 2,
                             "dec_blocks": [1, 1, 1, 1]},
            "preprocessing": {"color": "RGB", "range": [0, 1],
                              "layout": "NCHW", "padding": "replicate_multiple_16",
                              "output": "same_size_clamped_0_1"},
            "vocabulary": None,
            "lineage": {"parent": "UNKNOWN", "evidence": []},
            "rights": {"status": "UNKNOWN", "usage": "research_only",
                       "unresolved": ["Training source rights unverified"]},
        }
        self.manifest = {"schema_version": 1, "profiles": [self.profile], "archived": []}

    def artifact(self, path):
        return {"path": path.relative_to(self.root).as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    def verify(self):
        return importlib.import_module("research_assets").verify_manifest(self.manifest, self.root)

    def cli(self, content=None):
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(content or self.manifest), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "src/research_assets.py"),
             "--manifest", str(manifest), "--root", str(self.root), "--verify"],
            capture_output=True, text=True, encoding="utf-8", timeout=15)

    def test_valid_cli_verifies_opaque_files_without_loading_checkpoint(self):
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns)
                  for p in (self.weights, self.config)}
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertTrue(report["ok"])
        self.assertFalse(report["checkpoint_deserialized"])
        self.assertFalse(report["gpu_verified"])
        self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before}, before)

    def test_changed_checkpoint_digest_and_size_are_rejected(self):
        self.weights.write_bytes(b"replaced")
        report = self.verify()
        self.assertFalse(report["ok"])
        self.assertIn("artifact_mismatch", str(report["errors"]))

    def test_changed_config_digest_is_rejected(self):
        self.config.write_text('{"arch":"nafnet","width":"64"}', encoding="utf-8")
        self.assertFalse(self.verify()["ok"])

    def test_hash_verified_wrong_config_width_or_architecture_is_rejected(self):
        for config in ({"arch": "nafnet", "width": "64"},
                       {"arch": "unet", "width": "32"}):
            with self.subTest(config=config):
                self.config.write_text(json.dumps(config), encoding="utf-8")
                self.profile["config"] = self.artifact(self.config)
                self.assertFalse(self.verify()["ok"])

    def test_missing_file_is_rejected_without_disclosing_absolute_path(self):
        self.weights.unlink()
        report = self.verify()
        self.assertFalse(report["ok"])
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_traversal_absolute_windows_and_url_paths_are_rejected(self):
        for path in ("../secret", "models/../weights.pt", "C:/secret", "C:secret",
                     "\\\\host\\share\\secret", "/secret", "https://host/weights", "models\\weights.pt"):
            with self.subTest(path=path):
                self.profile["checkpoint"]["path"] = path
                self.assertFalse(self.verify()["ok"])

    def test_symlink_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "weights.pt"
            target.write_bytes(b"outside")
            link = self.root / "models" / "link.pt"
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("Symlink creation unavailable on this Windows account")
            self.profile["checkpoint"]["path"] = "models/link.pt"
            self.assertFalse(self.verify()["ok"])

    def test_malformed_schema_duplicates_and_rights_are_rejected(self):
        for mutate in (
            lambda m: m.update(schema_version=2),
            lambda m: m.update(profiles=[]),
            lambda m: m["profiles"].append(copy.deepcopy(m["profiles"][0])),
            lambda m: m["profiles"][0].pop("lineage"),
            lambda m: m["profiles"][0]["checkpoint"].update(size_bytes=True),
            lambda m: m["profiles"][0]["checkpoint"].update(sha256="invalid"),
            lambda m: m["profiles"][0]["rights"].update(status="commercial_cleared"),
        ):
            self.manifest = {"schema_version": 1, "profiles": [copy.deepcopy(self.profile)], "archived": []}
            mutate(self.manifest)
            self.assertFalse(self.verify()["ok"])

    def make_ocr(self):
        config = {
            "backbone": "vgg19_bn", "seq_modeling": "transformer",
            "cnn": {"hidden": 256, "pretrained": False,
                    "ks": [[2, 2], [2, 2], [2, 1], [2, 1], [1, 1]],
                    "ss": [[2, 2], [2, 2], [2, 1], [2, 1], [1, 1]]},
            "transformer": {"d_model": 256, "nhead": 8, "num_encoder_layers": 6,
                            "num_decoder_layers": 6, "dim_feedforward": 2048,
                            "max_seq_length": 1024, "pos_dropout": 0.1, "trans_dropout": 0.1},
            "dataset": {"image_height": 32, "image_min_width": 32, "image_max_width": 768},
            "predictor": {"beamsearch": False}, "vocab": DEPLOYED_VOCAB,
        }
        self.config.write_text(json.dumps(config), encoding="utf-8")
        self.profile.update(
            kind="recognition", config=self.artifact(self.config),
            architecture={"name": "vgg19_bn_transformer", "cnn": config["cnn"],
                          "transformer": config["transformer"]},
            preprocessing={"color": "RGB", "range": [0, 1], "layout": "NCHW",
                           "image_height": 32, "image_min_width": 32, "image_max_width": 768,
                           "resize": "PIL_LANCZOS_aspect_ceil_multiple_10_clamp",
                           "beamsearch": False, "max_decode_length": 128},
            vocabulary={"sha256": hashlib.sha256(DEPLOYED_VOCAB.encode()).hexdigest(),
                        "characters": 229, "special_ids": {"pad": 0, "sos": 1, "eos": 2, "mask": 3}})
        return config

    def test_reordered_vocabulary_is_rejected_even_after_updating_manifest_hashes(self):
        config = self.make_ocr()
        self.assertTrue(self.verify()["ok"])
        chars = config["vocab"]
        config["vocab"] = chars[1] + chars[0] + chars[2:]
        self.config.write_text(json.dumps(config), encoding="utf-8")
        self.profile["config"] = self.artifact(self.config)
        self.profile["vocabulary"]["sha256"] = hashlib.sha256(config["vocab"].encode()).hexdigest()
        report = self.verify()
        self.assertFalse(report["ok"])
        self.assertIn("vocabulary_mismatch", str(report["errors"]))

    def test_vocabulary_and_recognition_contract_are_verified(self):
        config = self.make_ocr()
        self.assertTrue(self.verify()["ok"])
        for field, wrong in (("vocab", "different"), ("backbone", "resnet"),
                             ("seq_modeling", "seq2seq")):
            changed = {**config, field: wrong}
            self.config.write_text(json.dumps(changed), encoding="utf-8")
            self.profile["config"] = self.artifact(self.config)
            self.assertFalse(self.verify()["ok"])

    def test_hash_verified_ocr_preprocessing_or_architecture_mismatch_is_rejected(self):
        config = self.make_ocr()
        for group, field, wrong in (("dataset", "image_max_width", 1408),
                                    ("predictor", "beamsearch", True),
                                    ("transformer", "nhead", 4),
                                    ("cnn", "pretrained", True)):
            changed = copy.deepcopy(config)
            changed[group][field] = wrong
            self.config.write_text(json.dumps(changed), encoding="utf-8")
            self.profile["config"] = self.artifact(self.config)
            self.assertFalse(self.verify()["ok"])

    def test_parent_and_archived_integrity_are_verified(self):
        self.profile["lineage"] = {"parent": "originalM4",
                                    "parent_checkpoint_sha256": "0" * 64, "evidence": []}
        self.assertFalse(self.verify()["ok"])
        self.profile["lineage"] = {"parent": "UNKNOWN", "evidence": []}
        self.manifest["archived"] = [{"id": "epoch002", "selected": False,
                                      "checkpoint": self.artifact(self.weights),
                                      "reason": "Not selected; inherited Stage3 retained"}]
        self.assertTrue(self.verify()["ok"])
        self.manifest["archived"][0]["checkpoint"]["sha256"] = "0" * 64
        self.assertFalse(self.verify()["ok"])

    def test_cli_returns_json_failure_without_traceback_for_invalid_json(self):
        manifest = self.root / "invalid.json"
        manifest.write_text("{invalid", encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(ROOT / "src/research_assets.py"),
                                 "--manifest", str(manifest)],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(result.stdout)["ok"])
        self.assertNotIn(str(self.root), result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_archived_config_is_also_verified_when_declared(self):
        self.manifest["archived"] = [{"id": "epoch002", "selected": False,
                                      "checkpoint": self.artifact(self.weights),
                                      "config": self.artifact(self.config), "reason": "Not selected"}]
        self.config.write_text('{"arch":"nafnet","width":"32", "extra":1}', encoding="utf-8")
        self.profile["config"] = self.artifact(self.config)
        self.assertFalse(self.verify()["ok"])

    def test_lineage_cycle_is_rejected_even_when_hashes_match(self):
        child = copy.deepcopy(self.profile)
        child["id"] = "selectedM4DocLayNet"
        child["lineage"] = {"parent": "originalM4", "evidence": [],
                            "parent_checkpoint_sha256": self.profile["checkpoint"]["sha256"]}
        self.profile["lineage"] = {"parent": child["id"], "evidence": [],
                                   "parent_checkpoint_sha256": child["checkpoint"]["sha256"]}
        self.manifest["profiles"].append(child)
        self.assertFalse(self.verify()["ok"])


class RestrictedRestoreLoaderTests(unittest.TestCase):
    def setUp(self):
        import torch
        from restore_model import build_model
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "tiny.pt"
        self.model = build_model("nafnet", 2)
        self.checkpoint = {"model": self.model.state_dict(), "arch": "nafnet", "width": 2}
        torch.set_num_threads(1)

    def save_load(self, checkpoint):
        import torch
        from restore_model import load_model
        torch.save(checkpoint, self.path)
        return load_model(self.path)

    def test_tiny_checkpoint_loads_strict_cpu_and_infers_without_training(self):
        import torch
        loaded = self.save_load(self.checkpoint)
        self.assertFalse(loaded.training)
        self.assertEqual(next(loaded.parameters()).device.type, "cpu")
        with torch.inference_mode():
            result = loaded(torch.zeros(1, 3, 17, 19))
        self.assertEqual(tuple(result.shape), (1, 3, 17, 19))
        self.assertTrue(torch.isfinite(result).all().item())
        self.assertTrue(all(torch.equal(v, loaded.state_dict()[k])
                            for k, v in self.model.state_dict().items()))

    def test_unrestricted_python_object_is_refused(self):
        # pathlib.Path is a normal pickle object outside the restricted tensor format.
        with self.assertRaises(pickle.UnpicklingError):
            self.save_load({**self.checkpoint, "unsafe": Path("harmless")})

    def test_invalid_architecture_or_width_is_refused(self):
        for change in ({"arch": "unknown"}, {"width": True}, {"width": "2"},
                       {"width": 0}, {"width": -1}, {"width": 1000000}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.save_load({**self.checkpoint, **change})

    def test_missing_unexpected_or_mismatched_tensor_shape_is_refused(self):
        import torch
        for state in ({k: v for k, v in self.checkpoint["model"].items() if k != "intro.weight"},
                      {**self.checkpoint["model"], "unexpected": torch.zeros(1)},
                      {**self.checkpoint["model"], "intro.weight": torch.zeros(1)}):
            with self.assertRaises(RuntimeError):
                self.save_load({**self.checkpoint, "model": state})


if __name__ == "__main__":
    unittest.main()
