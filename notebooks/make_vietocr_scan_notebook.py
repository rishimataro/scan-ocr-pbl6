"""Build the standalone Colab notebook with the current project modules embedded."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "vietocr_scan_inputs.py", "vietocr_scan_data.py", "vietocr_scan_eval.py",
    "vietocr_scan_run.py", "vietocr_scan_store.py", "vietocr_scan_train.py",
)


def cell(kind, source, **metadata):
    return {"cell_type": kind, "metadata": {}, "source": source.splitlines(keepends=True), **metadata}


def detector_source():
    original = (ROOT / "src/ocr_pipeline.py").read_text(encoding="utf-8")
    tree = ast.parse(original)
    names = {"_ink", "_runs", "_pitch", "_smooth", "detect_lines"}
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in functions} != names:
        raise ValueError("Thiếu một trong các hàm của bộ phát hiện dòng.")
    lines = original.splitlines(keepends=True)
    result = ['"""Bộ phát hiện crop dòng trích từ src/ocr_pipeline.py."""',
              "import cv2", "import numpy as np", ""]
    for node in functions:
        result.extend(lines[node.lineno - 1:node.end_lineno])
        result.append("")
    return "\n".join(result)


def build():
    cells = [cell("markdown", """# VietOCR tiếng Việt — fine-tune trên ảnh scan sách

Curriculum chỉ còn hai chặng: S0 dùng [vietnamese-ocr-dataset-aggregated](https://huggingface.co/datasets/iAmHieu2012/vietnamese-ocr-dataset-aggregated/commit/2a70c7443c1c71e09d02e91e58758f70ffa8d9e1), S1 tiếp tục từ checkpoint tốt nhất S0 bằng `VietOCR Synthetic Dataset` đã có trên Drive. VieBookRead, OCR_documents_bluir_part_01 và OCR_12k không còn trong curriculum. Notebook giữ archive gốc, dữ liệu đã giải nén, manifest, nhãn được duyệt, checkpoint, log và kết quả trên Drive. Snapshot S0 có 3.516 ảnh với transcript có thể ở cấp đoạn văn nên cần pilot căn dòng. Model dùng [VietOCR 0.3.13](https://pypi.org/project/vietocr/0.3.13/).

## Cách chạy

1. Kết nối Colab với GPU và chạy các ô khởi tạo; notebook kiểm tra archive 7,7 GB trên Drive trước khi train.
2. Ở pilot, mở train.html để xem crop và sửa train.csv. Đặt status=ok cho chữ khớp hoàn toàn với nhãn mẫu. Đặt status=skip và ghi lý do vào note khi sai vùng hoặc không đọc được. Chạy kiểm tra lại cho đến khi tối thiểu 95% khớp chính xác.
3. Chuẩn bị toàn bộ dataset. Duyệt 200 dòng train và chép tay 350 dòng validation, 350 dòng test. Không sửa ID hay mẫu trong CSV. Validation phải hoàn tất trước khi train. Test chỉ chấm sau khi đã chọn model.
4. Fine-tune tuần tự S0 rồi S1. Nếu runtime dừng, mở lại notebook và chạy từ đầu; mỗi chặng có RUN_ID riêng, tự khôi phục batch kế tiếp từ checkpoint mới nhất đã xác minh trên Drive.

RUN_ID và hyperparameter bất biến sau khi run bắt đầu. Giữ RUN_ID `scan-ft1` cho S0 để có thể khôi phục run cũ; S1 dùng `scan-ft1-synthetic`. Mỗi RUN_ID chỉ chạy ở một Colab runtime tại một thời điểm. Mặc định là trọng số pretrained chính thức VietOCR vgg_transformer. Nếu có checkpoint VietOCR của nhóm, nhập đường dẫn Drive vào INITIAL_WEIGHTS và cấu hình tương ứng vào INITIAL_CONFIG.""")]
    cells.append(cell("code", """from pathlib import Path
import hashlib, json, os, shutil
import torch
from google.colab import drive
drive.mount('/content/drive')
ROOT = Path('/content/drive/MyDrive/PBL6/vietocr_scan')
WORK = Path('/content/vietocr_scan_work')
SRC = Path('/content/vietocr_scan_src')
SYNTH_SRC = Path('/content/vietocr_scan_synthetic_src')
SRC_S1 = Path('/content/vietocr_scan_s1_src')
for directory in (ROOT, WORK, SRC, SYNTH_SRC, SRC_S1):
    directory.mkdir(parents=True, exist_ok=True)
RUN_ID = 'scan-ft1'  # giữ nguyên để tiếp tục sau khi Colab ngắt
DATA_VERSION = 'hf-2a70c7443c1c71e09d02e91e58758f70ffa8d9e1-v1'
SYNTHETIC_FILE_ID = '1ssXBMdr31S6YVJmxE85wb39qjDTB0O1H'
SYNTHETIC_PARENT_ID = '14VMsVwQVCDrhRJVcFmwmRtS6DU_fHtZK'
SYNTHETIC_EXPECTED_BYTES = 7706859350
SYNTHETIC_ARCHIVE = ROOT / 'datasets' / 'ocr_dataset.zip'
INITIAL_WEIGHTS = None  # dùng pretrained VietOCR chính thức; notebook tự tải và lưu vào Drive
INITIAL_CONFIG = None   # dùng cấu hình vgg_transformer mặc định của VietOCR 0.3.13
CAMERA_DATA = None      # Drive chưa có esp32_pairs validation nên bỏ qua đánh giá camera
SEED, MAX_CHARS = 42, 120
BATCH_SIZE, LR, EPOCHS, PATIENCE = 16, 1e-5, 8, 3
if not torch.cuda.is_available():
    raise RuntimeError('Chọn Runtime > Change runtime type > GPU trước khi chạy notebook.')
DEVICE = 'cuda:0'
DATA_DIR = ROOT / 'datasets' / DATA_VERSION
PILOT_REVIEW = ROOT / 'review' / 'pilot'
FULL_REVIEW = DATA_DIR / 'review'
RUN_DIR = ROOT / 'runs' / RUN_ID
print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')
print('Dung lượng Drive còn trống (GiB):', round(shutil.disk_usage(ROOT).free / 2**30, 1))
if not SYNTHETIC_ARCHIVE.is_file():
    raise FileNotFoundError(f'File synthetic cần có ở Drive: {SYNTHETIC_ARCHIVE}')
if SYNTHETIC_ARCHIVE.stat().st_size != SYNTHETIC_EXPECTED_BYTES:
    raise OSError(f'Kích thước {SYNTHETIC_ARCHIVE.name} không khớp file Drive {SYNTHETIC_FILE_ID}.')
print('VietOCR Synthetic Dataset:', SYNTHETIC_ARCHIVE, '| bytes:', SYNTHETIC_ARCHIVE.stat().st_size)
""", execution_count=None, outputs=[]))
    cells.append(cell("code", """import subprocess, sys, hashlib
WHEEL_SHA256 = '07b3777e5176b0d733cb056b68bd817371605f4b3514795fbf91ad4e181b8ccf'
dependency_dir = ROOT / 'dependencies'
dependency_dir.mkdir(parents=True, exist_ok=True)
wheel_dir = Path('/content/vietocr_wheels')
wheel_dir.mkdir(parents=True, exist_ok=True)
wheel_path = dependency_dir / 'vietocr-0.3.13-py3-none-any.whl'
if not wheel_path.is_file() or hashlib.sha256(wheel_path.read_bytes()).hexdigest() != WHEEL_SHA256:
    subprocess.run([sys.executable, '-m', 'pip', 'download', '-q', '--no-deps',
                    '--only-binary=:all:', '--dest', str(wheel_dir), 'vietocr==0.3.13'], check=True)
    downloaded = next(wheel_dir.glob('vietocr-0.3.13-*.whl'))
    if hashlib.sha256(downloaded.read_bytes()).hexdigest() != WHEEL_SHA256:
        raise RuntimeError('SHA-256 của wheel VietOCR 0.3.13 không khớp PyPI.')
    pending = wheel_path.with_name('.vietocr-0.3.13-py3-none-any.whl.pending')
    shutil.copyfile(downloaded, pending)
    if hashlib.sha256(pending.read_bytes()).hexdigest() != WHEEL_SHA256:
        raise OSError('Wheel VietOCR sao chép lên Drive bị sai checksum.')
    os.replace(pending, wheel_path)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--no-deps', str(wheel_path)], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q',
                'pyarrow', 'huggingface_hub', 'rapidfuzz', 'pyyaml', 'gdown', 'einops'], check=True)
