"""Dataset metadata boundaries; temporary bytes never replace research data."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))


class DatasetContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'image.bin').write_bytes(b'fixture-image-bytes')

    def manifest(self):
        return {
            'schema_version': '1.0.0', 'dataset_id': 'fixture', 'dataset_version': 'v1',
            'data_kind': 'synthetic', 'purpose': 'fixture', 'training_exposure': 'unexposed',
            'samples': [{'sample_id': 'page-1', 'source_doc_id': 'doc-1', 'source_verified': True,
                         'source_evidence': 'self-authored fixture', 'group_id': 'doc-1',
                         'page_id': 'p1', 'split': 'test', 'task': 'page_ocr',
                         'image': {'path': 'image.bin', 'size_bytes': 19,
                                   'sha256': hashlib.sha256(b'fixture-image-bytes').hexdigest()},
                         'annotation': {'kind': 'none', 'status': 'unreviewed', 'label_sha256': None},
                         'rights': {'status': 'approved', 'evidence': 'self-authored fixture'}}],
            'duplicate_edges': []}

    def test_valid_manifest_does_not_mutate_input(self):
        from dataset_contracts import validate_manifest
        manifest = self.manifest()
        original = deepcopy(manifest)
        validate_manifest(manifest, self.root)
        self.assertEqual(manifest, original)

    def test_artifact_hash_and_size_mismatch_are_rejected(self):
        from dataset_contracts import validate_manifest
        for key, wrong in [('sha256', '0' * 64), ('size_bytes', 20)]:
            manifest = self.manifest()
            manifest['samples'][0]['image'][key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_manifest(manifest, self.root)

    def test_path_escape_and_absolute_paths_are_rejected(self):
        from dataset_contracts import validate_manifest
        for path in ['../outside', '/tmp/file', 'C:/private/file', 'a\\b', '//host/share', 'a/./b']:
            manifest = self.manifest()
            manifest['samples'][0]['image']['path'] = path
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate_manifest(manifest, self.root)

    def test_missing_artifact_and_duplicate_sample_ids_fail(self):
        from dataset_contracts import validate_manifest
        manifest = self.manifest()
        manifest['samples'].append(deepcopy(manifest['samples'][0]))
        with self.assertRaises(ValueError):
            validate_manifest(manifest, self.root)
        manifest = self.manifest()
        (self.root / 'image.bin').unlink()
        with self.assertRaises(ValueError):
            validate_manifest(manifest, self.root)

    def test_unverified_rights_and_sources_cannot_have_verified_flags_without_evidence(self):
        from dataset_contracts import validate_manifest
        for field, value in [('rights', {'status': 'approved', 'evidence': None}), ('source_evidence', None)]:
            manifest = self.manifest()
            manifest['samples'][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_manifest(manifest, self.root)

    def test_duplicate_edges_must_reference_existing_distinct_samples(self):
        from dataset_contracts import validate_manifest
        for target in ['absent', 'page-1']:
            manifest = self.manifest()
            manifest['duplicate_edges'] = [{'a': 'page-1', 'b': target, 'kind': 'phash', 'status': 'candidate'}]
            with self.subTest(target=target), self.assertRaises(ValueError):
                validate_manifest(manifest, self.root)

    def test_digest_is_order_independent_and_changes_with_grouping(self):
        from dataset_contracts import manifest_digest
        manifest = self.manifest()
        digest = manifest_digest(manifest)
        self.assertEqual(digest, manifest_digest(dict(reversed(list(manifest.items())))))
        manifest['samples'][0]['group_id'] = 'other-group'
        self.assertNotEqual(digest, manifest_digest(manifest))
        with self.assertRaises(ValueError):
            manifest_digest({'invalid': float('nan')})

    def test_exclusive_write_preserves_existing_and_protects_dataset(self):
        from dataset_contracts import read_json, write_json_new
        target = self.root / 'result.json'
        write_json_new(target, {'version': 1})
        with self.assertRaises(FileExistsError):
            write_json_new(target, {'version': 2})
        self.assertEqual(read_json(target), {'version': 1})
        forbidden = ROOT / 'data/f02-must-not-write.json'
        self.assertFalse(forbidden.exists())
        with self.assertRaises(ValueError):
            write_json_new(forbidden, {})
        self.assertFalse(forbidden.exists())

    def test_json_rejects_nonfinite_duplicate_keys_and_oversize(self):
        from dataset_contracts import read_json
        target = self.root / 'invalid.json'
        for text in ['{"x":NaN}', '{"x":1e999}', '{"x":1,"x":2}']:
            target.write_text(text, 'utf-8')
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_json(target)
        target.write_text('{"x":1}', 'utf-8')
        with self.assertRaises(ValueError):
            read_json(target, max_bytes=2)

    def test_artifact_record_round_trip(self):
        from dataset_contracts import artifact_record, artifact_path
        record = artifact_record(self.root / 'image.bin', self.root)
        self.assertEqual(record['size_bytes'], 19)
        self.assertEqual(artifact_path(self.root, record), self.root / 'image.bin')

    def test_identifiers_reject_terminal_newline_and_blank_values(self):
        from dataset_contracts import validate_manifest
        for key, invalid in [('sample_id', 'page\n'), ('group_id', ' '), ('page_id', '\tpage')]:
            manifest = self.manifest()
            manifest['samples'][0][key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_manifest(manifest, self.root)


if __name__ == '__main__':
    unittest.main()
