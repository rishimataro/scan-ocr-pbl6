"""T006: the F03 verifier enumerates an explicit non-training safelist."""
import json
import subprocess
import sys
import unittest

from . import ROOT


class VerifyF03SelectionTests(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/verify_f03.py'), *args],
                              capture_output=True, text=True)

    def test_selection_is_explicit_and_excludes_training(self):
        result = self.run_script('--list-tests')
        self.assertEqual(result.returncode, 0, result.stderr)
        names = json.loads(result.stdout)['test_modules']
        self.assertIn('f03.test_model_lock', names)
        self.assertIn('test_benchmark_lock', names)
        for denied in ('test_train_restore_checkpoints', 'test_vietocr_scan_train', 'discover'):
            self.assertNotIn(denied, names)

    def test_f03_only(self):
        names = json.loads(self.run_script('--f03-only', '--list-tests').stdout)['test_modules']
        self.assertTrue(all(name.startswith('f03.') for name in names))

    def test_report_cannot_touch_protected_paths(self):
        target = ROOT / 'models/f03-verification-forbidden.json'
        result = self.run_script('--report', str(target), '--check', 'contracts')
        self.assertEqual(result.returncode, 1)
        self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
