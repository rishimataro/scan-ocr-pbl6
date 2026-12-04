"""Hand-derived fixtures for the versioned F02 page scorer (no model/data access)."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import benchmark_metrics as metrics


def page(sample_id, text, group_id=None, source_doc_id=None):
    return {"sample_id": sample_id, "text": text,
            "group_id": group_id or sample_id,
            "source_doc_id": source_doc_id or sample_id}


class NormalizationTests(unittest.TestCase):
    def test_nfc_whitespace_and_leading_bom_only(self):
        self.assertEqual(metrics.normalize_text("\ufeff \tma\u0301\r\n\u00a0Việt\u2003! "), "má Việt !")
        self.assertEqual(metrics.normalize_text("A\ufeffB\u200bC"), "A\ufeffB\u200bC")
        self.assertEqual(metrics.normalize_text("\ufeff\ufeffA"), "\ufeffA")
        self.assertEqual(metrics.NORMALIZATION_VERSION, "vi-nfc-whitespace-v1")
        self.assertEqual(metrics.SCORER_VERSION, "page-ocr-v1")

    def test_preserves_case_numbers_punctuation_and_tone_placement(self):
        self.assertEqual(metrics.normalize_text("Hoà, 123!"), "Hoà, 123!")
        self.assertNotEqual(metrics.normalize_text("hoà"), metrics.normalize_text("hòa"))
        self.assertNotEqual(metrics.normalize_text("Má"), metrics.normalize_text("má"))
        self.assertNotEqual(metrics.normalize_text("má"), metrics.normalize_text("ma"))

    def test_rejects_non_strings(self):
        for value in (None, 1, [], b"abc"):
            with self.subTest(value=value), self.assertRaises(TypeError):
                metrics.normalize_text(value)


class EditCountTests(unittest.TestCase):
    def test_hand_derived_substitution_deletion_and_insertion(self):
        self.assertEqual(metrics.edit_counts("kitten", "sitting"), {
            "substitutions": 2, "deletions": 0, "insertions": 1,
            "reference_units": 6, "distance": 3})
        self.assertEqual(metrics.edit_counts(["a", "b"], ["a"]), {
            "substitutions": 0, "deletions": 1, "insertions": 0,
            "reference_units": 2, "distance": 1})
        self.assertEqual(metrics.edit_counts("", "abc")["insertions"], 3)
        self.assertEqual(metrics.edit_counts("abc", "")["deletions"], 3)
        self.assertEqual(metrics.edit_counts("", "")["distance"], 0)

    def test_tie_prefers_diagonal_substitution(self):
        result = metrics.edit_counts("ab", "ba")
        self.assertEqual((result["substitutions"], result["deletions"], result["insertions"]), (2, 0, 0))

    def test_long_unbalanced_input_has_exact_counts(self):
        result = metrics.edit_counts("a" * 20000, "a")
        self.assertEqual((result["distance"], result["deletions"]), (19999, 19999))

    def test_rejects_non_sequences(self):
        for left, right in ((None, "a"), ("a", 7), (iter("ab"), "a")):
            with self.subTest(left=left, right=right), self.assertRaises(TypeError):
                metrics.edit_counts(left, right)


class PageScoringTests(unittest.TestCase):
    def test_vietnamese_codepoint_scoring_and_whitespace_words(self):
        score = metrics.score_pages([page("p", "má")], {"p": "ma"})
        self.assertEqual((score["character_edits"], score["reference_characters"]), (1, 2))
        self.assertEqual(score["micro_cer"], .5)
        self.assertEqual(score["micro_wer"], 1)
        self.assertEqual(score["exact_match_rate"], 0)
        self.assertEqual(score["mean_ned"], .5)
        self.assertEqual(score["normalized_similarity"], .5)
        self.assertEqual(score["per_page"][0]["character_counts"]["substitutions"], 1)

    def test_tone_placement_remains_an_error(self):
        score = metrics.score_pages([page("p", "hoà")], {"p": "hòa"})
        self.assertEqual(score["character_edits"], 2)
        self.assertAlmostEqual(score["micro_cer"], 2 / 3)

    def test_missing_and_failed_pages_stay_in_denominator(self):
        refs = [page("a", "ab"), page("b", "c"), page("c", "def")]
        score = metrics.score_pages(refs, {"a": "ab", "b": None})
        self.assertEqual((score["character_edits"], score["reference_characters"]), (4, 6))
        self.assertAlmostEqual(score["micro_cer"], 4 / 6)
        self.assertEqual((score["missing_pages"], score["failed_pages"], score["empty_output_pages"]), (1, 1, 2))
        self.assertAlmostEqual(score["coverage"], 1 / 3)
        self.assertEqual([p["prediction_status"] for p in score["per_page"]], ["present", "failed", "missing"])
        self.assertEqual(len(score["per_page"]), 3)

    def test_blank_false_positives_count_in_corpus_numerator(self):
        refs = [page("a", "ab"), page("b", ""), page("c", " \n ")]
        score = metrics.score_pages(refs, {"a": "ab", "b": "XYZ", "c": ""})
        self.assertEqual(score["micro_cer"], 1.5)
        self.assertEqual(score["character_recognition_accuracy"], -.5)
        self.assertEqual(score["micro_wer"], 1)
        self.assertEqual(score["macro_page_cer"], 0)
        self.assertEqual((score["blank_pages"], score["blank_false_positive_pages"]), (2, 1))
        self.assertEqual((score["blank_false_positive_characters"], score["blank_false_positive_words"]), (3, 1))
        self.assertEqual(score["blank_page_accuracy"], .5)
        self.assertIsNone(score["per_page"][1]["cer"])
        self.assertEqual(score["per_page"][1]["cer_reason"], "zero_reference_characters")

    def test_all_blank_and_empty_population_are_explicitly_undefined(self):
        for refs, predictions in (([page("a", "")], {"a": "bad"}), ([], {})):
            with self.subTest(refs=refs):
                score = metrics.score_pages(refs, predictions)
                self.assertIsNone(score["micro_cer"])
                self.assertEqual(score["micro_cer_reason"], "zero_reference_characters")
                self.assertIsNone(score["micro_wer"])
                self.assertEqual(score["micro_wer_reason"], "zero_reference_words")
                self.assertIsNone(score["macro_page_cer"])
                self.assertIsNone(score["macro_document_cer"])
        empty = metrics.score_pages([], {})
        self.assertIsNone(empty["coverage"])
        self.assertIsNone(empty["exact_match_rate"])
        self.assertIsNone(empty["mean_ned"])

    def test_insertion_heavy_nonempty_page_is_unbounded(self):
        score = metrics.score_pages([page("a", "x")], {"a": "xyyyy"})
        self.assertEqual(score["micro_cer"], 4)
        self.assertEqual(score["mean_ned"], .8)

    def test_corpus_and_macro_page_document_metrics_are_distinct(self):
        refs = [page("a", "a", "g", "doc1"), page("b", "bbbbbbbbb", "g", "doc1"),
                page("c", "cc", "h", "doc2")]
        score = metrics.score_pages(refs, {"a": "", "b": "bbbbbbbbb", "c": "cc"})
        self.assertAlmostEqual(score["micro_cer"], 1 / 12)
        self.assertAlmostEqual(score["macro_page_cer"], 1 / 3)
        self.assertEqual(score["macro_document_cer"], .05)
        self.assertEqual((score["group_count"], score["source_doc_count"]), (2, 2))

    def test_normalized_exact_match_empty_output_and_no_mutation(self):
        refs = [page("p", "\ufeffma\u0301\n Việt"), page("q", "")]
        predictions = {"p": "má\tViệt", "q": " "}
        original = copy.deepcopy((refs, predictions))
        score = metrics.score_pages(refs, predictions)
        self.assertEqual(score["exact_match_rate"], 1)
        self.assertEqual(score["empty_output_pages"], 1)
        self.assertEqual(score["coverage"], 1)
        self.assertEqual((refs, predictions), original)
        for row in score["per_page"]:
            self.assertTrue({"sample_id", "group_id", "source_doc_id", "character_edits",
                             "reference_characters", "word_edits", "reference_words"} <= row.keys())
            self.assertTrue({"text", "reference", "prediction", "gt", "pred"}.isdisjoint(row))

    def test_duplicate_reference_and_unknown_prediction_ids_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            metrics.score_pages([page("a", "x"), page("a", "y")], {})
        with self.assertRaisesRegex(ValueError, "unknown"):
            metrics.score_pages([page("a", "x")], {"unexpected": "x"})

    def test_prediction_and_reference_types_rejected(self):
        for bad in ([], None, "x"):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                metrics.score_pages([page("a", "x")], bad)
        for bad in (3, [], {}, False):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                metrics.score_pages([page("a", "x")], {"a": bad})
        for field in ("sample_id", "group_id", "source_doc_id", "text"):
            malformed = {**page("a", "x"), field: 7}
            with self.subTest(field=field), self.assertRaises(TypeError):
                metrics.score_pages([malformed], {})
        with self.assertRaises(ValueError):
            metrics.score_pages([{"sample_id": "a"}], {})
        with self.assertRaises(TypeError):
            metrics.score_pages(["a"], {})
        with self.assertRaises(TypeError):
            metrics.score_pages({}, {})
        with self.assertRaises(ValueError):
            metrics.score_pages([{**page("a", "x"), "group_id": " "}], {})
        with self.assertRaises(TypeError):
            metrics.score_pages([], {3: "x"})


class BootstrapTests(unittest.TestCase):
    def test_seeded_cluster_bootstrap_includes_all_pages(self):
        refs = [page("a", "a", "g"), page("b", "bbb", "g"), page("c", "cc", "h")]
        rows = metrics.score_pages(refs, {"a": "", "b": "", "c": "cc"})["per_page"]
        original = copy.deepcopy(rows)
        first = metrics.bootstrap_cer(rows, replicates=2000, seed=42)
        self.assertEqual(first, metrics.bootstrap_cer(list(reversed(rows)), replicates=2000, seed=42))
        self.assertEqual(first["ci95"], [0, 1])
        self.assertEqual((first["group_count"], first["replicates"], first["seed"]), (2, 2000, 42))
        self.assertTrue(first["exploratory"])
        self.assertIsNone(first["reason"])
        self.assertEqual(first["zero_denominator_replicates"], 0)
        self.assertEqual(rows, original)

    def test_one_or_zero_groups_have_no_ci(self):
        for rows in ([], [{"group_id": "g", "character_edits": 0, "reference_characters": 1}]):
            with self.subTest(rows=rows):
                result = metrics.bootstrap_cer(rows)
                self.assertIsNone(result["ci95"])
                self.assertEqual(result["reason"], "fewer_than_two_groups")

    def test_zero_denominator_replicates_invalidate_ci_instead_of_dropping(self):
        rows = [{"group_id": "blank", "character_edits": 2, "reference_characters": 0},
                {"group_id": "text", "character_edits": 0, "reference_characters": 1}]
        result = metrics.bootstrap_cer(rows, replicates=2000, seed=42)
        self.assertIsNone(result["ci95"])
        self.assertEqual(result["reason"], "zero_denominator_replicates")
        self.assertGreater(result["zero_denominator_replicates"], 0)

    def test_ten_groups_are_not_labelled_exploratory(self):
        rows = [{"group_id": str(i), "character_edits": 0, "reference_characters": 1}
                for i in range(10)]
        result = metrics.bootstrap_cer(rows, replicates=20, seed=2)
        self.assertFalse(result["exploratory"])
        self.assertEqual(result["ci95"], [0, 0])

    def test_invalid_bootstrap_parameters_and_counts_rejected(self):
        for kwargs in ({"replicates": 0}, {"replicates": True}, {"replicates": 1.5}, {"seed": "42"}):
            with self.subTest(kwargs=kwargs), self.assertRaises((TypeError, ValueError)):
                metrics.bootstrap_cer([], **kwargs)
        for row in ({"group_id": "g", "character_edits": -1, "reference_characters": 1},
                    {"group_id": "g", "character_edits": 0, "reference_characters": "1"},
                    {"group_id": "g", "character_edits": True, "reference_characters": 1},
                    {"group_id": "g"}):
            with self.subTest(row=row), self.assertRaises((TypeError, ValueError)):
                metrics.bootstrap_cer([row])
        for pages in ({}, ["not a page"]):
            with self.subTest(pages=pages), self.assertRaises(TypeError):
                metrics.bootstrap_cer(pages)


class PairedDeltaTests(unittest.TestCase):
    def setUp(self):
        refs = [page("a", "a", "g"), page("b", "bbb", "g"), page("c", "cc", "h")]
        self.before = metrics.score_pages(refs, {})["per_page"]
        self.after = metrics.score_pages(refs, {"a": "a", "b": "bbb", "c": "cc"})["per_page"]

    def test_shared_cluster_resamples_report_candidate_minus_baseline(self):
        result = metrics.paired_delta_cer(self.before, list(reversed(self.after)), replicates=100)
        self.assertEqual(result["delta_cer"], -1)
        self.assertEqual(result["ci95"], [-1, -1])
        self.assertEqual(result["group_count"], 2)
        self.assertEqual(result, metrics.paired_delta_cer(self.before, self.after, replicates=100))

    def test_mismatched_pairs_rejected(self):
        for altered in (self.after[:-1], self.after + self.after[:1],
                        [{**self.after[0], "group_id": "different"}] + self.after[1:],
                        [{**self.after[0], "reference_characters": 5}] + self.after[1:]):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                metrics.paired_delta_cer(self.before, altered)

    def test_all_blank_paired_delta_has_no_point_estimate_or_ci(self):
        before = metrics.score_pages([page("a", ""), page("b", "")], {})["per_page"]
        after = metrics.score_pages([page("a", ""), page("b", "")], {"a": "x"})["per_page"]
        result = metrics.paired_delta_cer(before, after, replicates=10)
        self.assertIsNone(result["delta_cer"])
        self.assertIsNone(result["ci95"])
        self.assertEqual(result["zero_denominator_replicates"], 10)


if __name__ == "__main__":
    unittest.main()
