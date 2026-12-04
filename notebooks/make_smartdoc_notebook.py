"""Generate the SmartDoc-QA Colab notebook and optionally its source bundle.

Run from the project root after the trainer and adapter are present:
    python notebooks/make_smartdoc_notebook.py --bundle /path/to/new-bundle.zip
The bundle must be uploaded to MyDrive/PBL6/smartdoc_qa/setup/smartdoc_bundle.zip.
"""
from __future__ import annotations

import argparse
import json
import textwrap
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "PBL6_Colab_smartdoc_finetune.ipynb"
cells = []


def markdown(source: str) -> None:
    cells.append({"cell_type": "markdown", "metadata": {},
                  "source": textwrap.dedent(source).strip() + "\n"})


def code(source: str) -> None:
    source = textwrap.dedent(source).strip() + "\n"
    compile(source, "<notebook cell>", "exec")
    cells.append({"cell_type": "code", "execution_count": None, "metadata": {},
                  "outputs": [], "source": source})


markdown('''
# Fine-tune M4 với SmartDoc-QA

Notebook tạo một lượt chạy riêng, khởi tạo từ M4 và lưu dữ liệu, snapshot,
log và kết quả lên Drive. Chỉ sử dụng ảnh tham chiếu **đã xác minh** để tạo
nhòe tổng hợp; chưa tự ghép cặp nhòe thật, chưa đo OCR thật. Không diễn giải
điểm PSNR trên nhòe tổng hợp là kết quả trên ảnh chụp thật.

Chọn GPU ở Runtime → Change runtime type, rồi chạy từng ô. Chuẩn bị trên Drive:
`PBL6/smartdoc_qa/setup/smartdoc_bundle.zip` chứa mã hiện tại và checkpoint M4;
và `PBL6/smartdoc_qa/metadata/references.csv`, với cột `document_id,reference`.
`reference` là đường dẫn tương đối của ảnh nét trong thư mục giải nén. Chỉ đưa
vào CSV ảnh tham chiếu có ID tài liệu và độ nét được xác minh từ metadata thực.
Nếu chưa có CSV, ô kiểm tra sẽ dừng; không được tự đoán ảnh gốc.

Bản tải ZIP Zenodo 13,7 GB, bản giải nén, dữ liệu xử lý và mọi checkpoint đều
được giữ trên Drive. Kiểm tra quota thực tế trước khi chạy vì dung lượng cần
vượt xa 13,7 GB; Colab không luôn đọc được quota chính xác của Google Drive.
Nguồn dataset: https://zenodo.org/records/5293201. Xác nhận điều kiện sử dụng
và quyền truy cập theo giấy phép của tác giả; không phân phối lại bộ dữ liệu.
''')

code('''
import os, sys, json, shutil, subprocess, hashlib, urllib.request, zipfile, stat
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import torch

print('Python:', sys.version.split()[0], '| CPU:', os.cpu_count())
print('Disk tạm còn GiB:', round(shutil.disk_usage('/content').free / 2**30, 2))
GPU_AVAILABLE = torch.cuda.is_available()
if GPU_AVAILABLE:
    print('GPU:', torch.cuda.get_device_name(0), '| VRAM GiB:',
          round(torch.cuda.get_device_properties(0).total_memory / 2**30, 2))
else:
    print('KHÔNG CÓ GPU: chỉ kiểm tra/chuẩn bị dữ liệu; ô train sẽ dừng.')
''')

