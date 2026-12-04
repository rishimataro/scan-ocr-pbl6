"""Exercise the real nontraining verification CLI and failure exit codes."""
import json
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/verify_f01.py'


class VerificationCliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-B', '-X', 'utf8', str(SCRIPT),
                               '--no-tests', *map(str, args)], cwd=ROOT,
                              capture_output=True, text=True, encoding='utf-8', timeout=60)

    def test_real_foundation_checks_succeed_without_training_or_model_smoke(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report['passed'])
        self.assertEqual(set(report['checks']), {'environment', 'assets', 'contracts', 'notebook'})
        self.assertTrue(all(c['passed'] for c in report['checks'].values()))
        self.assertEqual(report['model_smoke']['status'], 'NOT_EXECUTED')
        self.assertEqual(report['training'], 'PROHIBITED')
        self.assertEqual(report['licensed_page_smoke']['status'], 'BLOCKED')

    def test_missing_manifest_fails_and_does_not_run_smoke(self):
        result = self.run_cli('--manifest', ROOT / 'outputs/f01/nonexistent-manifest.json', '--smoke')
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertFalse(report['passed'])
        self.assertFalse(report['checks']['assets']['passed'])
        self.assertEqual(report['model_smoke']['status'], 'BLOCKED')

    def test_wrong_lock_propagates_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'wrong.txt'
            lock.write_text('unknown-f01-package==1.0\n', 'utf-8')
            result = self.run_cli('--lock', lock)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse(json.loads(result.stdout)['checks']['environment']['passed'])

    def test_report_path_cannot_write_inside_research_data(self):
        target = ROOT / 'data/f01-forbidden-report.json'
        self.assertFalse(target.exists())
        result = self.run_cli('--report', target)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(target.exists())

    def test_nonfinite_tensor_cannot_pass_after_uint8_conversion(self):
        import torch
        import types
        sys.path.insert(0, str(ROOT / 'src'))
        spec = importlib.util.spec_from_file_location('verify_f01_test_target', SCRIPT)
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)

        class NonfiniteModel(torch.nn.Module):
            def forward(self, value):
                return torch.full_like(value, float('nan'))

        recognizer = types.SimpleNamespace(predict_batch=lambda images: ['synthetic'])
        with patch('restore_model.load_model', return_value=NonfiniteModel()), \
                patch('deployed_vietocr.DeployedVietOCR', return_value=recognizer):
            with self.assertRaises(ValueError):
                runner.smoke()


if __name__ == '__main__':
    unittest.main()
