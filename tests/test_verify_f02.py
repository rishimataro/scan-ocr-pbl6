"""The public F02 verifier must enumerate an explicit nontraining safelist."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VerificationSelectionTests(unittest.TestCase):
    def test_explicit_selection_excludes_training_and_discovery(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/verify_f02.py'),
                                 '--list-tests'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        document = json.loads(result.stdout)
        names = document['test_modules']
        self.assertNotIn('test_train_restore_checkpoints', names)
        self.assertNotIn('test_vietocr_scan_train', names)
        self.assertNotIn('discover', names)
        self.assertIn('test_benchmark_lock', names)
        self.assertIn('test_f01_contracts', names)

    def test_f02_only_selection_remains_explicit(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/verify_f02.py'),
                                 '--f02-only', '--list-tests'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        names = json.loads(result.stdout)['test_modules']
        self.assertIn('test_dataset_contracts', names)
        self.assertNotIn('test_f01_contracts', names)

    def test_report_path_cannot_touch_protected_input(self):
        target = ROOT / 'models/f02-verification-forbidden.json'
        self.assertFalse(target.exists())
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/verify_f02.py'),
                                 '--report', str(target)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