code('''
from google.colab import drive
if not os.path.ismount('/content/drive'):
    drive.mount('/content/drive')
if not os.path.ismount('/content/drive'):
    raise RuntimeError('Chưa gắn Drive; hãy xác thực và chạy lại ô này.')
BASE = Path('/content/drive/MyDrive/PBL6/smartdoc_qa')
BUNDLE = BASE / 'setup/smartdoc_bundle.zip'
RAW_ZIP = BASE / 'raw/Dataset SmartDoc-QA.zip'
RAW_DIR = BASE / 'extracted/zenodo_5293201'
REFERENCE_CSV = BASE / 'metadata/references.csv'
DATA_DIR = BASE / 'processed/smartdoc_refs_seed42_1024'
print('Đường dẫn Drive:', BASE)
print('ZIP mã:', BUNDLE.exists(), '| CSV ảnh nét:', REFERENCE_CSV.exists())
print('Quota Google Drive cần kiểm tra trong giao diện Drive; số liệu đĩa Colab không thay thế quota.')
''')

markdown('''
## Nạp mã và checkpoint

Tạo ZIP nguồn bằng `python notebooks/make_smartdoc_notebook.py --bundle ...`
trên máy, rồi đưa ZIP lên vị trí `setup` ở trên. Không dùng ZIP cũ vì có thể
thiếu các thay đổi cho fine-tune. Hash của bundle được lưu theo lượt chạy.
''')

code('''
if not BUNDLE.is_file():
    raise FileNotFoundError(f'Chưa có bundle mã tại {BUNDLE}')
CODE = Path('/content/smartdoc_source')
if CODE.exists():
    raise RuntimeError(f'{CODE} đã tồn tại trong runtime; khởi động lại runtime để tránh trộn mã.')
with zipfile.ZipFile(BUNDLE) as z:
    for entry in z.infolist():
        p = PurePosixPath(entry.filename)
        if p.is_absolute() or '..' in p.parts or chr(92) in entry.filename or stat.S_ISLNK(entry.external_attr >> 16):
            raise ValueError(f'Đường dẫn ZIP mã không an toàn: {entry.filename}')
    z.extractall(CODE)
sys.path.insert(0, str(CODE / 'notebooks'))
from smartdoc_workflow import create_run_dir, extract_verified_zip, file_hash
C = CODE / 'src'
M4 = CODE / 'models/retrain/m4_nafnet_all/best.pt'
for item in (C / 'smartdoc_prepare.py', C / 'train_restore.py', C / 'degrade.py', C / 'eval_sets.py', M4):
    if not item.is_file():
        raise FileNotFoundError(f'Bundle thiếu: {item}')
print('Bundle SHA256:', file_hash(BUNDLE))
print('M4 SHA256:', file_hash(M4))
''')

markdown('''
## Tải và kiểm tra dataset

Tệp ZIP tải thẳng vào Drive. Nếu tải gián đoạn, tệp `.part` được giữ lại để
kiểm tra; xóa hoặc di chuyển tệp `.part` sau khi xác nhận rồi chạy lại. Bản ZIP
đã có chỉ được dùng nếu MD5 khớp Zenodo. Việc giải nén không trộn vào thư mục
đã tồn tại chưa hoàn tất, và có thể mất nhiều thời gian.
''')

code('''
EXPECTED_MD5 = '643c5e54606626694b17ac5b8984baab'
URL = 'https://zenodo.org/records/5293201/files/Dataset%20SmartDoc-QA.zip?download=1'
RAW_ZIP.parent.mkdir(parents=True, exist_ok=True)
if not RAW_ZIP.exists():
    other_partial = RAW_ZIP.with_name(RAW_ZIP.name + '.partial')
    if other_partial.exists():
        raise FileExistsError(f'Có tải dataset đang diễn ra hoặc chưa hoàn tất: {other_partial}. '
                              'Không tải thêm; sau khi tải xong, kiểm tra MD5 rồi đổi tên thành .zip.')
    partial = RAW_ZIP.with_name(RAW_ZIP.name + '.part')
    if partial.exists():
        raise FileExistsError(f'Có bản tải chưa hoàn tất: {partial}')
    print('Đang tải 13,7 GB về Drive:', RAW_ZIP)
    with urllib.request.urlopen(URL, timeout=120) as response, partial.open('xb') as target:
        shutil.copyfileobj(response, target, length=8 * 1024 * 1024)
    if file_hash(partial, 'md5') != EXPECTED_MD5:
        raise ValueError(f'MD5 không khớp; giữ lại tệp để kiểm tra: {partial}')
    os.rename(partial, RAW_ZIP)
if file_hash(RAW_ZIP, 'md5') != EXPECTED_MD5:
    raise ValueError('ZIP trên Drive không khớp MD5 Zenodo, dừng để tránh dùng nhầm dữ liệu.')
print('ZIP MD5 hợp lệ; kích thước:', RAW_ZIP.stat().st_size)
print('Giải nén:', extract_verified_zip(RAW_ZIP, RAW_DIR))
''')