import torch, torchvision, vietocr
print('torch', torch.__version__, '| torchvision', torchvision.__version__, '| VietOCR 0.3.13')
assert torch.cuda.is_available(), 'Chọn Runtime > Change runtime type > GPU trước khi train.'
""", execution_count=None, outputs=[]))
    cells.append(cell("code", """from google.colab import auth
auth.authenticate_user()
import google.auth
from googleapiclient.discovery import build
drive_credentials, _ = google.auth.default()
DRIVE_API = build('drive', 'v3', credentials=drive_credentials, cache_discovery=False)
synthetic_drive_meta = DRIVE_API.files().get(
    fileId=SYNTHETIC_FILE_ID,
    fields='id,name,size,parents,md5Checksum,modifiedTime,mimeType',
).execute()
if synthetic_drive_meta.get('name') != 'ocr_dataset.zip':
    raise ValueError(f"File ID trỏ tới tên bất ngờ: {synthetic_drive_meta.get('name')}")
if int(synthetic_drive_meta.get('size', -1)) != SYNTHETIC_EXPECTED_BYTES:
    raise ValueError('Kích thước file từ Drive API khác kích thước đã xác nhận.')
if SYNTHETIC_PARENT_ID not in synthetic_drive_meta.get('parents', []):
    raise ValueError('File synthetic không còn trong thư mục Drive datasets dự kiến.')
if not synthetic_drive_meta.get('md5Checksum'):
    raise ValueError('Drive API không trả MD5 của archive, không thể xác minh file được mount.')
