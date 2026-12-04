"""Environment failures must be observable before model/contract checks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))


class EnvironmentTests(unittest.TestCase):
    def test_missing_direct_dependencies_fail_without_installing(self):
        from f01_environment import inspect_environment
        report = inspect_environment({'torch': '2.15.0+cpu'})
        self.assertFalse(report['passed'])
        self.assertIn('jsonschema', report['missing'])
        self.assertEqual(report['versions']['torch'], '2.15.0+cpu')

    def test_headless_cv_variant_satisfies_import_requirement(self):
        from f01_environment import inspect_environment
        versions = dict.fromkeys(['torch', 'torchvision', 'numpy', 'Pillow',
                                 'vietocr', 'PyYAML', 'fastapi', 'uvicorn',
                                 'jsonschema', 'referencing', 'coverage'], '1.0')
        report = inspect_environment({**versions, 'opencv-python-headless': '5.1'})
        self.assertTrue(report['passed'])
        self.assertEqual(report['opencv_variants'], ['opencv-python-headless'])

    def test_duplicate_cv_variants_are_visible_without_claiming_clean_environment(self):
        from f01_environment import inspect_environment
        report = inspect_environment({'opencv_python': '5', 'opencv-python-headless': '5'})
        self.assertEqual(len(report['opencv_variants']), 2)
        self.assertTrue(report['warnings'])
        self.assertFalse(report['clean_install_verified'])
        self.assertFalse(report['gpu_verified'])

    def test_lock_mismatch_and_missing_package_are_reported(self):
        from f01_environment import check_lock
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'snapshot.txt'
            lock.write_text('# observed snapshot\nTorch==2.15.0+cpu\nPyYAML==6.0.4\n', 'utf-8')
            errors = check_lock(lock, {'torch': '2.14.0'})
            self.assertEqual(len(errors), 2)
            self.assertIn('torch', errors[0])
            self.assertIn('pyyaml', errors[1])
            self.assertEqual(check_lock(lock, {'torch': '2.15.0+cpu', 'pyyaml': '6.0.4'}), [])

    def test_lock_rejects_nonpins_and_conflicting_duplicates(self):
        from f01_environment import check_lock
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'bad.txt'
            for content in ['torch>=2\n', '-e local\n', 'torch==1\ntorch==2\n', '']:
                with self.subTest(content=content):
                    lock.write_text(content, 'utf-8')
                    with self.assertRaises(ValueError):
                        check_lock(lock, {})

    def test_cli_exits_nonzero_for_mismatched_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'wrong.txt'
            lock.write_text('f01-nonexistent-package==1.0\n', 'utf-8')
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'src/f01_environment.py'),
                                     '--lock', str(lock)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertFalse(report['passed'])
            self.assertIn('f01-nonexistent-package', report['lock_errors'][0])


if __name__ == '__main__':
    unittest.main()
