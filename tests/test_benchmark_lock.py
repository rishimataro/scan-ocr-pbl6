"""Freeze/load verifies source files and independent review receipts."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ground_truth import fixture, write_review

EXPERIMENT = {'arms': {'raw': {'model_refs': {'recognizer': 'a' * 64},
                              'config_sha256': 'b' * 64, 'code_revision': 'fixture-code-revision'}}}


class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dataset_root = self.root / 'data'
        self.dataset_root.mkdir()
        self.manifest = fixture(self.dataset_root)
        self.bundle = self.root / 'reviews'
        self.manifest_path = self.bundle / 'manifest.json'
        self.gold_path = self.bundle / 'gold.json'
        self.lock_path = self.bundle / 'benchmark.lock.json'

    def ready(self):
        from ground_truth import prepare_reviews, finalize_reviews
        reviews = self.root / 'reviews'
        prepare_reviews(self.manifest, reviews, self.dataset_root)
        write_review(reviews / 'review_a.csv', 'alice')
        write_review(reviews / 'review_b.csv', 'bob')
        self.gold_path.write_text(json.dumps(finalize_reviews(self.manifest, reviews, self.dataset_root)), 'utf-8')

    def measured_real_manifest(self):
        from dataset_inventory import MAX_IMAGE_PIXELS, _image_record
        self.manifest.update(data_kind='real', purpose='independent_test')
        self.manifest['samples'] = [
            {**sample, 'image': _image_record(self.dataset_root / sample['image']['path'],
                                             self.dataset_root, True)}
            for sample in self.manifest['samples']]
        count = len(self.manifest['samples'])
        self.manifest['fingerprint_coverage'] = {
            'sample_count': count, 'raw_sha256': count, 'pixel_sha256': count, 'phash': count,
            'image_decode_enabled': True, 'pixel_mode': 'RGBA',
            'phash_algorithm': '32x32 grayscale DCT, 8x8 coefficients, DC excluded',
            'max_image_pixels': MAX_IMAGE_PIXELS, 'candidate_screening_complete': True}

    def freeze(self, **kwargs):
        from benchmark_lock import freeze_benchmark
        return freeze_benchmark(self.manifest_path, self.gold_path, self.dataset_root, self.lock_path, **kwargs)

    def load(self):
        from benchmark_lock import load_frozen_benchmark
        return load_frozen_benchmark(self.lock_path, self.dataset_root)

    def test_fixture_freeze_is_explicitly_ineligible_for_real_accuracy_claim(self):
        self.ready()
        lock = self.freeze()
        self.assertFalse(lock['independent_real_eligible'])
        self.assertFalse(lock['cer_goal_claim_eligible'])
        manifest, gold, loaded = self.load()
        self.assertEqual(manifest, self.manifest)
        self.assertEqual(gold['samples'][0]['text'], 'Tiếng Việt')
        self.assertEqual(loaded, lock)

    def test_exclusive_lock_write(self):
        self.ready()
        self.freeze()
        before = self.lock_path.read_bytes()
        with self.assertRaises((FileExistsError, ValueError)):
            self.freeze()
        self.assertEqual(self.lock_path.read_bytes(), before)

    def test_tampering_image_gold_manifest_or_review_receipts_blocks_load(self):
        self.ready()
        self.freeze()
        for relative in ['data/page.png', 'reviews/gold.json', 'reviews/manifest.json',
                         'reviews/review_a.csv', 'reviews/population.json',
                         'reviews/reviewer_guidelines.txt']:
            path = self.root / relative
            original = path.read_bytes()
            path.write_bytes(original + b' ')
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                self.load()
            path.write_bytes(original)

    def test_flag_only_gold_and_modified_text_cannot_be_frozen(self):
        self.ready()
        original = json.loads(self.gold_path.read_text('utf-8'))
        for bad in [{'samples': [{'sample_id': 'page-1', 'text': 'fake', 'double_reviewed': True}]},
                    {**original, 'samples': [{**original['samples'][0], 'text': 'fake'}]}]:
            self.gold_path.write_text(json.dumps(bad), 'utf-8')
            with self.assertRaises(ValueError):
                self.freeze()

    def test_real_independent_test_requires_rights_source_and_unexposed_data(self):
        for change in ['legacy', 'unknown_exposure', 'rights', 'source']:
            self.manifest = fixture(self.dataset_root)
            self.measured_real_manifest()
            if change == 'legacy':
                self.manifest['data_kind'] = 'legacy'
            elif change == 'unknown_exposure':
                self.manifest['training_exposure'] = 'unknown'
            elif change == 'rights':
                self.manifest['samples'][0]['rights'] = {'status': 'research_only', 'evidence': 'research'}
            else:
                self.manifest['samples'][0]['source_verified'] = False
            reviews = self.root / 'reviews'
            if reviews.exists():
                for file in reviews.iterdir():
                    file.unlink()
            self.ready()
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.freeze(experiment=EXPERIMENT)

    def test_configuration_bounds_and_unsupported_protocol_block(self):
        self.ready()
        for kwargs in [{'protocol': 'P1'}, {'seed': True}, {'seed': '42'},
                       {'replicates': 1999}, {'replicates': 10001}, {'replicates': 2000.5}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.freeze(**kwargs)

    def test_real_freeze_requires_preregistered_model_config_and_code(self):
        self.measured_real_manifest()
        self.ready()
        with self.assertRaises(ValueError):
            self.freeze()
        experiment = EXPERIMENT
        for bad in [{}, {'arms': {}}, {'arms': {'raw': {'model_refs': {}}}}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.freeze(experiment=bad)
        lock = self.freeze(experiment=experiment)
        self.assertEqual(lock['preregistered_experiment'], experiment)
        self.assertTrue(lock['independent_real_eligible'])
        self.assertEqual(self.load()[2], lock)

    def test_lock_cannot_write_under_external_readonly_dataset_root(self):
        self.ready()
        moved = self.dataset_root / 'reviews'
        self.bundle.rename(moved)
        self.manifest_path, self.gold_path = moved / 'manifest.json', moved / 'gold.json'
        self.lock_path = moved / 'benchmark.lock.json'
        with self.assertRaises(ValueError):
            self.freeze()
        self.assertFalse(self.lock_path.exists())

    def test_real_raw_only_manifest_cannot_claim_complete_dedup(self):
        self.manifest.update(data_kind='real', purpose='independent_test')
        self.ready()
        with self.assertRaises(ValueError):
            self.freeze(experiment=EXPERIMENT)

    def test_real_coverage_must_be_explicit_complete_and_measured(self):
        self.measured_real_manifest()
        original = copy.deepcopy(self.manifest)
        for change in ['missing_phash', 'forged_pixel', 'missing_attestation', 'false_attestation', 'count']:
            self.manifest = copy.deepcopy(original)
            if change == 'missing_phash':
                del self.manifest['samples'][0]['image']['phash']
            elif change == 'forged_pixel':
                self.manifest['samples'][0]['image']['pixel_sha256'] = '0' * 64
            elif change == 'missing_attestation':
                del self.manifest['fingerprint_coverage']['candidate_screening_complete']
            elif change == 'false_attestation':
                self.manifest['fingerprint_coverage']['candidate_screening_complete'] = False
            else:
                self.manifest['fingerprint_coverage']['pixel_sha256'] = 0
            if self.bundle.exists():
                for file in self.bundle.iterdir():
                    file.unlink()
            self.ready()
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.freeze(experiment=EXPERIMENT)

    def test_gold_text_candidates_require_persisted_review_decision(self):
        import random
        from PIL import Image
        image = self.dataset_root / 'page2.png'
        rng = random.Random(42)
        Image.frombytes('RGB', (20, 20), rng.randbytes(1200)).save(image)
        sample = copy.deepcopy(self.manifest['samples'][0])
        sample.update(sample_id='page-2', source_doc_id='doc-2', group_id='group-2', page_id='2')
        sample['image']['path'] = 'page2.png'
        self.manifest['samples'].append(sample)
        self.measured_real_manifest()
        self.ready()
        with self.assertRaises(ValueError):
            self.freeze(experiment=EXPERIMENT)
        self.manifest['duplicate_edges'] = [{'a': 'page-1', 'b': 'page-2', 'kind': 'text',
                                             'status': 'rejected', 'evidence': 'Common short phrase; distinct owned sources'}]
        for file in self.bundle.iterdir():
            file.unlink()
        self.ready()
        self.assertTrue(self.freeze(experiment=EXPERIMENT)['independent_real_eligible'])

    def test_forged_reference_pixel_hash_cannot_hide_gold_text_candidates(self):
        import random
        from PIL import Image
        Image.frombytes('RGB', (20, 20), random.Random(42).randbytes(1200)).save(self.dataset_root / 'page2.png')
        second = copy.deepcopy(self.manifest['samples'][0])
        second.update(sample_id='page-2', source_doc_id='doc-2', group_id='group-2', page_id='2')
        second['image']['path'] = 'page2.png'
        self.manifest['samples'].append(second)
        self.measured_real_manifest()
        self.manifest['samples'] = [
            {**sample, 'reference': {**sample['image'], 'pixel_sha256': '0' * 64}}
            for sample in self.manifest['samples']]
        self.ready()
        with self.assertRaises(ValueError):
            self.freeze(experiment=EXPERIMENT)

    def test_source_and_schema_digests_pin_evaluation_code_even_when_versions_match(self):
        self.ready()
        lock = self.freeze()
        self.assertIn('evaluation_code_sha256', lock)
        measured = lock['evaluation_code_sha256']
        self.assertEqual(len(measured), 9)
        self.assertIn('src/benchmark_metrics.py', measured)
        self.assertIn('configs/benchmark_predictions.schema.json', measured)
        for path in ('src/benchmark_metrics.py', 'configs/dataset_manifest.schema.json'):
            changed = {**measured, path: '0' * 64}
            with patch('benchmark_lock._evaluation_code_sha256', return_value=changed):
                with self.assertRaisesRegex(ValueError, 'evaluation code'):
                    self.load()
        lock['evaluation_code_sha256']['src/benchmark_metrics.py'] = '0' * 64
        self.lock_path.write_text(json.dumps(lock), 'utf-8')
        with self.assertRaisesRegex(ValueError, 'evaluation code'):
            self.load()


if __name__ == '__main__':
    unittest.main()