quota = DRIVE_API.about().get(fields='storageQuota(limit,usage,usageInDrive)').execute().get('storageQuota', {})
quota_limit = int(quota['limit']) if quota.get('limit') else None
quota_used = int(quota.get('usage', quota.get('usageInDrive', 0)))
DRIVE_QUOTA_FREE = max(0, quota_limit - quota_used) if quota_limit is not None else None
print('Drive file ID đã xác minh:', synthetic_drive_meta['id'])
print('MD5 Drive:', synthetic_drive_meta.get('md5Checksum', 'không có'))
print('Drive quota còn lại:', f'{DRIVE_QUOTA_FREE / 2**30:.1f} GiB' if DRIVE_QUOTA_FREE is not None else 'không giới hạn')
""", execution_count=None, outputs=[]))
    for filename in MODULES:
        code = (ROOT / "src" / filename).read_text(encoding="utf-8")
        cells.append(cell("code", f"%%writefile /content/vietocr_scan_src/{filename}\n" + code,
                          execution_count=None, outputs=[]))
    synthetic_module = (ROOT / "src" / "vietocr_scan_synthetic.py").read_text(encoding="utf-8")
    cells.append(cell("code", "%%writefile /content/vietocr_scan_synthetic_src/vietocr_scan_synthetic.py\n" + synthetic_module,
                      execution_count=None, outputs=[]))
    cells.append(cell("code", "%%writefile /content/vietocr_scan_src/ocr_pipeline.py\n" + detector_source(),
                      execution_count=None, outputs=[]))
    cells.append(cell("code", """import sys
from pathlib import Path
SRC = Path('/content/vietocr_scan_src')
sys.path.insert(0, str(SRC))
SYNTH_SRC = Path('/content/vietocr_scan_synthetic_src')
sys.path.insert(0, str(SYNTH_SRC))
from vietocr_scan_inputs import ensure_snapshot, ensure_base_model
from vietocr_scan_data import prepare_data, load_rows
from vietocr_scan_eval import prepare_reviews, audit_summary, select_evaluation, load_camera_rows, compare_predictions
from vietocr_scan_run import archive_run, run_directory, write_json
from vietocr_scan_train import fit, evaluate
from vietocr_scan_synthetic import extract_zip_resumable, discover_synthetic_rows, exclude_protected_duplicates
import pyarrow, huggingface_hub, PIL
stamp = __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime('%Y%m%dT%H%M%SZ')
environment_dir = ROOT / 'runs' / RUN_ID / 'environment'
environment_dir.mkdir(parents=True, exist_ok=True)
freeze = subprocess.run([sys.executable, '-m', 'pip', 'freeze'], capture_output=True, text=True, check=True).stdout
freeze_path = environment_dir / f'{stamp}_pip_freeze.txt'
freeze_path.write_text(freeze, encoding='utf-8')
runtime_record = {
    'time_utc': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
    'python': sys.version, 'torch': torch.__version__, 'torchvision': torchvision.__version__,
    'vietocr_wheel_sha256': WHEEL_SHA256, 'pyarrow': pyarrow.__version__,
    'huggingface_hub': huggingface_hub.__version__, 'pillow': PIL.__version__,
    'cuda_runtime': torch.version.cuda, 'pip_freeze': str(freeze_path.relative_to(ROOT / 'runs' / RUN_ID)),
    'pip_freeze_sha256': hashlib.sha256(freeze.encode('utf-8')).hexdigest(),
    'gpu': torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU',
}
runtime_log = run_directory(ROOT, RUN_ID) / 'runtime_sessions.json'
runtime_log.parent.mkdir(parents=True, exist_ok=True)
runtime_sessions = json.loads(runtime_log.read_text(encoding='utf-8')) if runtime_log.exists() else []
runtime_sessions.append(runtime_record)
pending = runtime_log.with_name('.runtime_sessions.json.pending')
pending.write_text(json.dumps(runtime_sessions, ensure_ascii=False, indent=2), encoding='utf-8')
os.replace(pending, runtime_log)
print('Môi trường runtime đã ghi vào:', runtime_log)
print('Đã nạp mã notebook độc lập.')
""", execution_count=None, outputs=[]))
    cells.append(cell("code", """raw_dir = ensure_snapshot(ROOT)
snapshot_meta = json.loads((raw_dir / 'snapshot.json').read_text(encoding='utf-8'))
print(f"{snapshot_meta['rows']:,} hàng · {len(snapshot_meta['files'])} Parquet · "
      f"{sum(f['size'] for f in snapshot_meta['files']) / 2**20:.1f} MiB")
print('Revision:', snapshot_meta['revision'])
""", execution_count=None, outputs=[]))
    cells.append(cell("markdown", """## 1. Pilot trên 100 ảnh train

Mở train.html để so ảnh với transcript gốc. Điền CSV chép tay rồi chạy ô kiểm tra. Pilot lấy riêng trong cụm train. Nếu chưa đạt 95%, sửa nhãn/căn dòng và thử lại trước khi tạo dữ liệu lớn."""))
    cells.append(cell("code", """from vietocr.tool.config import Cfg
from vietocr.tool.predictor import Predictor
config, BASE_WEIGHTS, BASE_SHA = ensure_base_model(ROOT, INITIAL_WEIGHTS or None, INITIAL_CONFIG or None)
config['device'] = DEVICE
config['weights'] = str(BASE_WEIGHTS)
config['cnn']['pretrained'] = False
config['predictor']['beamsearch'] = False
PREDICTOR = Predictor(Cfg(config))
VOCAB = sorted(PREDICTOR.vocab.c2i)
BASE_CONFIG_SHA = hashlib.sha256((BASE_WEIGHTS.parent / 'config.yml').read_bytes()).hexdigest()
prep_source_sha = hashlib.sha256((SRC / 'vietocr_scan_data.py').read_bytes() +
                                 (SRC / 'ocr_pipeline.py').read_bytes()).hexdigest()