markdown('''
## Lập dữ liệu train / validation / test

Phân chia theo `document_id` trước khi sinh nhòe. Adapter chặn khi thiếu CSV,
thiếu ảnh hoặc dữ liệu không đạt kiểm tra. Đọc `manifest.json` và kiểm tra
chất lượng ảnh tham chiếu trước khi train. Nếu cần sửa CSV, tạo một thư mục
processed mới; không ghi đè dữ liệu đã chuẩn bị.
''')

code('''
if not REFERENCE_CSV.is_file():
    raise FileNotFoundError(f'Chưa có CSV ảnh nét được xác minh: {REFERENCE_CSV}')
if not DATA_DIR.exists():
    DATA_DIR.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(C / 'smartdoc_prepare.py'), '--input', str(RAW_DIR),
           '--manifest', str(REFERENCE_CSV), '--output', str(DATA_DIR), '--seed', '42', '--long-side', '1024']
    subprocess.run(cmd, check=True)
manifest_path = DATA_DIR / 'manifest.json'
if not manifest_path.is_file():
    raise RuntimeError(f'Dataset đã tồn tại nhưng thiếu manifest: {DATA_DIR}')
prepared = json.loads(manifest_path.read_text(encoding='utf-8'))
if (prepared.get('reference_manifest_sha256') != file_hash(REFERENCE_CSV)
        or prepared.get('seed') != 42 or prepared.get('long_side') != 1024
        or prepared.get('split_by') != 'document_id'):
    raise ValueError('Dataset hiện có không khớp CSV hoặc cấu hình; chọn DATA_DIR mới')
images = prepared.get('images', [])
groups = prepared.get('documents', {})
for split in ('train', 'val', 'test'):
    selected = [item for item in images if item.get('split') == split]
    if not selected or not any(v == split for v in groups.values()):
        raise ValueError(f'Dataset thiếu ảnh hoặc tài liệu cho tập {split}')
    for item in selected:
        rel = PurePosixPath(item['output'])
        if rel.is_absolute() or '..' in rel.parts or groups.get(item['document_id']) != split:
            raise ValueError(f'Phân chia tài liệu không hợp lệ: {item}')
        if not DATA_DIR.joinpath(*rel.parts).is_file():
            raise FileNotFoundError(f'Thiếu ảnh đã xử lý: {rel}')
print('Đọc và kiểm tra manifest:', DATA_DIR / 'manifest.json')
print((DATA_DIR / 'manifest.json').read_text(encoding='utf-8')[:6000])
import cv2
val_files = [DATA_DIR.joinpath(*PurePosixPath(x['output']).parts)
             for x in images if x['split'] == 'val']
valid_size = False
for image_path in val_files:
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f'Không đọc được ảnh validation: {image_path}')
    valid_size |= min(image.shape[:2]) >= 256
if not valid_size:
    raise ValueError('Cần ít nhất một ảnh validation có cả hai cạnh >= 256 px để tạo tập validation tổng hợp')
''')

markdown('''
## Tạo lượt chạy và huấn luyện

Mặc định tạo lượt mới, không ghi đè. Nếu runtime bị ngắt, nhập đường dẫn tuyệt
đối của lượt chạy vào `RESUME_RUN` và chạy lại từ ô nạp mã/dữ liệu; chỉ resume
khi bundle, manifest và dataset khớp. Tất cả snapshot giữ trên Drive. Chạy thử
nhỏ trước, rồi dùng số bước mong muốn trong cấu hình; epoch dưới đây là quy ước
500 step vì DataLoader lấy mẫu vô hạn.
''')

