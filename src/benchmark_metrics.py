"""Versioned OCR page metrics for EXPERIMENT_SPEC 13.4–13.6.

Pure, standard-library scoring: no dataset, model or filesystem access. Historical
``vietocr_scan_eval`` tone equivalences deliberately do not apply to this protocol.
Characters are NFC Unicode code points, including normalized spaces; words are
whitespace tokens, not Vietnamese linguistic word segmentation.
"""
from __future__ import annotations

import random
import re
import unicodedata
from collections.abc import Sequence

NORMALIZATION_VERSION = "vi-nfc-whitespace-v1"
SCORER_VERSION = "page-ocr-v1"


def normalize_text(text: str) -> str:
    """NFC, remove one initial encoding BOM, collapse Unicode whitespace, trim.

    Case, punctuation, digits, diacritics, tone placement, internal BOMs and
    zero-width characters remain significant. CR/LF are whitespace as well.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    normalized = unicodedata.normalize("NFC", text)
    if normalized.startswith("\ufeff"):
        normalized = normalized[1:]
    return re.sub(r"\s+", " ", normalized).strip()


def edit_counts(reference: Sequence, prediction: Sequence) -> dict:
    """Minimum Levenshtein counts in O(len(prediction)) working memory.

    Equal-cost transitions prefer diagonal (match/substitution), then deletion,
    then insertion, at every DP cell. Counts follow that deterministic optimal
    path; they are not separate independent minima. Time is O(N*M).
    """
    if not isinstance(reference, Sequence) or not isinstance(prediction, Sequence):
        raise TypeError("reference and prediction must be sequences")
    # Each cell stores (distance, substitutions, deletions, insertions).
    previous = [(j, 0, 0, j) for j in range(len(prediction) + 1)]
    for i, expected in enumerate(reference, 1):
        current = [(i, 0, i, 0)]
        for j, actual in enumerate(prediction, 1):
            diagonal, above, left = previous[j - 1], previous[j], current[-1]
            mismatch = int(expected != actual)
            options = ((diagonal[0] + mismatch, diagonal[1] + mismatch, diagonal[2], diagonal[3]),
                       (above[0] + 1, above[1], above[2] + 1, above[3]),
                       (left[0] + 1, left[1], left[2], left[3] + 1))
            current.append(min(options, key=lambda item: item[0]))
        previous = current
    distance, substitutions, deletions, insertions = previous[-1]
    return {"substitutions": substitutions, "deletions": deletions, "insertions": insertions,
            "reference_units": len(reference), "distance": distance}


def _nonempty_string(value, field):
    if not isinstance(value, str):
        raise TypeError(f"{field} must be a string")
    if not value.strip():
        raise ValueError(f"{field} must not be empty")
    return value


def _validate_references(references, predictions):
    if not isinstance(references, list) or not isinstance(predictions, dict):
        raise TypeError("references must be a list and predictions must be a dict")
    seen = set()
    for row in references:
        if not isinstance(row, dict):
            raise TypeError("each reference must be a dict")
        if not {"sample_id", "group_id", "source_doc_id", "text"} <= row.keys():
            raise ValueError("reference is missing required fields")
        for key in ("sample_id", "group_id", "source_doc_id"):
            _nonempty_string(row[key], key)
        if not isinstance(row["text"], str):
            raise TypeError("reference text must be a string")
        if row["sample_id"] in seen:
            raise ValueError("duplicate reference sample_id")
        seen.add(row["sample_id"])
    for sample_id, text in predictions.items():
        _nonempty_string(sample_id, "prediction sample_id")
        if sample_id not in seen:
            raise ValueError("unknown prediction sample_id")
        if text is not None and not isinstance(text, str):
            raise TypeError("prediction must be a string or None")


def _page_score(reference, predictions):
    sample_id = reference["sample_id"]
    prediction = predictions.get(sample_id)
    status = "missing" if sample_id not in predictions else "failed" if prediction is None else "present"
    expected = normalize_text(reference["text"])
    actual = normalize_text(prediction if prediction is not None else "")
    chars = edit_counts(expected, actual)
    words = edit_counts(expected.split(), actual.split())
    return {"sample_id": sample_id, "group_id": reference["group_id"],
            "source_doc_id": reference["source_doc_id"], "prediction_status": status,
            "output_empty": not actual, "blank_reference": not expected,
            "character_counts": chars, "word_counts": words,
            "character_edits": chars["distance"], "reference_characters": len(expected),
            "prediction_characters": len(actual), "word_edits": words["distance"],
            "reference_words": words["reference_units"], "prediction_words": len(actual.split()),
            "cer": chars["distance"] / len(expected) if expected else None,
            "cer_reason": None if expected else "zero_reference_characters",
            "wer": words["distance"] / words["reference_units"] if words["reference_units"] else None,
            "wer_reason": None if words["reference_units"] else "zero_reference_words",
            "ned": chars["distance"] / max(len(expected), len(actual), 1),
            "exact_match": expected == actual}


def _mean(values):
    return sum(values) / len(values) if values else None


def score_pages(references: list[dict], predictions: dict[str, str | None]) -> dict:
    """Score every reference in order, preserving failed/missing pages as empty.

    Prediction mappings cannot represent duplicate keys: reject duplicate IDs
    when parsing prediction records before constructing this mapping. Unknown
    prediction IDs and duplicate reference IDs fail closed here. Coverage means
    supplied, non-None predictions, including successful empty outputs. Failure
    and blank counts are reported separately. Per-page output contains no text.
    """
    _validate_references(references, predictions)
    pages = [_page_score(row, predictions) for row in references]
    edits = sum(row["character_edits"] for row in pages)
    chars = sum(row["reference_characters"] for row in pages)
    word_edits = sum(row["word_edits"] for row in pages)
    words = sum(row["reference_words"] for row in pages)
    cer, wer = edits / chars if chars else None, word_edits / words if words else None
    documents = {}
    for row in pages:
        old = documents.get(row["source_doc_id"], (0, 0))
        documents[row["source_doc_id"]] = (old[0] + row["character_edits"], old[1] + row["reference_characters"])
    blanks = [row for row in pages if row["blank_reference"]]
    false_positives = [row for row in blanks if not row["output_empty"]]
    ned = _mean([row["ned"] for row in pages])
    return {"normalization_version": NORMALIZATION_VERSION, "scorer_version": SCORER_VERSION,
            "page_count": len(pages), "group_count": len({row["group_id"] for row in pages}),
            "source_doc_count": len(documents), "character_edits": edits, "reference_characters": chars,
            "word_edits": word_edits, "reference_words": words, "micro_cer": cer, "micro_wer": wer,
            "micro_cer_reason": None if chars else "zero_reference_characters",
            "micro_wer_reason": None if words else "zero_reference_words",
            "character_recognition_accuracy": 1 - cer if cer is not None else None,
            "word_recognition_accuracy": 1 - wer if wer is not None else None,
            "macro_page_cer": _mean([row["cer"] for row in pages if row["cer"] is not None]),
            "macro_document_cer": _mean([error / count for error, count in documents.values() if count]),
            "exact_match_rate": _mean([row["exact_match"] for row in pages]),
            "mean_ned": ned, "normalized_similarity": 1 - ned if ned is not None else None,
            "coverage": _mean([row["prediction_status"] == "present" for row in pages]),
            "missing_pages": sum(row["prediction_status"] == "missing" for row in pages),
            "failed_pages": sum(row["prediction_status"] == "failed" for row in pages),
            "empty_output_pages": sum(row["output_empty"] for row in pages),
            "blank_pages": len(blanks), "blank_false_positive_pages": len(false_positives),
            "blank_false_positive_characters": sum(row["prediction_characters"] for row in blanks),
            "blank_false_positive_words": sum(row["prediction_words"] for row in blanks),
            "blank_page_accuracy": 1 - len(false_positives) / len(blanks) if blanks else None,
            "per_page": pages}


def _nonnegative_integer(value, field):
    if type(value) is not int:
        raise TypeError(f"{field} must be an integer")
    if value < 0:
        raise ValueError(f"{field} must be nonnegative")
    return value


def _cluster_totals(per_page):
    if not isinstance(per_page, list):
        raise TypeError("per_page must be a list")
    groups = {}
    for row in per_page:
        if not isinstance(row, dict):
            raise TypeError("each page must be a dict")
        if not {"group_id", "character_edits", "reference_characters"} <= row.keys():
            raise ValueError("page is missing bootstrap fields")
        group = _nonempty_string(row["group_id"], "group_id")
        edits = _nonnegative_integer(row["character_edits"], "character_edits")
        chars = _nonnegative_integer(row["reference_characters"], "reference_characters")
        old = groups.get(group, (0, 0))
        groups[group] = (old[0] + edits, old[1] + chars)
    return groups


def _quantile(sorted_values, fraction):
    index = (len(sorted_values) - 1) * fraction
    lower = int(index)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (index - lower)


def _bootstrap(groups, replicates, seed):
    _nonnegative_integer(replicates, "replicates")
    if replicates < 1:
        raise ValueError("replicates must be positive")
    if type(seed) is not int:
        raise TypeError("seed must be an integer")
    result = {"ci95": None, "group_count": len(groups), "replicates": replicates,
              "seed": seed, "reason": None, "exploratory": len(groups) < 10,
              "zero_denominator_replicates": 0}
    if len(groups) < 2:
        return {**result, "reason": "fewer_than_two_groups"}
    population = [groups[key] for key in sorted(groups)]
    rng = random.Random(seed)
    estimates = []
    zeros = 0
    for _ in range(replicates):
        draw = [population[rng.randrange(len(population))] for _ in population]
        edits, chars = sum(row[0] for row in draw), sum(row[1] for row in draw)
        if chars:
            estimates.append(edits / chars)
        else:
            zeros += 1
    if zeros:
        return {**result, "reason": "zero_denominator_replicates", "zero_denominator_replicates": zeros}
    estimates.sort()
    return {**result, "ci95": [_quantile(estimates, .025), _quantile(estimates, .975)]}


def bootstrap_cer(per_page: list[dict], replicates: int = 2000, seed: int = 42) -> dict:
    """Percentile 95% CI from whole group_id clusters, sorted before seeded draws.

    A group may join related source documents; all their pages/variants stay
    together. Fewer than 10 groups are exploratory. Any sampled zero-reference
    corpus makes the CI unavailable; such replicates are never silently dropped.
    Quantiles use linear interpolation at (replicates-1)*p.
    """
    return _bootstrap(_cluster_totals(per_page), replicates, seed)


def _paired_index(pages):
    _cluster_totals(pages)
    indexed = {}
    for row in pages:
        sample_id = _nonempty_string(row.get("sample_id"), "sample_id")
        if sample_id in indexed:
            raise ValueError("duplicate paired sample_id")
        indexed[sample_id] = row
    return indexed


def paired_delta_cer(per_page_a: list[dict], per_page_b: list[dict],
                     replicates: int = 2000, seed: int = 42) -> dict:
    """Candidate B minus baseline A micro CER, using identical cluster draws.

    IDs, group IDs and reference denominators must match; optional source/word
    metadata must match too. Reference text identity is guaranteed by the locked
    benchmark manifest, since sanitized page records intentionally omit text.
    """
    before, after = _paired_index(per_page_a), _paired_index(per_page_b)
    if before.keys() != after.keys():
        raise ValueError("paired sample IDs must match")
    groups = {}
    for sample_id, first in before.items():
        second = after[sample_id]
        for field in ("group_id", "reference_characters", "source_doc_id", "reference_words"):
            if first.get(field) != second.get(field):
                raise ValueError(f"paired {field} must match")
        group = first["group_id"]
        old = groups.get(group, (0, 0))
        groups[group] = (old[0] + second["character_edits"] - first["character_edits"],
                         old[1] + first["reference_characters"])
    total_edits = sum(row[0] for row in groups.values())
    total_chars = sum(row[1] for row in groups.values())
    return {**_bootstrap(groups, replicates, seed),
            "delta_cer": total_edits / total_chars if total_chars else None}
