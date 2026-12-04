"""F02 user commands with temporary fixture data and explicit no-model workflow."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ground_truth import fixture, write_review


class DatasetCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / 'data'
        self.data.mkdir()
        self.manifest = fixture(self.data)
        self.manifest_path = self.root / 'candidate.json'
        self.manifest_path.write_text(json.dumps(self.manifest), 'utf-8')
        self.bundle = self.root / 'bundle'

    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT / 'scripts/dataset_f02.py'),
                               *map(str, args)], cwd=ROOT, capture_output=True,
                              text=True, encoding='utf-8', timeout=60)

    def check(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_review_freeze_and_score_cli_workflow_is_fixture_only(self):
        self.check('prepare-reviews', '--manifest', self.manifest_path, '--dataset-root', self.data,
                   '--bundle', self.bundle)
        write_review(self.bundle / 'review_a.csv', 'fixture-a', text='má')
        write_review(self.bundle / 'review_b.csv', 'fixture-b', text='má')
        self.check('finalize', '--bundle', self.bundle, '--dataset-root', self.data)
        self.check('freeze', '--bundle', self.bundle, '--dataset-root', self.data)
        lock_path = self.bundle / 'benchmark.lock.json'
        lock = json.loads(lock_path.read_text('utf-8'))
        predictions = {'schema_version': '1.0.0', 'protocol': 'P3',
                       'scorer_version': 'page-ocr-v1', 'normalization_version': 'vi-nfc-whitespace-v1',
                       'manifest_digest': lock['manifest_digest'],
                       'lock_sha256': hashlib.sha256(lock_path.read_bytes()).hexdigest(),
                       'run_id': 'fixture-run', 'arm_id': 'fixture-arm',
                       'model_refs': {'fixture': '0' * 64}, 'config_sha256': '1' * 64,
                       'code_revision': 'fixture', 'text_stage': 'raw_before_review',
                       'predictions': [{'sample_id': 'page-1', 'text': 'ma', 'status': 'ok', 'elapsed_seconds': None}]}
        path = self.root / 'predictions.json'
        path.write_text(json.dumps(predictions), 'utf-8')
        output = self.root / 'result.json'
        report = self.check('score', '--lock', lock_path, '--dataset-root', self.data,
                            '--predictions', path, '--out', output)
        self.assertEqual(report['classification'], 'synthetic_fixture')
        saved = json.loads(output.read_text('utf-8'))
        self.assertEqual(saved['metrics']['micro_cer'], .5)
        self.assertFalse(saved['acceptance']['independent_real_claim_eligible'])

    def test_legacy_eligibility_check_fails_without_modifying_input(self):
        self.manifest.update(data_kind='legacy', purpose='inventory', training_exposure='exposed')
        self.manifest_path.write_text(json.dumps(self.manifest), 'utf-8')
        before = self.manifest_path.read_bytes()
        result = self.run_cli('leakage', '--manifest', self.manifest_path, '--dataset-root', self.data,
                              '--out', self.root / 'leakage.json')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertFalse(json.loads(result.stdout)['independent_eligible'])
        self.assertEqual(before, self.manifest_path.read_bytes())

    def test_custom_input_root_and_existing_output_are_protected(self):
        for target in [self.data / 'forbidden.json', self.manifest_path]:
            result = self.run_cli('validate', '--manifest', self.manifest_path, '--dataset-root', self.data,
                                  '--out', target)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse((self.data / 'forbidden.json').exists())

    def test_invalid_json_does_not_echo_annotation_text(self):
        marker = 'sensitive-fixture-text'
        self.manifest_path.write_text('{invalid ' + marker, 'utf-8')
        result = self.run_cli('validate', '--manifest', self.manifest_path, '--dataset-root', self.data)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(marker, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
