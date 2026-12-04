from copy import deepcopy

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dataset_leakage import leakage_report


def sample(ident, split="test", **updates):
    return {
        "sample_id": ident, "source_doc_id": f"doc-{ident}", "source_verified": True,
        "source_evidence": "Synthetic fixture source receipt",
        "group_id": f"group-{ident}", "page_id": f"page-{ident}", "split": split,
        "task": "page_ocr", "image": {"path": f"{ident}.png", "size_bytes": 1,
        "sha256": (ident.encode().hex() * 64)[:64]}, "reference": None,
        "annotation": {"kind": "manual", "status": "double_reviewed", "label_sha256": "a" * 64},
        "rights": {"status": "approved", "evidence": "fixture consent"}, **updates,
    }


def manifest(*samples, edges=None, **updates):
    return {"schema_version": "1.0.0", "dataset_id": "fixture", "dataset_version": "1",
            "data_kind": "real", "purpose": "independent_test", "training_exposure": "unexposed",
            "samples": list(samples), "duplicate_edges": edges or [], **updates}


def test_confirmed_edges_and_source_groups_form_transitive_components():
    a = sample("a", "train")
    b = sample("b", "val", source_doc_id="doc-a")
    c = sample("c", "test")
    report = leakage_report(manifest(a, b, c, edges=[
        {"a": "b", "b": "c", "kind": "pixel_sha256", "status": "confirmed"}]))
    assert report["passed"] is False
    assert len(set(report["component_by_sample"].values())) == 1
    assert report["cross_split_components"][0]["sample_ids"] == ["a", "b", "c"]


def test_derived_group_variants_may_not_cross_split():
    report = leakage_report(manifest(sample("a", "train"), sample("b", group_id="group-a")))
    assert report["cross_split_components"]


def test_local_page_id_reuse_across_different_documents_does_not_merge():
    report = leakage_report(manifest(
        sample("a", "train", page_id="1"), sample("b", "test", page_id="1")))
    assert not report["cross_split_components"]
    assert len(set(report["component_by_sample"].values())) == 2


def test_raw_and_decoded_hash_duplicates_link_across_splits():
    report = leakage_report(manifest(sample("a", "train"), sample("b", image={
        "path": "b.png", "size_bytes": 1, "sha256": "61" * 32})))
    assert report["cross_split_components"]


def test_phash_and_text_candidates_require_review_without_automatic_union():
    a, b = sample("a", "train"), sample("b")
    a["image"]["phash"], b["image"]["phash"] = "0" * 16, "0000000000000001"
    a["text_fingerprint"] = b["text_fingerprint"] = "b" * 64
    report = leakage_report(manifest(a, b))
    assert not report["cross_split_components"]
    assert {e["kind"] for e in report["unresolved_duplicate_candidates"]} == {"phash", "text"}
    assert report["independent_eligible"] is False


def test_unknown_source_rights_and_training_exposure_block_independence():
    report = leakage_report(manifest(sample("a", source_doc_id=None, source_verified=False,
        rights={"status": "unknown", "evidence": None}), training_exposure="exposed"))
    assert report["unknown_source_samples"] == ["a"]
    assert report["independent_eligible"] is False
    assert report["blockers"]


def test_manual_reviewed_permitted_unexposed_real_test_can_pass_without_mutation():
    original = manifest(sample("a"))
    before = deepcopy(original)
    report = leakage_report(original)
    assert report["passed"] is True
    assert report["independent_eligible"] is True
    assert original == before


def test_candidate_screening_limits_fail_closed():
    records = [sample(c, image={"path": f"{c}.png", "size_bytes": 1,
        "sha256": c * 64, "phash": "0" * 16}) for c in "abc"]
    report = leakage_report(manifest(*records), max_phash_comparisons=1)
    assert report["candidate_screening_complete"] is False
    assert report["independent_eligible"] is False


def test_rejected_candidates_are_not_reopened_by_automatic_screening():
    a, b = sample("a"), sample("b")
    a["image"]["phash"] = b["image"]["phash"] = "0" * 16
    report = leakage_report(manifest(a, b, edges=[
        {"a": "a", "b": "b", "kind": "phash", "status": "rejected"}]))
    assert not report["unresolved_duplicate_candidates"]


def test_duplicate_sample_ids_rejected():
    with unittest.TestCase().assertRaises(ValueError):
        leakage_report(manifest(sample("a"), sample("a")))


def test_shared_reference_pixels_link_differently_degraded_inputs():
    reference = {"path": "hr.png", "size_bytes": 1, "sha256": "0" * 64,
                 "pixel_sha256": "f" * 64}
    other = {"path": "hr-reencoded.png", "size_bytes": 2, "sha256": "1" * 64,
             "pixel_sha256": "f" * 64}
    report = leakage_report(manifest(sample("a", "train", reference=reference),
                                      sample("b", reference=other)))
    assert report["cross_split_components"]


def test_confirmed_same_source_avoids_spending_phash_comparison_budget():
    records = [sample(c, source_doc_id="shared", image={"path": f"{c}.png", "size_bytes": 1,
        "sha256": c * 64, "phash": "0" * 16}) for c in "abc"]
    report = leakage_report(manifest(*records), max_phash_comparisons=1)
    assert report["phash_comparisons"] == 0
    assert report["candidate_screening_complete"] is True


def test_rejected_text_pair_does_not_resolve_unreviewed_other_pair():
    records = [sample(c, text_fingerprint="f" * 64) for c in "abc"]
    report = leakage_report(manifest(*records, edges=[
        {"a": "a", "b": c, "kind": "text", "status": "rejected"} for c in "bc"]))
    assert [(e["a"], e["b"]) for e in report["unresolved_duplicate_candidates"]] == [("b", "c")]


def test_text_candidate_output_cap_marks_screening_incomplete():
    records = [sample(c, text_fingerprint="f" * 64) for c in "abc"]
    report = leakage_report(manifest(*records), max_candidate_edges=1)
    assert len(report["unresolved_duplicate_candidates"]) == 1
    assert report["candidate_screening_complete"] is False


def load_tests(loader, suite, pattern):
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            suite.addTest(unittest.FunctionTestCase(test))
    return suite
