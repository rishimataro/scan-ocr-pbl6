import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import vietocr_scan_train as trainer


class Vocab:
    pad = 0

    def encode(self, text):
        return [1, *[{"a": 4, "b": 5}[c] for c in text], 2]


class TinyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(6, 3)
        self.dropout = torch.nn.Dropout(0.3)
        self.head = torch.nn.Linear(3, 6)

    def forward(self, images, tokens, tgt_key_padding_mask):
        text = self.dropout(self.embedding(tokens.T))
        return self.head(text + images.mean((1, 2, 3))[:, None, None])


class TinyPredictor:
    def __init__(self):
        torch.manual_seed(13)
        self.model = TinyModel()
        self.config = {"dataset": {"image_height": 4, "image_min_width": 8, "image_max_width": 8}}
        self.device = "cpu"
        self.vocab = Vocab()

    def predict_batch(self, images):
        return ["a" for _ in images]


class TrainerTest(unittest.TestCase):
    def test_teacher_forcing_shifts_go_eos_and_masks_all_padding(self):
        tokens, labels, mask = trainer.teacher_forcing(Vocab(), ["aa", "b"], "cpu")
        self.assertEqual(tokens.tolist(), [[1, 1], [4, 5], [4, 0]])
        self.assertEqual(labels.tolist(), [[4, 4, 2], [5, 2, 0]])
        self.assertEqual(mask[1].tolist(), [0.0, 0.0, -float("inf")])

    def test_epoch_batches_cover_each_sample_and_do_not_consume_rng(self):
        groups = [[1, 2, 3, 4], [0]]
        initial = random.getstate()
        batches = trainer.epoch_batches(groups, 2, seed=42, epoch=3)
        self.assertEqual(sorted(i for batch in batches for i in batch), list(range(5)))
        self.assertEqual(random.getstate(), initial)
        self.assertEqual(batches, trainer.epoch_batches(groups, 2, seed=42, epoch=3))

    def test_interrupted_training_restores_optimizer_sampler_rng_and_finished_state(self):
        from PIL import Image
        from vietocr_scan_store import save_checkpoint

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rows = []
            for i, label in enumerate(["a", "b", "ba", "ab", "a"]):
                path = root / f"{i}.png"
                Image.new("RGB", (8, 4), (255, i * 30, 50)).save(path)
                rows.append(dict(id=str(i), group=str(i), path=str(path), text=label))
            val = [{**rows[0], "id": "val", "group": "val", "text": "b"}]
            args = dict(epochs=2, batch_size=2, checkpoint_minutes=0, lr=.003, seed=10, patience=3)
            full, resumed = TinyPredictor(), TinyPredictor()

            def stop_after_checkpoint(*args, **kwargs):
                path = save_checkpoint(*args, **kwargs)
                if kwargs["kind"] == "step" and kwargs["step"] == 1:
                    raise InterruptedError("simulated lost runtime")
                return path

            # Replace only the optional upstream image utilities in this CPU fixture.
            def transform(image, h, lo, hi):
                return torch.from_numpy(np.asarray(image).copy()).permute(2, 0, 1)[None].float() / 255

            with patch.object(trainer, "image_functions", return_value=(lambda w,h,*a:(8,4), transform)):
                complete = trainer.fit(full, rows, val, root / "full", "fixture", **args)
                with patch.object(trainer, "save_checkpoint", side_effect=stop_after_checkpoint):
                    with self.assertRaises(InterruptedError):
                        trainer.fit(resumed, rows, val, root / "restart", "fixture", **args)
                resumed = TinyPredictor()
                ended = trainer.fit(resumed, rows, val, root / "restart", "fixture", **args)
                for a, b in zip(full.model.parameters(), resumed.model.parameters()):
                    torch.testing.assert_close(a, b, rtol=0, atol=0)
                self.assertEqual(complete["steps"], ended["steps"])
                self.assertEqual(ended["global_step"], 6)
                self.assertTrue((root / "restart" / "best_scan.pth").is_file())
                self.assertTrue((root / "restart" / "metrics.json").is_file())
                self.assertEqual(trainer.fit(TinyPredictor(), rows, val, root / "restart", "fixture", **args), ended)
                changed = [{**rows[0], "text": "ab"}, *rows[1:]]
                with self.assertRaises(ValueError):
                    trainer.fit(TinyPredictor(), changed, val, root / "restart", "fixture", **args)


if __name__ == "__main__":
    unittest.main()