DATA_VERSION = f'hf-2a70c7443c1c71e09d02e91e58758f70ffa8d9e1-v1-{BASE_SHA[:12]}-{BASE_CONFIG_SHA[:12]}-{prep_source_sha[:12]}'
DATA_DIR = ROOT / 'datasets' / DATA_VERSION
pilot_dir = ROOT / 'datasets' / f'pilot-{BASE_SHA[:12]}-{BASE_CONFIG_SHA[:12]}-{prep_source_sha[:12]}'
prepare_data(raw_dir, pilot_dir, WORK, PREDICTOR.predict_batch, VOCAB,
             seed=SEED, max_chars=MAX_CHARS,
             recognizer_id=BASE_SHA + BASE_CONFIG_SHA + prep_source_sha, pilot_only=True)
pilot_rows = load_rows(pilot_dir, WORK)
prepare_reviews({'train': pilot_rows['train']}, PILOT_REVIEW, seed=SEED, train_n=200)
from IPython.display import HTML, display
display(HTML(filename=str(PILOT_REVIEW / 'train.html')))
print('Hoàn tất và lưu lại CSV trên Drive:', PILOT_REVIEW / 'train.csv')
""", execution_count=None, outputs=[]))
    cells.append(cell("code", """pilot_audit = audit_summary(pilot_rows['train'], PILOT_REVIEW)
print(json.dumps(pilot_audit, ensure_ascii=False, indent=2))
if not pilot_audit['accepted']:
    raise RuntimeError('Hoàn tất train.csv và đạt ít nhất 95% khớp tuyệt đối.')
""", execution_count=None, outputs=[]))
    cells.append(cell("markdown", """## 2. Chuẩn bị toàn bộ dữ liệu và duyệt nhãn

Chỉ chạy sau khi pilot đạt ngưỡng. Hoàn tất CSV train để audit pseudo-label. Validation và test được lấy mẫu theo cụm nguồn trước khi xem transcript giả, sau đó được chép tay. Mỗi tập cần tối thiểu 300 dòng hợp lệ."""))
    cells.append(cell("code", """prepare_data(raw_dir, DATA_DIR, WORK, PREDICTOR.predict_batch, VOCAB,
             seed=SEED, max_chars=MAX_CHARS,
             recognizer_id=BASE_SHA + BASE_CONFIG_SHA + prep_source_sha)
rows = load_rows(DATA_DIR, WORK)
prepare_reviews({'train': rows['train'], 'val': rows['val'], 'test': rows['test']},
                FULL_REVIEW, seed=SEED, train_n=200, gold_n=350)
dataset_info = json.loads((DATA_DIR / 'dataset.json').read_text(encoding='utf-8'))
print('Nguồn đã xử lý:', dataset_info['source_count'])
print('Dòng giữ theo tập:', dataset_info['accepted'])
print('Lý do loại/cần xem lại:', dataset_info['reason_counts'])
display(HTML(filename=str(FULL_REVIEW / 'train.html')))
display(HTML(filename=str(FULL_REVIEW / 'val.html')))
display(HTML(filename=str(FULL_REVIEW / 'test.html')))
print('CSV cần hoàn tất trên Drive:', FULL_REVIEW)
""", execution_count=None, outputs=[]))
    cells.append(cell("code", """full_audit = audit_summary(rows['train'], FULL_REVIEW)
val_rows, VAL_KIND = select_evaluation(rows['val'], FULL_REVIEW, 'val')
test_rows, TEST_KIND = select_evaluation(rows['test'], FULL_REVIEW, 'test')
if not full_audit['accepted']:
    raise RuntimeError('Hoàn tất train.csv và xác minh ít nhất 95% nhãn pseudo đúng.')
if VAL_KIND != 'gold' or len(val_rows) < 300:
    raise RuntimeError('Validation cần tối thiểu 300 dòng đã chép tay.')
if TEST_KIND != 'gold' or len(test_rows) < 300:
    raise RuntimeError('Test cần tối thiểu 300 dòng đã chép tay trước khi train để khóa chống rò rỉ.')
camera_val = load_camera_rows(CAMERA_DATA or None, 'val')
print('Audit train:', json.dumps(full_audit, ensure_ascii=False))
print('Validation:', VAL_KIND, '| số dòng:', len(val_rows))
print('Test đã khóa trước train:', TEST_KIND, '| số dòng:', len(test_rows))
print('Camera validation:', {key: len(value) for key, value in camera_val.items()} or 'chưa cung cấp')
""", execution_count=None, outputs=[]))
    cells.append(cell("markdown", """## 3. Chuẩn bị và audit VietOCR Synthetic Dataset

Archive gốc được giữ tại `datasets/ocr_dataset.zip`. Notebook giải nén an toàn theo từng file vào `raw/vietocr_synthetic/extracted`, có thể chạy lại sau khi Colab ngắt. Dữ liệu synthetic có split validation/test thì các split đó bị loại khỏi train. Trước S0, notebook loại trùng nhãn/ảnh với gold book validation/test và tạo manifest bất biến trên Drive. Kiểm tra 200 nhãn train bằng mắt; chỉ tiếp tục khi audit đạt ít nhất 95%."""))
    cells.append(cell("code", """from zipfile import ZipFile
