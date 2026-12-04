"""Verified local VietOCR deployment, using the retained Stage 3 preprocessing."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path


MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "ocr" / "esp32_stage4"
MAX_DECODE_LENGTH = 128


class DeployedVietOCR:
    """Predictor-compatible interface; never downloads or falls back to base weights."""

    def __init__(self, device: str = "cpu", model_dir: Path = MODEL_DIR):
        import torch
        from vietocr.tool.config import Cfg
        from vietocr.tool.translate import build_model

        torch.set_num_threads(4)
        weights = model_dir / "best_vietocr.pth"
        config_path = model_dir / "config_stage3_inference.yml"
        metrics_path = model_dir / "best_validation_metrics.json"
        for path in (weights, config_path, metrics_path):
            if not path.is_file():
                raise FileNotFoundError(f"Thiếu artifact VietOCR đã triển khai: {path}")
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        with weights.open("rb") as stream:
            actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual_hash != metrics.get("checkpoint_sha256"):
            raise ValueError("Checkpoint VietOCR không khớp SHA-256 trong metrics.")
        config = Cfg.load_config_from_file(str(config_path))
        config["device"] = device
        config["cnn"]["pretrained"] = False
        config["weights"] = str(weights)
        config["predictor"]["beamsearch"] = False
        if int(config["dataset"]["image_max_width"]) != 768:
            raise ValueError("Deployment yêu cầu cấu hình Stage 3 rộng tối đa 768 px.")
        self.config, self.device = config, device
        self.model, self.vocab = build_model(config)
        self.model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True), strict=True)
        self.model.eval()
        self.checkpoint_sha256 = actual_hash

    def predict_batch(self, images):
        import torch
        from vietocr.tool.translate import process_image, translate

        dataset = self.config["dataset"]
        buckets = defaultdict(list)
        for index, image in enumerate(images):
            tensor = process_image(image.convert("RGB"), dataset["image_height"],
                                   dataset["image_min_width"], dataset["image_max_width"])
            tensor = torch.as_tensor(tensor, dtype=torch.float32)
            buckets[tensor.shape[-1]].append((index, tensor))
        predictions = [""] * len(images)
        with torch.inference_mode():
            for group in buckets.values():
                batch = torch.stack([tensor for _, tensor in group]).to(self.device)
                tokens, _ = translate(batch, self.model, max_seq_length=MAX_DECODE_LENGTH)
                for (index, _), text in zip(group, self.vocab.batch_decode(tokens.tolist())):
                    predictions[index] = text
        return predictions
