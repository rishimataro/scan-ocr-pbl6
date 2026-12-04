import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np


SCRIPT = Path(__file__).resolve().parents[1] / 'src' / 'smartdoc_prepare.py'


class PrepareSmartDocTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'raw'
        self.root.mkdir()
        self.manifest = Path(self.tmp.name) / 'references.csv'
        self.output = Path(self.tmp.name) / 'prepared'

    def tearDown(self):
        self.tmp.cleanup()

    def write_csv(self, rows):
        with self.manifest.open('w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['document_id', 'reference'])
            w.writeheader()
            w.writerows(rows)

    def image(self, name, value):
        img = np.full((40, 80, 3), value, dtype=np.uint8)
        cv2.imwrite(str(self.root / name), img)

    def run_prepare(self):
        return subprocess.run([sys.executable, str(SCRIPT), '--input', str(self.root),
                               '--manifest', str(self.manifest), '--output', str(self.output),
                               '--long-side', '32', '--seed', '42'], capture_output=True, text=True)

    def test_document_split_and_provenance(self):
        rows = []
        for i in range(6):
            for j in range(2):
                name = f'{i}_{j}.png'
                self.image(name, 10 * i + j)
                rows.append({'document_id': str(i), 'reference': name})
        self.write_csv(rows)
        result = self.run_prepare()
        self.assertEqual(result.returncode, 0, result.stderr)
        meta = json.loads((self.output / 'manifest.json').read_text(encoding='utf-8'))
        groups = {}
        for item in meta['images']:
            groups.setdefault(item['document_id'], set()).add(item['split'])
            img = cv2.imread(str(self.output / item['output']))
            self.assertEqual(max(img.shape[:2]), 32)
            source = (self.root / item['reference']).read_bytes()
            self.assertEqual(item['sha256'], hashlib.sha256(source).hexdigest())
        self.assertTrue(all(len(s) == 1 for s in groups.values()))
        self.assertEqual({next(iter(s)) for s in groups.values()}, {'train', 'val', 'test'})
        self.assertEqual(len(meta['images']), 12)

    def test_rejects_duplicate_source_across_documents(self):
        self.image('same.png', 10)
        self.write_csv([{'document_id': 'a', 'reference': 'same.png'},
                        {'document_id': 'b', 'reference': 'same.png'},
                        {'document_id': 'c', 'reference': 'same.png'}])
        result = self.run_prepare()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_rejects_path_escape(self):
        self.write_csv([{'document_id': str(i), 'reference': '../outside.png'} for i in range(3)])
        result = self.run_prepare()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_does_not_overwrite_existing_output(self):
        self.output.mkdir()
        (self.output / 'keep').write_text('safe')
        self.write_csv([])
        result = self.run_prepare()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.output / 'keep').read_text(), 'safe')


if __name__ == '__main__':
    unittest.main()