SYNTHETIC_IDENTITY = {
    'file_id': synthetic_drive_meta['id'], 'parent_id': synthetic_drive_meta['parents'][0],
    'name': synthetic_drive_meta['name'], 'size_bytes': int(synthetic_drive_meta['size']),
    'md5': synthetic_drive_meta.get('md5Checksum'), 'modified_time': synthetic_drive_meta.get('modifiedTime'),
}
SYNTHETIC_EXTRACTED = ROOT / 'raw' / 'vietocr_synthetic' / 'extracted'
SYNTHETIC_CACHE = ROOT / 'datasets' / 'vietocr_synthetic'
SYNTHETIC_CACHE.mkdir(parents=True, exist_ok=True)
SYNTHETIC_SOURCE_SHA = hashlib.sha256((SYNTH_SRC / 'vietocr_scan_synthetic.py').read_bytes()).hexdigest()
source_receipt_path = ROOT / 'raw' / 'vietocr_synthetic' / 'source_manifest.json'
source_receipt_path.parent.mkdir(parents=True, exist_ok=True)
source_receipt = json.loads(source_receipt_path.read_text(encoding='utf-8')) if source_receipt_path.exists() else {}
source_identity = {
    'file_id': synthetic_drive_meta['id'], 'name': synthetic_drive_meta['name'],
    'size_bytes': int(synthetic_drive_meta['size']), 'md5': synthetic_drive_meta['md5Checksum'],
    'modified_time': synthetic_drive_meta.get('modifiedTime'),
}
if source_receipt.get('identity') != source_identity or source_receipt.get('verified') is not True:
    with SYNTHETIC_ARCHIVE.open('rb') as archive_file:
        local_md5 = hashlib.file_digest(archive_file, 'md5').hexdigest()
    if local_md5 != source_identity['md5']:
        raise OSError('MD5 của ZIP đã mount không khớp checksum Google Drive; dừng trước khi train.')
    pending_receipt = source_receipt_path.with_name('.source_manifest.json.pending')
    pending_receipt.write_text(json.dumps({'identity': source_identity, 'verified': True}, indent=2), encoding='utf-8')
    os.replace(pending_receipt, source_receipt_path)
    print('MD5 archive khớp Google Drive.')
protected_rows = [*rows['val'], *rows['test'], *val_rows, *test_rows]
protected_sha = hashlib.sha256(json.dumps(
    sorted((item['id'], item['text']) for item in protected_rows), ensure_ascii=False).encode('utf-8')).hexdigest()
cache_meta_path = SYNTHETIC_CACHE / 'dataset.json'
cache_rows_path = SYNTHETIC_CACHE / 'train.jsonl'
cached_meta = json.loads(cache_meta_path.read_text(encoding='utf-8')) if cache_meta_path.exists() else {}
cache_matches = (cached_meta.get('source') == SYNTHETIC_IDENTITY
                 and cached_meta.get('source_sha256') == SYNTHETIC_SOURCE_SHA
                 and cached_meta.get('protected_sha256') == protected_sha
                 and cache_rows_path.is_file())
if cache_matches:
    synthetic_rows = [json.loads(line) for line in cache_rows_path.read_text(encoding='utf-8').splitlines()]
    if any(not Path(item['path']).is_file() for item in synthetic_rows):
        cache_matches = False
