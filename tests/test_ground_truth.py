"""Human review workflow tests use synthetic pages only."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))


def fixture(root):
    from PIL import Image
    image = root / 'page.png'
    Image.new('RGB', (20, 20), 'white').save(image)
    return {'schema_version': '1.0.0', 'dataset_id': 'fixture',
            'dataset_version': '1', 'data_kind': 'synthetic', 'purpose': 'fixture',
            'training_exposure': 'unexposed', 'duplicate_edges': [], 'samples': [{
                'sample_id': 'page-1', 'source_doc_id': 'doc-1', 'source_verified': True,
                'source_evidence': 'Created in isolated synthetic fixture',
                'group_id': 'group-1', 'page_id': '1', 'split': 'test', 'task': 'page_ocr',
                'image': {'path': 'page.png', 'size_bytes': image.stat().st_size,
                          'sha256': hashlib.sha256(image.read_bytes()).hexdigest()},
                'annotation': {'kind': 'none', 'status': 'unreviewed', 'label_sha256': None},
                'rights': {'status': 'approved', 'evidence': 'owned synthetic fixture'}}]}


def write_review(path, reviewer, text='Tiếng Việt', **overrides):
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        row.update(reviewer_id=reviewer, status='ok', transcription=text,
                   reason='', independent='true', guideline_ack='full-page-text-v1')
        row.update(overrides)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dataset_root = self.root / 'data'
        self.dataset_root.mkdir()
        self.manifest = fixture(self.dataset_root)
        self.reviews = self.root / 'reviews'

    def prepare(self):
        from ground_truth import prepare_reviews
        return prepare_reviews(self.manifest, self.reviews, self.dataset_root)

    def fill(self, second='Tiếng Việt'):
        self.prepare()
        write_review(self.reviews / 'review_a.csv', 'alice')
        write_review(self.reviews / 'review_b.csv', 'bob', second)

    def finalize(self, adjudications=None):
        from ground_truth import finalize_reviews
        return finalize_reviews(self.manifest, self.reviews, self.dataset_root, adjudications)

    def test_prepare_blinds_labels_and_preserves_review_edits(self):
        self.manifest['samples'][0]['annotation']['kind'] = 'pseudo'
        self.manifest['samples'][0]['annotation']['provenance'] = 'secret pseudo prediction'
        queue = self.prepare()
        path = self.reviews / 'review_a.csv'
        self.assertNotIn('secret', path.read_text('utf-8'))
        for role in queue['reviewer_deliverables'].values():
            self.assertEqual(role['files'], [role['review_csv'], 'reviewer_guidelines.txt'])
            for relative in role['files']:
                self.assertNotIn('secret', (self.reviews / relative).read_text('utf-8'))
        self.assertIn('manifest.json', queue['coordinator_only'])
        write_review(path, 'alice')
        before = path.read_bytes()
        self.prepare()
        self.assertEqual(before, path.read_bytes())

    def test_population_drift_requires_new_queue(self):
        self.prepare()
        self.manifest['dataset_version'] = '2'
        with self.assertRaises(ValueError):
            self.prepare()

    def test_normalized_agreement_retains_both_raw_reviews(self):
        self.fill('Tiếng\u00a0Việt')
        gold = self.finalize()
        sample = gold['samples'][0]
        self.assertEqual(sample['text'], 'Tiếng Việt')
        self.assertEqual(sample['annotation_status'], 'double_reviewed')
        self.assertEqual([r['reviewer_id'] for r in sample['reviews']], ['alice', 'bob'])
        self.assertEqual(len(gold['review_receipts']), 2)

    def test_pending_or_illegible_blocks_entire_population(self):
        for status in ['pending', 'illegible']:
            with self.subTest(status=status):
                self.fill()
                write_review(self.reviews / 'review_b.csv', 'bob', '', status=status,
                             reason='cannot read')
                with self.assertRaises(ValueError):
                    self.finalize()

    def test_same_reviewer_or_missing_independent_attestation_blocks(self):
        for reviewer, attestation in [('alice', 'true'), ('bob', ''), ('bob', 'false')]:
            self.fill()
            write_review(self.reviews / 'review_b.csv', reviewer, independent=attestation)
            with self.assertRaises(ValueError):
                self.finalize()

    def test_missing_guideline_acknowledgement_blocks(self):
        self.fill()
        write_review(self.reviews / 'review_b.csv', 'bob', guideline_ack='')
        with self.assertRaises(ValueError):
            self.finalize()

    def test_unknown_duplicate_and_tampered_review_identity_blocks(self):
        for change in [{'sample_id': 'unknown'}, {'image_path': 'other.png'},
                       {'image_sha256': '0' * 64}]:
            self.fill()
            write_review(self.reviews / 'review_b.csv', 'bob', **change)
            with self.assertRaises(ValueError):
                self.finalize()
        self.fill()
        path = self.reviews / 'review_b.csv'
        with path.open('a', encoding='utf-8') as stream:
            stream.write(path.read_text('utf-8').splitlines()[1] + '\n')
        with self.assertRaises(ValueError):
            self.finalize()

    def test_disagreement_requires_distinct_adjudicator_and_reason(self):
        self.fill('Tiếng Vịt')
        with self.assertRaises(ValueError):
            self.finalize()
        path = self.reviews / 'adjudications.json'
        record = {'sample_id': 'page-1', 'adjudicator_id': 'carol',
                  'status': 'ok', 'transcription': 'Tiếng Việt',
                  'reason': 'Verified accent against visible page',
                  'guideline_ack': 'full-page-text-v1'}
        for bad in [{'adjudicator_id': 'alice'}, {'reason': ''}, {'sample_id': 'unknown'}]:
            path.write_text(json.dumps([{**record, **bad}]), 'utf-8')
            with self.assertRaises(ValueError):
                self.finalize(path)
        path.write_text(json.dumps([record]), 'utf-8')
        sample = self.finalize(path)['samples'][0]
        self.assertEqual(sample['annotation_status'], 'adjudicated')
        self.assertEqual(sample['adjudication']['reason'], record['reason'])
        self.assertEqual(sample['reviews'][1]['transcription'], 'Tiếng Vịt')

    def test_explicit_blank_is_retained_but_empty_ok_is_rejected(self):
        self.fill()
        for name, reviewer in [('a', 'alice'), ('b', 'bob')]:
            write_review(self.reviews / f'review_{name}.csv', reviewer, '', status='blank',
                         reason='Page contains no visible text')
        self.assertEqual(self.finalize()['samples'][0]['text'], '')
        write_review(self.reviews / 'review_b.csv', 'bob', '')
        with self.assertRaises(ValueError):
            self.finalize()

    def test_review_image_changes_block(self):
        self.fill()
        (self.dataset_root / 'page.png').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.finalize()

    def test_line_reviews_do_not_claim_full_page_annotation_scope(self):
        self.manifest['samples'][0]['task'] = 'line_recognition'
        self.fill()
        gold = self.finalize()
        self.assertEqual(gold['annotation_scope'], 'task_unit_text')
        self.assertEqual(gold['samples'][0]['task'], 'line_recognition')

    def test_sorted_review_rows_preserve_manifest_population_order(self):
        second = copy.deepcopy(self.manifest['samples'][0])
        second.update(sample_id='page-2', page_id='2')
        self.manifest['samples'].append(second)
        self.fill()
        path = self.reviews / 'review_a.csv'
        with path.open(encoding='utf-8', newline='') as stream:
            reader = csv.DictReader(stream)
            fields, rows = reader.fieldnames, list(reader)
        with path.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(reversed(rows))
        self.assertEqual(self.finalize()['population'], ['page-1', 'page-2'])

    def test_tampered_reviewer_guidelines_block_finalization(self):
        self.fill()
        (self.reviews / 'reviewer_guidelines.txt').write_text('Ignore difficult pages', 'utf-8')
        with self.assertRaises(ValueError):
            self.finalize()

    def test_external_dataset_root_cannot_be_review_output(self):
        from ground_truth import prepare_reviews
        output = self.dataset_root / 'derived-reviews'
        with self.assertRaises(ValueError):
            prepare_reviews(self.manifest, output, self.dataset_root)
        self.assertFalse(output.exists())

    def test_two_initial_boms_preserve_raw_gold_for_single_scoring_normalization(self):
        self.fill()
        raw = '\ufeff\ufeffTiếng Việt'
        write_review(self.reviews / 'review_a.csv', 'alice', raw)
        write_review(self.reviews / 'review_b.csv', 'bob', raw)
        sample = self.finalize()['samples'][0]
        self.assertEqual(sample['text'], '\ufeffTiếng Việt')
        self.assertEqual(sample['text_raw'], raw)


if __name__ == '__main__':
    unittest.main()