code('''
RESUME_RUN = ''  # để trống cho lượt mới; nhập đường dẫn lượt chạy để tiếp tục
STEPS = 8000
STEP_PER_EPOCH = 500
if not GPU_AVAILABLE:
    raise RuntimeError('Không có GPU. Hãy chọn GPU rồi kết nối lại runtime trước khi train.')
if not (DATA_DIR / 'manifest.json').is_file():
    raise FileNotFoundError('Thiếu manifest dataset đã chuẩn bị')
provenance = {'bundle_sha256': file_hash(BUNDLE), 'm4_sha256': file_hash(M4),
              'reference_csv_sha256': file_hash(REFERENCE_CSV),
              'dataset_manifest_sha256': file_hash(DATA_DIR / 'manifest.json'),
              'data_dir': str(DATA_DIR), 'steps': STEPS, 'step_per_epoch': STEP_PER_EPOCH}
if RESUME_RUN:
    RUN = Path(RESUME_RUN)
    if not RUN.is_relative_to(BASE / 'runs') or not (RUN / 'provenance.json').is_file():
        raise ValueError('RESUME_RUN không phải lượt chạy hợp lệ trong PBL6/smartdoc_qa/runs')
    if json.loads((RUN / 'provenance.json').read_text(encoding='utf-8')) != provenance:
        raise ValueError('Nguồn code, checkpoint, dữ liệu hoặc cấu hình khác lượt cũ; không resume.')
    if not (RUN / 'checkpoints/last.pt').is_file():
        raise FileNotFoundError('Không có last.pt để resume')
else:
    RUN = create_run_dir(BASE / 'runs')
    (RUN / 'provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    shutil.copy2(BUNDLE, RUN / 'source_bundle.zip')
    shutil.copy2(REFERENCE_CSV, RUN / 'references.csv')
    shutil.copy2(DATA_DIR / 'manifest.json', RUN / 'dataset_manifest.json')
    with (RUN / 'pip_freeze.txt').open('w', encoding='utf-8') as f:
        subprocess.run([sys.executable, '-m', 'pip', 'freeze'], stdout=f, check=True)
print('RUN:', RUN, '| Epoch quy ước:', STEP_PER_EPOCH, 'step')
''')

code('''
if not RESUME_RUN:
    smoke = [sys.executable, '-u', str(C / 'train_restore.py'), '--data', str(DATA_DIR),
             '--out', str(RUN / 'smoke'), '--iters', '10', '--bs', '2', '--crop', '192',
             '--lr', '0.0001', '--synth', '1.0', '--synth-blur-only', '--synth-val', '4', '--eval-every', '10',
             '--num-workers', '1', '--seed', '42', '--keep-step-checkpoints', '--init-ckpt', str(M4)]
    print('Kiểm tra nhanh 10 step, log và checkpoint lưu tại', RUN / 'smoke')
    with (RUN / 'smoke_stdout.log').open('x', encoding='utf-8') as log:
        proc = subprocess.Popen(smoke, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding='utf-8', errors='replace', bufsize=1)
        try:
            for line in proc.stdout:
                print(line, end=''); log.write(line); log.flush()
            rc = proc.wait()
        except BaseException:
            proc.terminate(); proc.wait(); raise
    if rc or not (RUN / 'smoke/best.pt').is_file():
        raise RuntimeError(f'Kiểm tra nhanh thất bại, mã {rc}; xem {RUN / "smoke_stdout.log"}')
    print('Kiểm tra nhanh hoàn tất; tiến hành train chính.')
''')