if not cache_matches:
    with ZipFile(SYNTHETIC_ARCHIVE) as zipped:
        uncompressed_bytes = sum(item.file_size for item in zipped.infolist() if not item.is_dir())
        source_files = sum(not item.is_dir() for item in zipped.infolist())
    print(f'Archive: {source_files:,} files · {uncompressed_bytes / 2**30:.1f} GiB uncompressed')
    reserved_bytes = 12 * 2**30
    extraction_quota = max(0, DRIVE_QUOTA_FREE - reserved_bytes) if DRIVE_QUOTA_FREE is not None else None
    extraction = extract_zip_resumable(SYNTHETIC_ARCHIVE, SYNTHETIC_EXTRACTED, SYNTHETIC_IDENTITY,
                                      quota_free=extraction_quota)
    synthetic_rows, synthetic_stats = discover_synthetic_rows(SYNTHETIC_EXTRACTED, VOCAB, MAX_CHARS)
    synthetic_rows, dedup_stats = exclude_protected_duplicates(synthetic_rows, protected_rows)
    rows_digest = hashlib.sha256(''.join(
        json.dumps([item['id'], item['text'], item['group']], ensure_ascii=False) + '\\n'
        for item in synthetic_rows).encode('utf-8')).hexdigest()
    temporary_rows = cache_rows_path.with_name('.train.jsonl.pending')
    temporary_rows.write_text(''.join(json.dumps(item, ensure_ascii=False) + '\\n' for item in synthetic_rows), encoding='utf-8')
    os.replace(temporary_rows, cache_rows_path)
    cached_meta = {
        'source': SYNTHETIC_IDENTITY, 'source_sha256': SYNTHETIC_SOURCE_SHA,
        'protected_sha256': protected_sha, 'rows_sha256': rows_digest,
        'extraction_file_count': extraction['file_count'], 'extraction_bytes': extraction['uncompressed_bytes'],
        'synthetic_stats': synthetic_stats, 'dedup_stats': dedup_stats, 'train_rows': len(synthetic_rows),
    }
    temporary_meta = cache_meta_path.with_name('.dataset.json.pending')
    temporary_meta.write_text(json.dumps(cached_meta, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary_meta, cache_meta_path)
else:
    print('Dùng manifest synthetic đã chuẩn bị trước:', cache_rows_path)
SYNTHETIC_DATA_VERSION = (f"vietocr-synth-{SYNTHETIC_FILE_ID[-8:]}-"
                          f"{synthetic_drive_meta['md5Checksum'][:8]}-{cached_meta['rows_sha256'][:12]}-v1")
SYNTHETIC_DATA_DIR = ROOT / 'datasets' / SYNTHETIC_DATA_VERSION
SYNTHETIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
for artifact_name in ('train.jsonl', 'dataset.json'):
    source_artifact = cache_rows_path if artifact_name == 'train.jsonl' else cache_meta_path
    target_artifact = SYNTHETIC_DATA_DIR / artifact_name
    if not target_artifact.is_file() or target_artifact.stat().st_size != source_artifact.stat().st_size:
        pending_artifact = target_artifact.with_name('.' + target_artifact.name + '.pending')
        shutil.copyfile(source_artifact, pending_artifact)
        os.replace(pending_artifact, target_artifact)
SYNTH_REVIEW = ROOT / 'review' / SYNTHETIC_DATA_VERSION
prepare_reviews({'train': synthetic_rows}, SYNTH_REVIEW, seed=SEED, train_n=200)
print('Số dòng synthetic:', len(synthetic_rows))
print('Lý do lọc:', json.dumps(cached_meta.get('dedup_stats', {}), ensure_ascii=False))
print('Manifest:', cache_meta_path)
display(HTML(filename=str(SYNTH_REVIEW / 'train.html')))
print('Audit CSV cần hoàn tất:', SYNTH_REVIEW / 'train.csv')
""", execution_count=None, outputs=[]))
    cells.append(cell("code", """synthetic_audit = audit_summary(synthetic_rows, SYNTH_REVIEW)
print(json.dumps(synthetic_audit, ensure_ascii=False, indent=2))
if not synthetic_audit['accepted']:
    raise RuntimeError('Hoàn tất synthetic train.csv và xác minh ít nhất 95% nhãn đúng trước khi train S0.')
""", execution_count=None, outputs=[]))
    cells.append(cell("markdown", """## 4. Fine-tune S0 và khôi phục sau ngắt

Trainer ghi checkpoint đầu mỗi run, mỗi epoch và mỗi 15 phút. Giữ đầy đủ mọi checkpoint epoch cùng hai checkpoint trung gian gần nhất. Mỗi checkpoint gồm model, optimizer, scheduler, RNG, vị trí batch, lịch học, lịch sử loss và hash dữ liệu. Tệp được đọc lại và kiểm tra SHA-256 từ Drive trước khi đánh dấu hoàn tất. Sau khi runtime dừng, dùng cùng RUN_ID và chạy lại đến ô này."""))
    cells.append(cell("code", """dataset_signature = json.loads((DATA_DIR / 'dataset.json').read_text(encoding='utf-8'))['signature']
settings = {
    'run_id': RUN_ID, 'dataset_version': DATA_VERSION, 'dataset_signature': dataset_signature,
    'base_weights_sha256': BASE_SHA, 'base_config_sha256': BASE_CONFIG_SHA,
    'preprocessing_sha256': prep_source_sha,
    'seed': SEED, 'epochs': EPOCHS, 'batch_size': BATCH_SIZE, 'learning_rate': LR,
    'patience': PATIENCE, 'max_chars': MAX_CHARS, 'validation': VAL_KIND,
    'camera_validation': sorted(camera_val), 'device': DEVICE, 'vietocr': '0.3.13',
    'vietocr_wheel_sha256': WHEEL_SHA256,
}
RUN_DIR = run_directory(ROOT, RUN_ID)
signature = archive_run(RUN_DIR, settings, SRC)
progress = fit(PREDICTOR, rows['train'], val_rows, RUN_DIR, signature,
               epochs=EPOCHS, batch_size=BATCH_SIZE, lr=LR, seed=SEED, patience=PATIENCE,
               checkpoint_minutes=15, camera_val=camera_val)
print(json.dumps({k: progress[k] for k in ('global_step', 'next_epoch', 'best', 'stopped')},
                 ensure_ascii=False, indent=2))
print('Checkpoint gần nhất:', RUN_DIR / 'checkpoints' / 'latest.json')
print('Model tốt nhất cho scan:', RUN_DIR / 'best_scan.pth')
S0_RUN_ID, S0_RUN_DIR, S0_PROGRESS = RUN_ID, RUN_DIR, progress
S0_BEST_WEIGHTS = S0_RUN_DIR / 'best_scan.pth'
if not S0_BEST_WEIGHTS.is_file():
    raise FileNotFoundError('S0 chưa tạo best_scan.pth; chưa thể bắt đầu S1.')
with S0_BEST_WEIGHTS.open('rb') as checkpoint_file:
    S0_BEST_SHA = hashlib.file_digest(checkpoint_file, 'sha256').hexdigest()
write_json(S0_RUN_DIR / 'stage.json', {
    'stage': 'S0', 'dataset': 'iAmHieu2012/vietnamese-ocr-dataset-aggregated',
    'status': 'complete' if progress['stopped'] or progress['next_epoch'] > EPOCHS else 'incomplete',
    'best_weights': S0_BEST_WEIGHTS.name, 'best_weights_sha256': S0_BEST_SHA,
    'best_book_val_cer': progress['best']['best_scan']['cer'], 'next_epoch': progress['next_epoch'],
})
""", execution_count=None, outputs=[]))
    cells.append(cell("markdown", """## 5. Fine-tune S1 bằng VietOCR Synthetic Dataset

S1 khởi tạo từ `scan-ft1/best_scan.pth`, dùng LR thấp hơn (`5e-6`) và tối đa 4 epoch. Mỗi lần Colab mở lại, S0 được xác minh và S1 tiếp tục từ checkpoint gần nhất của chính run S1. Chỉ promote S1 nếu CER trên cùng gold book validation tốt hơn S0; nếu không, giữ S0 làm model cuối. Train chỉ dùng các mẫu synthetic đã audit, sau khi loại trùng với validation/test sách."""))
    cells.append(cell("code", """if not (S0_RUN_DIR / 'stage.json').is_file():
    raise FileNotFoundError('Thiếu stage.json của S0; chạy xong S0 trước.')
parent_stage = json.loads((S0_RUN_DIR / 'stage.json').read_text(encoding='utf-8'))
if parent_stage.get('status') != 'complete' or parent_stage.get('best_weights_sha256') != S0_BEST_SHA:
    raise RuntimeError('Checkpoint cha S0 chưa hoàn tất hoặc hash không khớp.')
S1_RUN_ID = 'scan-ft1-synthetic'
S1_RUN_DIR = run_directory(ROOT, S1_RUN_ID)
s1_config = dict(config)
s1_config['device'] = DEVICE
s1_config['weights'] = str(S0_BEST_WEIGHTS)
s1_predictor = Predictor(Cfg(s1_config))
SYNTHETIC_LR, SYNTHETIC_EPOCHS, SYNTHETIC_PATIENCE = 5e-6, 4, 2
SYNTHETIC_DATA_SIGNATURE = cached_meta['rows_sha256']
s1_settings = {
    'run_id': S1_RUN_ID, 'stage': 'S1', 'parent_run_id': S0_RUN_ID,
    'parent_weights_sha256': S0_BEST_SHA, 'dataset_version': SYNTHETIC_DATA_VERSION,
    'dataset_signature': SYNTHETIC_DATA_SIGNATURE, 'source_file_id': SYNTHETIC_FILE_ID,
    'preprocessing_sha256': SYNTHETIC_SOURCE_SHA, 'base_config_sha256': BASE_CONFIG_SHA,
    'seed': SEED, 'epochs': SYNTHETIC_EPOCHS, 'batch_size': BATCH_SIZE,
    'learning_rate': SYNTHETIC_LR, 'patience': SYNTHETIC_PATIENCE,
    'max_chars': MAX_CHARS, 'validation': VAL_KIND, 'camera_validation': sorted(camera_val),
    'device': DEVICE, 'vietocr': '0.3.13', 'vietocr_wheel_sha256': WHEEL_SHA256,
}
SRC_S1.mkdir(parents=True, exist_ok=True)
for source_file in SRC.glob('*.py'):
    shutil.copyfile(source_file, SRC_S1 / source_file.name)
shutil.copyfile(SYNTH_SRC / 'vietocr_scan_synthetic.py', SRC_S1 / 'vietocr_scan_synthetic.py')
S1_SIGNATURE = archive_run(S1_RUN_DIR, s1_settings, SRC_S1)
S1_PROGRESS = fit(s1_predictor, synthetic_rows, val_rows, S1_RUN_DIR, S1_SIGNATURE,
                  epochs=SYNTHETIC_EPOCHS, batch_size=BATCH_SIZE, lr=SYNTHETIC_LR,
                  seed=SEED, patience=SYNTHETIC_PATIENCE, checkpoint_minutes=15, camera_val=camera_val)
S1_BEST_WEIGHTS = S1_RUN_DIR / 'best_scan.pth'
if not S1_BEST_WEIGHTS.is_file():
    raise FileNotFoundError('S1 chưa tạo best_scan.pth.')
with S1_BEST_WEIGHTS.open('rb') as checkpoint_file:
    S1_BEST_SHA = hashlib.file_digest(checkpoint_file, 'sha256').hexdigest()
write_json(S1_RUN_DIR / 'stage.json', {
    'stage': 'S1', 'dataset': 'VietOCR Synthetic Dataset', 'source_file_id': SYNTHETIC_FILE_ID,
    'parent_run_id': S0_RUN_ID, 'parent_weights_sha256': S0_BEST_SHA,
    'status': 'complete' if S1_PROGRESS['stopped'] or S1_PROGRESS['next_epoch'] > SYNTHETIC_EPOCHS else 'incomplete',
    'best_weights': S1_BEST_WEIGHTS.name, 'best_weights_sha256': S1_BEST_SHA,
    'best_book_val_cer': S1_PROGRESS['best']['best_scan']['cer'],
    'next_epoch': S1_PROGRESS['next_epoch'],
})
if S1_PROGRESS['best']['best_scan']['cer'] <= S0_PROGRESS['best']['best_scan']['cer']:
    SELECTED_RUN_ID, SELECTED_WEIGHTS = S1_RUN_ID, S1_BEST_WEIGHTS
else:
    SELECTED_RUN_ID, SELECTED_WEIGHTS = S0_RUN_ID, S0_BEST_WEIGHTS
RUN_ID, RUN_DIR = SELECTED_RUN_ID, run_directory(ROOT, SELECTED_RUN_ID)
print('S0 CER book val:', f"{S0_PROGRESS['best']['best_scan']['cer']:.2%}")
print('S1 CER book val:', f"{S1_PROGRESS['best']['best_scan']['cer']:.2%}")
print('Checkpoint được chọn theo validation:', SELECTED_WEIGHTS)
""", execution_count=None, outputs=[]))
    cells.append(cell("markdown", """## 6. Đánh giá cuối

Chỉ chấm sau khi S0/S1 đã chọn bằng validation. Test gold được dùng trước train chỉ để loại mẫu trùng chính xác; ô này tính metric lần đầu, không dùng test để chọn checkpoint. So sánh init, S0 và checkpoint được chọn S0/S1 trên cùng các dòng."""))
    cells.append(cell("code", """if TEST_KIND != 'gold' or len(test_rows) < 300:
    raise RuntimeError('Test cần tối thiểu 300 dòng đã chép tay.')
def predictor_from_weights(path):
    final_config = dict(config)
    final_config['device'] = DEVICE
    final_config['weights'] = str(path)
    return Predictor(Cfg(final_config))
RESULT_DIR = ROOT / 'results' / 'vietocr_book' / 'scan-ft1-s0-s1-synthetic'
RESULT_DIR.mkdir(parents=True, exist_ok=True)
base_eval = predictor_from_weights(BASE_WEIGHTS)
candidate_eval = predictor_from_weights(SELECTED_WEIGHTS)
s0_eval = predictor_from_weights(S0_BEST_WEIGHTS)
s1_eval = predictor_from_weights(S1_BEST_WEIGHTS)
baseline = evaluate(base_eval, test_rows, RESULT_DIR / 'test_baseline.jsonl', BATCH_SIZE)
s0_metrics = evaluate(s0_eval, test_rows, RESULT_DIR / 'test_s0.jsonl', BATCH_SIZE)
s1_metrics = evaluate(s1_eval, test_rows, RESULT_DIR / 'test_s1.jsonl', BATCH_SIZE)
candidate = evaluate(candidate_eval, test_rows, RESULT_DIR / 'test_selected.jsonl', BATCH_SIZE)
for metrics in (baseline, s0_metrics, s1_metrics, candidate):
    metrics['character_accuracy'] = 1 - metrics['cer']
    metrics['exact_line_accuracy'] = metrics['exact']
base_rows = [json.loads(x) for x in (RESULT_DIR / 'test_baseline.jsonl').read_text(encoding='utf-8').splitlines()]
candidate_rows = [json.loads(x) for x in (RESULT_DIR / 'test_selected.jsonl').read_text(encoding='utf-8').splitlines()]
comparison = compare_predictions(test_rows, [x['hyp'] for x in base_rows],
                                 [x['hyp'] for x in candidate_rows], seed=SEED)
comparison.update(label_source=TEST_KIND, selected_run_id=SELECTED_RUN_ID,
                  baseline_metrics=baseline, s0_metrics=s0_metrics, s1_metrics=s1_metrics,
                  candidate_metrics=candidate,
                  target_character_accuracy_over_90=bool(10 * candidate['char_edits'] < candidate['chars']))
best_joint_path = S1_RUN_DIR / 'best_joint.pth'
if best_joint_path.is_file():
    joint_eval = predictor_from_weights(best_joint_path)
    joint_metrics = evaluate(joint_eval, test_rows, RESULT_DIR / 'test_best_joint.jsonl', BATCH_SIZE)
    joint_rows = [json.loads(x) for x in (RESULT_DIR / 'test_best_joint.jsonl').read_text(encoding='utf-8').splitlines()]
    comparison['best_joint_test'] = compare_predictions(
        test_rows, [x['hyp'] for x in base_rows], [x['hyp'] for x in joint_rows], seed=SEED)
    comparison['best_joint_test']['candidate_metrics'] = joint_metrics
camera_test = load_camera_rows(CAMERA_DATA or None, 'test')
for variant, camera_rows in camera_test.items():
    raw_metrics = evaluate(base_eval, camera_rows, RESULT_DIR / f'test_camera_{variant}_baseline.jsonl', BATCH_SIZE)
    scan_metrics = evaluate(candidate_eval, camera_rows, RESULT_DIR / f'test_camera_{variant}_selected.jsonl', BATCH_SIZE)
    camera_row = {'baseline': raw_metrics, 'best_scan': scan_metrics,
                  'best_scan_delta_cer': scan_metrics['cer'] - raw_metrics['cer'],
                  'best_scan_within_0_5_points': scan_metrics['cer'] <= raw_metrics['cer'] + .005}
    if best_joint_path.is_file():
        joint_eval = predictor_from_weights(best_joint_path)
        joint_metrics = evaluate(joint_eval, camera_rows, RESULT_DIR / f'test_camera_{variant}_best_joint.jsonl', BATCH_SIZE)
        camera_row.update(best_joint=joint_metrics,
                          best_joint_delta_cer=joint_metrics['cer'] - raw_metrics['cer'],
                          best_joint_within_0_5_points=joint_metrics['cer'] <= raw_metrics['cer'] + .005)
    comparison.setdefault('camera_test', {})[variant] = camera_row
report = RESULT_DIR / 'test_comparison.json'
temporary = report.with_name('.test_comparison.tmp')
temporary.write_text(json.dumps(comparison, ensure_ascii=False, indent=2), encoding='utf-8')
os.replace(temporary, report)
print(json.dumps(comparison, ensure_ascii=False, indent=2))
""", execution_count=None, outputs=[]))
    return {"cells": cells, "metadata": {
        "colab": {"name": "PBL6_Colab_VietOCR_Scan_S0_S1_Synthetic.ipynb", "provenance": [], "gpuType": "T4"},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": f"{sys.version_info.major}.{sys.version_info.minor}"},
    }, "nbformat": 4, "nbformat_minor": 5}


if __name__ == "__main__":
    output = ROOT / "notebooks/PBL6_Colab_VietOCR_Scan.ipynb"
    output.write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Created {output}")
