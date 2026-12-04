import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import torch

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
import vietocr_scan_store as store


class CheckpointStoreTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "checkpoints"
        self.signature = "vocab+settings+data"

    def save(self, epoch, step, kind="epoch", value=None):
        state = {"value": torch.tensor(value if value is not None else step)}
        return store.save_checkpoint(self.root, state, self.signature, epoch, step, kind)

    def latest(self):
        return store.load_latest(self.root, self.signature)

    def test_completed_epochs_remain_and_epoch_wins_over_last_batch(self):
        self.assertIsNone(self.latest())
        first = self.save(1, 4)
        middle = self.save(2, 8, "step", 90)
        last = self.save(2, 8, "epoch", 99)
        self.assertEqual(len({first, middle, last}), 3)
        self.assertTrue(all(p.is_file() for p in (first, middle, last)))
        self.assertEqual(self.latest()["value"].item(), 99)

    def test_resume_discovers_commit_even_if_latest_update_was_interrupted(self):
        self.save(1, 4)
        pointer = self.root / "latest.json"
        stale = pointer.read_bytes()
        self.save(2, 8)
        pointer.write_bytes(stale)
        self.assertEqual(self.latest()["value"].item(), 8)
        pointer.write_bytes(b"{")
        self.assertEqual(self.latest()["value"].item(), 8)

    def test_partial_new_payload_and_same_size_corrupt_payload_fall_back(self):
        first = self.save(1, 4)
        newest = self.save(2, 8)
        # Corrupt bytes whilst preserving the length, and add an uncommitted payload.
        data = newest.read_bytes()
        newest.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        (self.root / "partial.pt").write_bytes(b"unfinished")
        with self.assertWarns(RuntimeWarning):
            self.assertEqual(self.latest()["value"].item(), 4)
        self.assertTrue(first.exists())
        # A repeat of the same logical step publishes a new immutable generation.
        retry = self.save(2, 8, value=18)
        self.assertNotEqual(retry, newest)
        self.assertEqual(self.latest()["value"].item(), 18)

    def test_bad_or_missing_commits_never_restart_a_previously_committed_run(self):
        path = self.save(1, 7)
        path.write_bytes(b"truncated")
        with self.assertWarns(RuntimeWarning), self.assertRaises(RuntimeError):
            self.latest()
        for marker in self.root.glob("*.commit.json"):
            marker.unlink()
        with self.assertRaises(RuntimeError):
            self.latest()

    def test_incompatible_signature_never_overwrites_or_falls_back(self):
        first = self.save(1, 4)
        with self.assertRaises(ValueError):
            store.load_latest(self.root, "different-data")
        with self.assertRaises(ValueError):
            store.save_checkpoint(self.root, {}, "different-data", 2, 8, "epoch")
        self.assertTrue(first.exists())

    def test_interruption_before_first_marker_can_restart(self):
        self.assertIsNone(self.latest())
        with mock.patch.object(store.torch, "save", side_effect=OSError("full disk")):
            with self.assertRaises(OSError):
                self.save(1, 2)
        self.assertIsNone(self.latest())

    def test_historical_checkpoint_can_be_loaded_by_epoch_for_best_export(self):
        first = self.save(1, 4)
        self.save(2, 8)
        saved = store.checkpoint_path(self.root, self.signature, 1, 4, "epoch")
        self.assertEqual(saved, first)
        self.assertEqual(store.load_checkpoint(saved, self.signature)["value"], 4)
        with self.assertRaises(FileNotFoundError):
            store.checkpoint_path(self.root, self.signature, 1, 1, "step")
        with self.assertRaises(ValueError):
            store.load_checkpoint(saved, "another run")

    def test_intermediate_checkpoints_keep_two_recent_commits_and_all_epochs(self):
        epoch = self.save(1, 4)
        self.save(1, 5, "step")
        self.save(1, 6, "step")
        newest = self.save(1, 7, "step")
        markers = list(self.root.glob("*.commit.json"))
        self.assertEqual(sum("-step-" in p.name for p in markers), 2)
        self.assertTrue(epoch.with_suffix(".commit.json").exists())
        self.assertEqual(store.load_latest(self.root, self.signature)["value"].item(), 7)
        self.assertTrue(newest.is_file())

    def test_invalid_input_cannot_publish_checkpoint(self):
        for epoch, step, kind in [(-1, 0, "epoch"), (1, -1, "step"), (1, 0, "../escape")]:
            with self.assertRaises(ValueError):
                self.save(epoch, step, kind)
        with self.assertRaises(ValueError):
            store.save_checkpoint(self.root, {"valid": True}, "", 1, 2, "epoch")
        with self.assertRaises(TypeError):
            store.save_checkpoint(self.root, "not a state", self.signature, 1, 2, "epoch")

    def test_new_runtime_claim_fences_writer_from_previous_runtime(self):
        self.save(1, 4)
        spec = importlib.util.spec_from_file_location("second_runtime", SRC / "vietocr_scan_store.py")
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        self.assertEqual(runtime.load_latest(self.root, self.signature)["value"].item(), 4)
        with self.assertRaises(RuntimeError):
            self.save(2, 8)
        runtime.save_checkpoint(self.root, {"value": 8}, self.signature, 2, 8, "epoch")
        self.assertEqual(self.latest()["value"], 8)


if __name__ == "__main__":
    unittest.main()
