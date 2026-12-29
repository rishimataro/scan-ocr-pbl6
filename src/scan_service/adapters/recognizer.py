"""Recognition adapter: the team's VietOCR Stage 3 only (FR-005), loaded through DeployedVietOCR (strict, SHA).

`fast=True` uses `greedy_decode`, which must reproduce vietocr translate() strings exactly (T019) and is
enabled in production only when configs/f03_profile.json recognizer.fast_decode is true with evidence.
Confidence = mean max-softmax probability of the emitted characters before EOS.
"""
from __future__ import annotations

from collections import defaultdict
import math

import numpy as np

SOS, EOS = 1, 2
SPECIAL_MAX = 3            # vocab ids 0..3 are pad/go/eos/mask
MAX_DECODE_LENGTH = 128    # same as src/deployed_vietocr.py
DECODE_TOGETHER = 16       # width groups decoded in one go


def _next_logits(language_model, tokens, memory, visible, cache):
    """LanguageTransformer.forward_decoder for the last position only. `cache` keeps each layer's keys and values."""
    import torch
    from torch.nn.functional import linear, scaled_dot_product_attention

    def project(attention, x, part):            # 0 query, 1 key, 2 value -> N x heads x T x size
        rows = slice(part * attention.embed_dim, (part + 1) * attention.embed_dim)
        out = linear(x, attention.in_proj_weight[rows], attention.in_proj_bias[rows])
        return out.unflatten(-1, (attention.num_heads, -1)).permute(1, 2, 0, 3)

    def attend(attention, x, keys, values, mask=None):
        out = scaled_dot_product_attention(project(attention, x, 0), keys, values, attn_mask=mask)
        return attention.out_proj(out.permute(2, 0, 1, 3).flatten(-2))
    last = tokens.shape[0] - 1
    x = language_model.embed_tgt(tokens[-1:]) * math.sqrt(language_model.d_model) + language_model.pos_enc.pe[last:last + 1]
    decoder = language_model.transformer.decoder
    for index, layer in enumerate(decoder.layers):          # post-norm layers, as nn.TransformerDecoderLayer.forward
        own, cross = layer.self_attn, layer.multihead_attn
        keys, values = project(own, x, 1), project(own, x, 2)
        if index in cache:
            old_keys, old_values, *seen = cache[index]
            keys, values = torch.cat([old_keys, keys], dim=2), torch.cat([old_values, values], dim=2)
        else:
            seen = project(cross, memory, 1), project(cross, memory, 2)
        cache[index] = keys, values, *seen
        x = layer.norm1(x + attend(own, x, keys, values))
        x = layer.norm2(x + attend(cross, x, *seen, mask=visible))
        x = layer.norm3(x + layer._ff_block(x))
    return language_model.fc(decoder.norm(x))[0]


def greedy_decode(model, batches, max_seq_length=MAX_DECODE_LENGTH):
    """Token-for-token equivalent of vietocr.tool.translate.translate (greedy), keeping tensors on device and the
    attention keys and values of the characters already read (translate() computes them again for every character).

    `batches`: image tensors, one per width. All their lines are decoded together; the padding that evens out their
    lengths is masked. Returns (tokens N x T numpy, probs N x T numpy) in input order."""
    import torch
    from torch.nn.functional import pad, softmax
    model.eval()
    with torch.inference_mode():
        memories = [model.transformer.forward_encoder(model.cnn(img)) for img in batches]
        longest = max(m.shape[0] for m in memories)
        memory = torch.cat([pad(m, (0, 0, 0, 0, 0, longest - m.shape[0])) for m in memories], dim=1)
        n, device = memory.shape[1], memory.device
        lengths = torch.tensor([m.shape[0] for m in memories for _ in range(m.shape[1])], device=device)
        visible = (torch.arange(longest, device=device) < lengths[:, None])[:, None, None]
        tokens = torch.full((1, n), SOS, dtype=torch.long, device=device)
        probs = [torch.ones(n, device=device)]
        finished = torch.zeros(n, dtype=torch.bool, device=device)
        length, cache = 0, {}
        while length <= max_seq_length and not bool(finished.all()):
            last = softmax(_next_logits(model.transformer, tokens, memory, visible, cache).float(), dim=-1)
            values, indices = torch.topk(last, 1, dim=-1)
            step = indices[:, 0]
            tokens = torch.cat([tokens, step[None, :]], dim=0)
            probs.append(values[:, 0])
            finished |= step == EOS
            length += 1
        return tokens.T.cpu().numpy(), torch.stack(probs, dim=1).cpu().numpy()


def sequence_confidence(tokens_row, probs_row):
    values = []
    for token, prob in zip(tokens_row[1:], probs_row[1:]):
        if token == EOS:
            break
        if token > SPECIAL_MAX:
            values.append(float(prob))
    return round(float(np.mean(values)), 4) if values else None


# TABLE-03, exploratory (15 demo pages, outputs/f03/table03/ab): VietOCR stops at a shadow edge inside a line, and
# the line pad pulls a neighbour into a curved line's box.
DARK_PAPER = 110          # grey level of the darkest paper in a crop below which its lighting is evened out
UNSURE, SURER = 0.9, 0.05  # an unsure read is tried without the pad and replaced only by a clearly surer one


def _even_light(crop):
    """BGR line crop -> the same crop, or its grey version divided by the paper brightness when it lies in shadow."""
    import cv2
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    paper = cv2.GaussianBlur(cv2.dilate(gray, np.ones((7, 7), np.uint8)), (0, 0), max(5, gray.shape[0] / 6))
    if np.percentile(paper, 5) >= DARK_PAPER:
        return crop
    return cv2.cvtColor(cv2.divide(gray, paper, scale=235), cv2.COLOR_GRAY2BGR)


