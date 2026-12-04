"""Job processor: geometry -> quality (stub until US2) -> enhance -> lines -> recognize -> IR; and DOCX export.

Every stage writes processing_stages with duration (ms) and the model SHA it used. Per-page failures end the page
as `failed` (job PARTIAL/FAILED); nothing is faked when a model is missing.
"""
from __future__ import annotations

import io
import logging
import sys
import time

import numpy as np

from . import model_lock
from .config import ROOT
from .ir_builder import build_ir
from .store import Store, iso, new_id, now_utc

LOG = logging.getLogger('scan_service.pipeline')
sys.path.insert(0, str(ROOT / 'docs/requirements/contracts'))
DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
WEIGHTS = (('geometry', 5), ('quality', 2), ('enhance', 43), ('lines', 8), ('recognize', 40), ('ir', 2))
DECODE_MESSAGE = 'Không đọc được ảnh trang {n}: tệp hỏng hoặc không phải JPEG/PNG. Hãy chụp lại rồi thử lại.'
PAGE_MESSAGE = 'Trang {n} xử lý lỗi. Ảnh gốc vẫn được giữ; hãy bấm "Thử lại".'


def low_confidence_lines(ir: dict) -> list:
    """Lines flagged in the IR, for the app's review list (FR-009). Returned to the owner only; never logged."""
    out = []
    for page in ir['pages']:
        flagged = {w.split(':', 1)[1] for w in page['warnings'] if w.startswith('low_confidence:')}
        for element in page['elements']:
            for line in element.get('lines', []):
                if line['line_id'] in flagged:
                    out.append({'page_index': page['page_index'], 'line_id': line['line_id'], 'text': line['text_raw'],
                                'confidence': line['confidence']})
    return out


class PageDecodeError(ValueError):
    pass


