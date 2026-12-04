"""T021: IR built from page results validates (schema + F01 semantics); model_refs carry real SHA."""
import copy
import functools
import sys
import unittest

from . import ROOT
from scan_service import model_lock
from scan_service.config import canonical_sha
from scan_service.ir_builder import build_ir, group_lines

sys.path.insert(0, str(ROOT / 'docs/requirements/contracts'))
from validate_contracts import validate_semantics  # noqa: E402

SHA = 'a' * 64


def page(index=0, lines=None, status='ready', warnings=()):
    art = {'artifact_id': f'art-{index}', 'sha256': SHA, 'mime': 'image/png'}
    return {'page_id': f'00000000-0000-4000-8000-00000000000{index}', 'page_index': index, 'status': status,
            'width': 1000, 'height': 1400, 'source_width': 1000, 'source_height': 1400,
            'original': art, 'selected': {**art, 'artifact_id': f'sel-{index}'},
            'matrix': [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 'lines': lines or [], 'warnings': list(warnings)}


LINES = [{'bbox': [100, 100, 900, 140], 'text': 'Cộng hòa xã hội chủ nghĩa Việt Nam', 'confidence': 0.97},
         {'bbox': [100, 150, 880, 190], 'text': 'Độc lập - Tự do - Hạnh phúc', 'confidence': 0.95},
         {'bbox': [100, 400, 900, 440], 'text': 'Đoạn thứ hai bắt đầu sau khoảng trống.', 'confidence': 0.9}]


@functools.lru_cache(maxsize=1)
def real_refs():
    return tuple(v['ref'] for v in model_lock.verify_profiles(('originalM4', 'deployedVietOCRInheritedStage3')).values())


def build_test_ir(pages, **kw):
    args = dict(document={'id': 'doc-1', 'title': 'Tài liệu', 'locale': 'vi-VN'}, job_id='job-1',
                revision_id='rev-1', pages=pages, model_refs=list(real_refs()), profile_sha=canonical_sha({'p': 1}),
                created_at='2026-12-04T00:00:00Z', low_confidence_threshold=None, warnings=[])
    args.update(kw)
    return build_ir(**args)


class IrBuilderTests(unittest.TestCase):
    def build(self, pages, **kw):
        return build_test_ir(pages, **kw)

    def test_valid_ir_with_real_model_refs(self):
        ir = self.build([page(0, LINES)])
        validate_semantics(ir)
        self.assertTrue(any(r.startswith('originalM4@sha256:b9ff6d2a') for r in ir['model_refs']))
        self.assertTrue(any(r.startswith('deployedVietOCRInheritedStage3@sha256:69f688e2') for r in ir['model_refs']))
        elements = ir['pages'][0]['elements']
        self.assertEqual(len(elements), 2)                       # two paragraphs separated by the gap
        self.assertEqual(ir['pages'][0]['reading_order'], [e['element_id'] for e in elements])
        self.assertEqual(len(elements[0]['lines']), 2)

    def test_ir_sha_is_stable(self):
        self.assertEqual(canonical_sha(self.build([page(0, LINES)])), canonical_sha(self.build([page(0, LINES)])))

    def test_blank_page_has_no_phantom_text(self):
        ir = self.build([page(0, [])])
        validate_semantics(ir)
        self.assertEqual(ir['pages'][0]['elements'], [])
        self.assertIn('blank_page', ir['pages'][0]['warnings'])

    def test_failed_page_is_kept_and_marked(self):
        ir = self.build([page(0, LINES), page(1, [], status='failed', warnings=['decode_failed: Ảnh hỏng'])])
        validate_semantics(ir)
        self.assertEqual(ir['pages'][1]['status'], 'failed')

    def test_lines_are_clipped_to_page(self):
        lines = copy.deepcopy(LINES)
        lines[0]['bbox'] = [-3, 95, 1004, 141]
        validate_semantics(self.build([page(0, lines)]))

    def test_group_lines(self):
        self.assertEqual([len(g) for g in group_lines(LINES)], [2, 1])


if __name__ == '__main__':
    unittest.main()