class Recognizer:
    def __init__(self, device: str = 'cpu', fast_default: bool = False, batch: int = 16, deployed=None):
        if deployed is None:
            from deployed_vietocr import DeployedVietOCR
            deployed = DeployedVietOCR(device)
        self.deployed, self.device, self.batch, self.fast_default = deployed, device, batch, fast_default
        self.checkpoint_sha256 = deployed.checkpoint_sha256

    def _buckets(self, images):
        import torch
        from vietocr.tool.translate import process_image
        dataset = self.deployed.config['dataset']
        buckets = defaultdict(list)
        for index, image in enumerate(images):
            tensor = process_image(image.convert('RGB'), dataset['image_height'], dataset['image_min_width'],
                                   dataset['image_max_width'])
            buckets[tensor.shape[-1]].append((index, torch.as_tensor(tensor, dtype=torch.float32)))
        return buckets.values()

    def predict(self, images, fast: bool | None = None):
        """PIL images -> [(text, confidence|None)] in input order."""
        import torch
        from vietocr.tool.translate import translate
        fast = self.fast_default if fast is None else fast
        results = [('', None)] * len(images)
        model, vocab = self.deployed.model, self.deployed.vocab
        parts = [group[start:start + self.batch] for group in self._buckets(images)
                 for start in range(0, len(group), self.batch)]
        # lines of different widths go through the picture network apart but are decoded together
        step = DECODE_TOGETHER if fast else 1
        for start in range(0, len(parts), step):
            chosen = parts[start:start + step]
            batches = [torch.stack([tensor for _, tensor in part]).to(self.device) for part in chosen]
            if fast:
                tokens, probs = greedy_decode(model, batches)
                confidences = [sequence_confidence(t, p) for t, p in zip(tokens, probs)]
            else:
                with torch.inference_mode():
                    tokens, char_probs = translate(batches[0], model, max_seq_length=MAX_DECODE_LENGTH)
                confidences = [None if not math.isfinite(float(c)) else round(float(c), 4) for c in char_probs]
            texts = vocab.batch_decode(np.asarray(tokens).tolist())
            for (index, _), text, confidence in zip([item for part in chosen for item in part], texts, confidences):
                results[index] = (text, confidence)
        return results

    def read_boxes(self, img_bgr, boxes):
        """Crop each line box (long lines split like src/ocr_pipeline.recognize) -> [(text, confidence)]."""
        import cv2
        rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        return self._read_crops([rgb[y0:y1, x0:x1] for x0, y0, x1, y1 in boxes])

    def read_polys(self, img_bgr, polys, pad: float = 0.15, straighten: bool = False, retry_pad=None):
        """Perspective-crop each detected line polygon (padded, upright; see adapters/text_detector.poly_crop)
        -> [(text, confidence)]; boxes too small to read give ('', None).

        straighten (T092): a bent line is straightened inside its crop first (adapters/line_straighten).
        retry_pad (T094): a read with no letter or digit (VietOCR gives '-' for a nearly square one-character
        crop such as a table digit) is read once more with this wider pad; the new read replaces it only when
        it holds a letter or digit.
        TABLE-03: a crop on dark paper is read with its lighting evened out; an unsure read of three or more letters
        is tried without the pad (see UNSURE)."""
        import cv2
        from .text_detector import poly_crop
        from .line_straighten import straighten_line

        def crops_for(chosen, margin):
            out = []
            for poly in chosen:
                crop = poly_crop(img_bgr, poly, margin)
                if crop is not None:
                    crop = _even_light(crop)
                if crop is not None and straighten:
                    crop, _ = straighten_line(crop)
                out.append(None if crop is None else cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            return out
        crops = crops_for(polys, pad)
        result = self._read_crops(crops)
        letters = lambda text: sum(ch.isalnum() for ch in text)
        if retry_pad is not None:
            again = [k for k, (text, _c) in enumerate(result) if crops[k] is not None and not letters(text)]
            if again:
                for k, read in zip(again, self._read_crops(crops_for([polys[k] for k in again], retry_pad))):
                    if letters(read[0]):
                        result[k] = read
        unsure = [k for k, (text, c) in enumerate(result) if pad and c is not None and c < UNSURE and letters(text) >= 3]
        if unsure:
            for k, (text, c) in zip(unsure, self._read_crops(crops_for([polys[k] for k in unsure], 0.0))):
                if c is not None and c >= result[k][1] + SURER and letters(text) >= .8 * letters(result[k][0]):
                    result[k] = (text, c)
        return result

    def _read_crops(self, crops):
        """RGB line crops (None = skip) -> [(text, confidence)], splitting long lines into chunks."""
        from PIL import Image
        from ocr_pipeline import _chunks
        pieces, owner = [], []
        for index, crop in enumerate(crops):
            if crop is None or crop.size == 0:
                continue
            for chunk in _chunks(crop):
                pieces.append(Image.fromarray(np.ascontiguousarray(chunk)))
                owner.append(index)
        outputs = self.predict(pieces) if pieces else []
        texts, weights = [[] for _ in crops], [[] for _ in crops]
        for index, (text, confidence) in zip(owner, outputs):
            texts[index].append(text.strip())
            if confidence is not None and text.strip():
                weights[index].append((confidence, len(text.strip())))
        result = []
        for parts, scored in zip(texts, weights):
            confidence = (round(sum(c * n for c, n in scored) / sum(n for _, n in scored), 4) if scored else None)
            result.append((' '.join(p for p in parts if p), confidence))
        return result