code('''
cmd = [sys.executable, '-u', str(C / 'train_restore.py'), '--data', str(DATA_DIR),
       '--out', str(RUN / 'checkpoints'), '--iters', str(STEPS), '--bs', '8',
       '--crop', '192', '--lr', '0.0001', '--synth', '1.0', '--synth-blur-only', '--synth-val', '200',
       '--eval-every', str(STEP_PER_EPOCH), '--num-workers', '1', '--seed', '42',
       '--keep-step-checkpoints']
cmd += ['--resume'] if RESUME_RUN else ['--init-ckpt', str(M4)]
print('Bắt đầu:', ' '.join(cmd))
with (RUN / 'train_stdout.log').open('a', encoding='utf-8') as log:
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding='utf-8', errors='replace', bufsize=1)
    try:
        for line in proc.stdout:
            print(line, end=''); log.write(line); log.flush()
        code = proc.wait()
    except BaseException:
        proc.terminate()
        proc.wait()
        raise
if code:
    raise RuntimeError(f'Train thất bại ({code}); xem {RUN / "train_stdout.log"}')
if not (RUN / 'checkpoints/best.pt').is_file():
    raise RuntimeError('Train kết thúc nhưng không có best.pt')
print('Train hoàn tất:', RUN)
''')

markdown('''
## Đánh giá trên tài liệu test chưa dùng train

Sinh nhòe tổng hợp cố định từ tập test, so ảnh đầu vào, M4 và model mới; lưu
JSON và toàn bộ ảnh đầu ra. Đây là phép đánh giá synthetic, không thay thế CER
trên ảnh SmartDoc-QA thực hoặc tiếng Việt. Không dùng test để chọn checkpoint.
''')

code('''
TEST = RUN / 'evaluation/synthetic_blur'
if TEST.exists():
    raise FileExistsError(f'Không ghi đè kết quả đánh giá: {TEST}')
TEST.parent.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(C / 'degrade.py'), '--clean', str(DATA_DIR / 'test/gt'),
                '--out', str(TEST), '--types', 'blur', '--levels', '1', '2', '3',
                '--seed', '123'], check=True)
if not list(TEST.glob('blur/L*/inp/*.png')):
    raise RuntimeError('Không sinh được ảnh test; dừng đánh giá')
for name, method, ckpt in [('input', 'identity', None), ('m4', 'model', M4),
                            ('fine_tuned', 'model', RUN / 'checkpoints/best.pt')]:
    args = [sys.executable, str(C / 'eval_sets.py'), '--set', str(TEST), '--method', method,
            '--out', str(RUN / 'evaluation' / (name + '.json'))]
    if ckpt:
        args += ['--ckpt', str(ckpt), '--tile', '512', '--amp', 'fp16',
                 '--save-root', str(RUN / 'evaluation' / (name + '_images'))]
    subprocess.run(args, check=True)
print('Kết quả synthetic:', RUN / 'evaluation')
''')

markdown('''
Khi hoàn tất, lưu bản notebook có output qua File → Save a copy in Drive hoặc
File → Download .ipynb rồi đưa vào thư mục lượt chạy. Không công bố dữ liệu
SmartDoc-QA ra ngoài khi chưa xác minh quyền phân phối.
''')


def write_notebook() -> None:
    doc = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                        "language_info": {"name": "python"},
                                        "accelerator": "GPU"},
           "nbformat": 4, "nbformat_minor": 4}
    NOTEBOOK.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def create_bundle(output: Path) -> None:
    output = output.resolve()
    files = sorted((ROOT / "src").glob("*.py"))
    files += [ROOT / "notebooks/smartdoc_workflow.py", ROOT / "models/retrain/m4_nafnet_all/best.pt"]
    required = [ROOT / "src/smartdoc_prepare.py", ROOT / "src/train_restore.py", files[-1]]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream, zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(ROOT).as_posix())
    print("Bundle:", output)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", type=Path)
    args = ap.parse_args()
    write_notebook()
    print("Notebook:", NOTEBOOK)
    if args.bundle:
        create_bundle(args.bundle)


if __name__ == "__main__":
    main()
