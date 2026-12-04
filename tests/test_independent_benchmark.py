"""End-to-end locked metadata/GT/prediction scoring using synthetic fixtures."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ground_truth import fixture, write_review


class IndependentBenchmarkTests(unittest.TestCase):
    def setUp(self):
        from ground_truth import prepare_reviews, finalize_reviews
        from benchmark_lock import freeze_benchmark
        from dataset_contracts import write_json_new
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / 'data'
        self.data.mkdir()
        self.bundle = self.root / 'bundle'
        self.manifest = fixture(self.data)
        prepare_reviews(self.manifest, self.bundle, self.data)
        write_review(self.bundle / 'review_a.csv', 'fixture-reader-a', text='má')
        write_review(self.bundle / 'review_b.csv', 'fixture-reader-b', text='má')
        write_json_new(self.bundle / 'gold.json', finalize_reviews(self.manifest, self.bundle, self.data))
        self.lock_path = self.bundle / 'benchmark.lock.json'
        self.lock = freeze_benchmark(self.bundle / 'manifest.json', self.bundle / 'gold.json',
                                     self.data, self.lock_path)
        self.predictions = {
            'schema_version': '1.0.0', 'protocol': 'P3', 'scorer_version': 'page-ocr-v1',
            'normalization_version': 'vi-nfc-whitespace-v1',
            'manifest_digest': self.lock['manifest_digest'],
            'lock_sha256': hashlib.sha256(self.lock_path.read_bytes()).hexdigest(),
            'run_id': 'fixture-run', 'arm_id': 'fixture-ocr',
            'model_refs': {'fixture-recognizer': '0' * 64},
            'config_sha256': '1' * 64, 'code_revision': 'synthetic-fixture',
            'text_stage': 'raw_before_review',
            'predictions': [{'sample_id': 'page-1', 'text': 'ma', 'status': 'ok', 'elapsed_seconds': .1}]}
        self.prediction_path = self.root / 'predictions.json'

    def score(self, predictions=None, baseline=None):
        from independent_benchmark import run_benchmark
        self.prediction_path.write_text(json.dumps(predictions or self.predictions), 'utf-8')
        return run_benchmark(self.lock_path, self.data, self.prediction_path,
                             baseline_predictions_path=baseline)

    def test_fixture_result_cannot_be_claimed_as_independent_real_accuracy(self):
        result = self.score()
        self.assertEqual(result['metrics']['micro_cer'], .5)
        self.assertEqual(result['classification'], 'synthetic_fixture')
        self.assertFalse(result['acceptance']['independent_real_claim_eligible'])
        self.assertFalse(result['model_execution_verified'])
        self.assertEqual(result['uncertainty']['group_count'], 1)
        self.assertIsNone(result['uncertainty']['ci95'])
        self.assertNotIn('má', json.dumps(result, ensure_ascii=False))

    def test_missing_and_failed_pages_keep_full_denominator(self):
        for predictions, expected_missing, expected_failed in [([], 1, 0),
                ([{'sample_id': 'page-1', 'text': None, 'status': 'failed', 'elapsed_seconds': None}], 0, 1)]:
            document = {**self.predictions, 'predictions': predictions}
            result = self.score(document)['metrics']
            self.assertEqual(result['micro_cer'], 1)
            self.assertEqual(result['reference_characters'], 2)
            self.assertEqual((result['missing_pages'], result['failed_pages']), (expected_missing, expected_failed))

    def test_duplicate_unknown_prediction_ids_and_wrong_bindings_fail(self):
        bads = []
        duplicate = copy.deepcopy(self.predictions)
        duplicate['predictions'] *= 2
        bads.append(duplicate)
        unknown = copy.deepcopy(self.predictions)
        unknown['predictions'][0]['sample_id'] = 'other-page'
        bads.append(unknown)
        for field in ['lock_sha256', 'manifest_digest']:
            bads.append({**self.predictions, field: 'f' * 64})
        bads.append({**self.predictions, 'text_stage': 'user_corrected'})
        for bad in bads:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.score(bad)

    def test_frozen_image_change_blocks_scoring(self):
        (self.data / 'page.png').write_bytes(b'changed image')
        with self.assertRaises(ValueError):
            self.score()

    def test_paired_baseline_uses_same_locked_population(self):
        baseline = self.root / 'baseline.json'
        before = copy.deepcopy(self.predictions)
        before['predictions'][0]['text'] = 'xx'
        baseline.write_text(json.dumps(before), 'utf-8')
        result = self.score(baseline=baseline)
        self.assertEqual(result['paired_comparison']['delta_cer'], -.5)

    def test_preregistered_arm_must_match_config_model_and_code(self):
        from benchmark_lock import freeze_benchmark
        second = self.bundle / 'registered.lock.json'
        experiment = {'arms': {'fixture-ocr': {'model_refs': self.predictions['model_refs'],
                                               'config_sha256': self.predictions['config_sha256'],
                                               'code_revision': self.predictions['code_revision']}}}
        self.lock = freeze_benchmark(self.bundle / 'manifest.json', self.bundle / 'gold.json',
                                     self.data, second, experiment=experiment)
        self.lock_path = second
        self.predictions['lock_sha256'] = hashlib.sha256(second.read_bytes()).hexdigest()
        self.score()
        for field, wrong in [('arm_id', 'not-preregistered'), ('config_sha256', '2' * 64),
                              ('code_revision', 'other-code'), ('model_refs', {'different': '3' * 64})]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.score({**self.predictions, field: wrong})

    def test_gold_raw_text_is_normalized_exactly_once(self):
        from ground_truth import prepare_reviews, finalize_reviews
        from benchmark_lock import freeze_benchmark
        from dataset_contracts import write_json_new
        bundle = self.root / 'bom-bundle'
        prepare_reviews(self.manifest, bundle, self.data)
        for letter in ['a', 'b']:
            write_review(bundle / f'review_{letter}.csv', f'fixture-{letter}', text='\ufeff\ufeffA')
        write_json_new(bundle / 'gold.json', finalize_reviews(self.manifest, bundle, self.data))
        self.lock_path = bundle / 'benchmark.lock.json'
        self.lock = freeze_benchmark(bundle / 'manifest.json', bundle / 'gold.json', self.data, self.lock_path)
        self.predictions['lock_sha256'] = hashlib.sha256(self.lock_path.read_bytes()).hexdigest()
        self.predictions['predictions'][0]['text'] = '\ufeff\ufeffA'
        report = self.score()
        self.assertEqual(report['metrics']['micro_cer'], 0)
        self.assertEqual(report['metrics']['reference_characters'], 2)


if __name__ == '__main__':
    unittest.main()