def decode_image(data: bytes) -> np.ndarray:
    """Full decode (truncated/corrupt files raise) -> BGR uint8."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            rgb = np.asarray(image.convert('RGB'))
    except Exception as error:      # noqa: BLE001 - any decoder failure is a bad page
        raise PageDecodeError(type(error).__name__) from error
    return np.ascontiguousarray(rgb[..., ::-1])


def encode_png(img: np.ndarray) -> bytes:
    import cv2
    ok, data = cv2.imencode('.png', img)
    if not ok:
        raise RuntimeError('PNG encode failed')
    return data.tobytes()


class Processor:
    def __init__(self, store: Store, settings, locked: dict, profile: dict, profile_sha: str):
        self.store, self.settings, self.locked = store, settings, dict(locked)
        self.profile, self.profile_sha = profile, profile_sha
        self._recognizer = None

    # ------------------------------------------------------------------ models
    def lock(self, profile_id) -> dict:
        if profile_id not in self.locked:
            self.locked.update(model_lock.verify_profiles((profile_id,), self.settings.manifest_path))
        return self.locked[profile_id]

    def recognizer(self):
        if self._recognizer is None:
            from .adapters.recognizer import Recognizer
            info = self.lock(self.profile['recognizer']['profile'])
            rec_cfg = self.profile['recognizer']
            self._recognizer = Recognizer(self.settings.device, fast_default=bool(rec_cfg.get('fast_decode')),
                                          batch=int(rec_cfg.get('batch', 16)))
            if self._recognizer.checkpoint_sha256 != info['sha256']:
                raise model_lock.ModelLockError('VietOCR đang nạp không khớp manifest.')
        return self._recognizer

    # --------------------------------------------------------------- dispatch
    def __call__(self, job, ctx):
        if job['kind'] == 'process':
            return self.process(job, ctx)
        if job['kind'] == 'export':
            return self.export(job, ctx)
        raise ValueError(f"job kind không hỗ trợ: {job['kind']}")

    def _stage(self, job_id, page_id, stage, started, result, output_ref=None, state='SUCCEEDED'):
        result = {**result, 'ms': round((time.perf_counter() - started) * 1000, 1)}
        self.store.add_stage(job_id, page_id, stage, state, result, output_ref, started_at=iso(now_utc()),
                             finished_at=iso(now_utc()))

    # ----------------------------------------------------------------- process
    def process(self, job, ctx):
        doc = self.store.get_document(job['document_id'])
        pages = self.store.list_pages(doc['id'])
        wanted = set(job['spec'].get('page_ids') or [])
        if wanted:
            pages = [p for p in pages if p['id'] in wanted]
        results, user_warnings, failed_ids = [], [], []
        for number, page in enumerate(pages):
            ctx.check_cancel()
            base = 100 * number / len(pages)

            def progress(done_weight, base=base):
                ctx.progress(base + done_weight * (100 / len(pages)) / 100)
            try:
                results.append(self.process_page(job['id'], page, ctx, progress))
            except PageDecodeError:
                results.append(self.failed_page(page, 'decode_failed'))
                user_warnings.append(DECODE_MESSAGE.format(n=page['page_index'] + 1))
                failed_ids.append(page['id'])
            except Exception as error:   # noqa: BLE001 - a page error must not hide other pages
                from .jobs import JobCancelled
                if isinstance(error, JobCancelled):
                    raise
                LOG.error('job %s page %s failed: %s', job['id'], page['id'], type(error).__name__)
                results.append(self.failed_page(page, f'page_failed:{type(error).__name__}'))
                user_warnings.append(PAGE_MESSAGE.format(n=page['page_index'] + 1))
                failed_ids.append(page['id'])
        spec = {**job['spec'], 'failed_page_ids': failed_ids}
        if len(failed_ids) == len(results):
            return {'status': 'FAILED', 'error_code': 'ALL_PAGES_FAILED', 'warnings': user_warnings, 'spec': spec}
        started = time.perf_counter()
        warnings = []
        if not self.profile['enhance'].get('calibrated', False) and self.profile['enhance']['mode'] != 'raw':
            warnings.append('enhance_uncalibrated')
        warnings += ['quality_not_evaluated', 'layout_heuristic_paragraphs_only']
        refs = sorted({info['ref'] for info in self.locked.values()})
        revision_id = new_id()
        ir = build_ir(doc, job['id'], revision_id, results, refs, self.profile_sha, iso(now_utc()),
                      self.profile.get('low_confidence_threshold'), warnings)
        from validate_contracts import validate_semantics
        validate_semantics(ir)                       # schema + F01 semantics before persisting (schema.sql note)
        revision = self.store.create_revision(doc['id'], job['id'], ir, job['requested_by'], rev_id=revision_id)
        for page in pages:
            if page['id'] not in failed_ids:
                self._stage(job['id'], page['id'], 'ir', started, {'ir_sha': revision['ir_sha']})
        return {'status': 'PARTIAL' if failed_ids else 'SUCCEEDED', 'revision_id': revision['id'],
                'warnings': user_warnings, 'spec': spec}

    def failed_page(self, page, reason):
        art = self.store.get_artifact(page['original_artifact_id'])
        ref = {'artifact_id': art['id'], 'sha256': art['sha256'], 'mime': art['mime']}
        return {'page_id': page['id'], 'page_index': page['page_index'], 'status': 'failed',
                'width': art['width_px'] or 1, 'height': art['height_px'] or 1,
                'source_width': art['width_px'] or 1, 'source_height': art['height_px'] or 1,
                'original': ref, 'selected': ref, 'matrix': np.eye(3).tolist(), 'lines': [], 'warnings': [reason]}

    def _save(self, doc_id, kind, img):
        h, w = img.shape[:2]
        return self.store.put_artifact(doc_id, kind, encode_png(img), 'image/png', w, h)

    def process_page(self, job_id, page, ctx, progress):
        from .adapters import enhance as enhance_adapter
        from .adapters.geometry import rectify
        from .adapters.lines import find_lines
        doc_id = page['document_id']
        original = self.store.get_artifact(page['original_artifact_id'])
        prepare = dict(page['prepare_json'] or {})
        # geometry
        started = time.perf_counter()
        source = decode_image(self.store.read_artifact(original['id']))
        rectified, matrix, info = rectify(source, prepare.get('corners'), prepare.get('rotation', 0),
                                          auto=prepare.get('corners') is None)
        long_side = int(self.profile.get('canonical_long_side') or 0)
        if long_side and max(rectified.shape[:2]) > long_side:
            import cv2
            scale = long_side / max(rectified.shape[:2])
            rectified = cv2.resize(rectified, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            matrix = np.diag([scale, scale, 1.0]) @ matrix
        rect_art = self._save(doc_id, 'rectified', rectified)
        self._stage(job_id, page['id'], 'geometry', started, {**info, 'size': list(rectified.shape[1::-1])}, rect_art['id'])
        progress(5)
        # quality (US2)
        started = time.perf_counter()
        self._stage(job_id, page['id'], 'quality', started, {'status': 'not_evaluated'}, state='SKIPPED')
        ctx.check_cancel()
        progress(7)
        # enhance
        started = time.perf_counter()
        mode = self.profile['enhance']['mode']
        profile_id = enhance_adapter.profile_for(mode)
        sha = self.lock(profile_id)['sha256'] if profile_id else None
        tile = self.profile['enhance'].get('tile') or None
        enhanced, record = enhance_adapter.enhance(rectified, mode, self.settings.device, self.locked, tile=tile)
        record.update(calibrated=bool(self.profile['enhance'].get('calibrated', False)),
                      reason=self.profile['enhance'].get('reason', ''))
        prepare['enhance'] = record
        self.store.set_prepare(page['id'], prepare)
        enh_art = self._save(doc_id, 'enhanced', enhanced) if profile_id else rect_art
        self._stage(job_id, page['id'], 'enhance', started, {'mode': mode, 'model_sha': sha}, enh_art['id'])
        ctx.check_cancel()
        progress(50)
        # lines
        started = time.perf_counter()
        selected, deskew_matrix, boxes, degrees = find_lines(enhanced, color_ref=rectified)
        matrix = deskew_matrix @ matrix
        sel_art = enh_art if selected is enhanced else self._save(doc_id, 'selected', selected)
        self._stage(job_id, page['id'], 'lines', started, {'count': len(boxes), 'skew_deg': round(degrees, 3)}, sel_art['id'])
        ctx.check_cancel()
        progress(58)
        # recognize
        started = time.perf_counter()
        recognizer = self.recognizer() if boxes else None
        read = recognizer.read_boxes(selected, boxes) if boxes else []
        lines = [{'bbox': list(box), 'text': text, 'confidence': confidence}
                 for box, (text, confidence) in zip(boxes, read) if any(ch.isalnum() for ch in text)]
        self._stage(job_id, page['id'], 'recognize', started,
                    {'count': len(lines), 'model_sha': recognizer.checkpoint_sha256 if recognizer else None})
        progress(98)

        def ref(art):
            return {'artifact_id': art['id'], 'sha256': art['sha256'], 'mime': art['mime']}
        h, w = selected.shape[:2]
        return {'page_id': page['id'], 'page_index': page['page_index'], 'status': 'ready', 'width': w, 'height': h,
                'source_width': original['width_px'], 'source_height': original['height_px'],
                'original': ref(original), 'selected': ref(sel_art), 'matrix': (matrix / matrix[2, 2]).tolist(),
                'lines': lines, 'warnings': []}

    # ------------------------------------------------------------------ export
    def export(self, job, ctx):
        from .export.docx_writer import write_docx
        spec = job['spec']
        revision = self.store.get_revision(spec['revision_id'])
        started = time.perf_counter()
        data = write_docx(revision['ir'], self.profile.get('low_confidence_threshold'))
        art = self.store.put_artifact(job['document_id'], 'export', data, DOCX_MIME, None, None)
        failed = [p['page_index'] + 1 for p in revision['ir']['pages'] if p['status'] == 'failed']
        warnings = [f'Trang lỗi không có nội dung: {", ".join(map(str, failed))}'] if failed else []
        low = low_confidence_lines(revision['ir'])
        export = self.store.create_export(job['document_id'], revision['id'], job['id'], art['id'], spec['format'],
                                          spec['mode'], spec.get('pdf_kind'),
                                          {'warnings': warnings, 'writer': 'docx_writer.reflow.v1',
                                           'low_confidence_lines': low,
                                           'ir_sha': revision['ir_sha'],
                                           'ms': round((time.perf_counter() - started) * 1000, 1)})
        return {'status': 'SUCCEEDED', 'output_id': export['id'], 'revision_id': revision['id'], 'warnings': warnings}
