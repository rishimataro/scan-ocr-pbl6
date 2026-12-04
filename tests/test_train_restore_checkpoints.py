import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from restore_model import build_model
from train_restore import PairStream, Pairs


class TrainCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        for split in ("train", "val"):
            for kind in ("inp", "gt"):
                directory = self.data / split / kind
                directory.mkdir(parents=True)
                cv2.imwrite(str(directory / "sample.png"), np.full((16, 16, 3), 128, np.uint8))
        self.init = self.root / "init.pt"
        model = build_model("nafnet", 2)
        torch.save({"model": model.state_dict(), "arch": "nafnet", "width": 2}, self.init)
        self.out = self.root / "run"

    def run_train(self, *extra):
        env = {**os.environ, "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "PYTHONUTF8": "1"}
        return subprocess.run([
            sys.executable, str(ROOT / "src" / "train_restore.py"), "--data", str(self.data),
            "--out", str(self.out), "--width", "2", "--iters", "1", "--bs", "1",
            "--crop", "16", "--eval-every", "1", "--num-workers", "0", *extra,
        ], capture_output=True, text=True, encoding="utf-8", env=env, timeout=90)

    def test_finetune_retains_step_snapshot_with_training_state_and_resume(self):
        result = self.run_train("--init-ckpt", str(self.init), "--keep-step-checkpoints")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        checkpoint = torch.load(self.out / "checkpoints" / "step_00000001.pt", map_location="cpu", weights_only=False)
        self.assertEqual(checkpoint["iter"], 1)
        self.assertTrue({"model", "opt", "sched", "scaler", "rng_state", "config"}.issubset(checkpoint))
        self.assertTrue((self.out / "best.pt").exists())
        self.assertTrue((self.out / "last.pt").exists())
        config = (self.out / "config.json").read_bytes()
        result = self.run_train("--resume", "--keep-step-checkpoints")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.out / "config.json").read_bytes(), config)
        self.assertEqual(len((self.out / "log.jsonl").read_text().splitlines()), 1)

    def test_zero_learning_rate_preserves_initial_checkpoint_weights(self):
        result = self.run_train("--init-ckpt", str(self.init), "--lr", "0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        initial = torch.load(self.init, map_location="cpu", weights_only=True)["model"]
        trained = torch.load(self.out / "best.pt", map_location="cpu", weights_only=True)["model"]
        self.assertTrue(all(torch.equal(initial[k], trained[k]) for k in initial))

    def test_resume_from_step_one_completes_step_two(self):
        result = self.run_train("--init-ckpt", str(self.init), "--keep-step-checkpoints", "--iters", "2")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        first_run = self.out
        self.out = self.root / "interrupted"
        self.out.mkdir()
        shutil.copy(first_run / "checkpoints" / "step_00000001.pt", self.out / "last.pt")
        shutil.copy(first_run / "config.json", self.out / "config.json")
        (self.out / "log.jsonl").write_text((first_run / "log.jsonl").read_text().splitlines()[0] + "\n")
        result = self.run_train("--resume", "--keep-step-checkpoints", "--iters", "2")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        resumed = torch.load(self.out / "last.pt", map_location="cpu", weights_only=False)
        self.assertEqual(resumed["iter"], 2)
        self.assertTrue((self.out / "checkpoints" / "step_00000002.pt").exists())
        self.assertEqual(len((self.out / "log.jsonl").read_text().splitlines()), 2)
        # Simulate power loss after step 2 snapshot was written but before last.pt was updated.
        shutil.copy(first_run / "checkpoints" / "step_00000001.pt", self.out / "last.pt")
        result = self.run_train("--resume", "--keep-step-checkpoints", "--iters", "2")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("resume từ vòng 2", result.stdout)

    def test_synthetic_blur_mode_preserves_gray_and_blurs_edges(self):
        gray = (np.indices((32, 32)).sum(axis=0) % 2 * 255).astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        stream = PairStream([Pairs([(None, image)])], [1.0], 32, 1.0, 12, blur_only=True)
        observed, target = next(iter(stream))
        self.assertTrue(torch.equal(observed[0], observed[1]))
        self.assertTrue(torch.equal(observed[1], observed[2]))
        self.assertLess(observed.std().item(), target.std().item() * 0.9)

    def test_init_checkpoint_with_wrong_architecture_is_rejected(self):
        result = self.run_train("--init-ckpt", str(ROOT / "models" / "retrain" / "m4_nafnet_all" / "best.pt"))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.out / "last.pt").exists())

    def test_resume_without_checkpoint_fails(self):
        result = self.run_train("--resume")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.out / "last.pt").exists())

    def test_existing_run_is_never_silently_restarted(self):
        self.out.mkdir()
        config = self.out / "config.json"
        config.write_text(json.dumps({"valuable": True}), encoding="utf-8")
        result = self.run_train("--init-ckpt", str(self.init))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(config.read_text(encoding="utf-8")), {"valuable": True})


if __name__ == "__main__":
    unittest.main()
