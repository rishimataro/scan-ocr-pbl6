# Chạy notebook PBL6_Colab_Seeds.ipynb dưới dạng script nền; bỏ qua run đã xong 8000 vòng. Đặt ở MyDrive/PBL6/code/.
import json, time, sys, os
os.environ["MPLBACKEND"] = "Agg"
NB = json.load(open("/content/drive/MyDrive/PBL6/notebooks/PBL6_Colab_Seeds.ipynb", encoding="utf-8"))
CELLS = [c["source"] if isinstance(c["source"], str) else "".join(c["source"]) for c in NB["cells"]]
KINDS = [c["cell_type"] for c in NB["cells"]]
def display(x): print(x.to_string() if hasattr(x, "to_string") else x, flush=True)
G = globals()
def _cell(i, patch=None):
    s = CELLS[i].replace("drive.mount('/content/drive')", "pass")
    if patch: s = patch(s)
    print(f"--- ô {i} ---", flush=True)
    exec(compile(s, f"cell{i}", "exec"), G)
SKIP = """import json as _j
for _n in list(RUNS):
    _f = CK / _n / 'log.jsonl'
    if _f.exists() and _f.read_text().strip() and _j.loads(_f.read_text().strip().splitlines()[-1])['iter'] >= 8000:
        RUNS.pop(_n); print('bỏ qua (đã xong):', _n)
WORKERS = max(2"""
t0 = time.time()
for i in range(1, 10):
    if KINDS[i] == "code": _cell(i)
print("xong dữ liệu", round(time.time() - t0), "s", flush=True)
DATA_ALL = ([str(R)] if HAVE_REALDAE else []) + [str(E)]
import subprocess as _sp
_mem = int(_sp.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.split()[0])
_par = 3 if _mem >= 39000 else 1      # mỗi run chiếm ~13,6 GB: 2 run cùng lúc từng hết bộ nhớ trên L4 23 GB
print("GPU", _mem, "MiB → chạy song song", _par, flush=True)
_cell(11, lambda s: s.replace("PARALLEL = 3", f"PARALLEL = {_par}").replace("WORKERS = max(2", SKIP))
while pending or any(p.poll() is None for p in procs.values()):
    time.sleep(30); tick()
    print(time.strftime("%H:%M:%S"), {n: p.poll() for n, p in procs.items()}, "chờ:", pending, flush=True)
print("train xong", round(time.time() - t0), "s", flush=True)
for i in (15, 17, 19, 20, 22):
    _cell(i)
print("TẤT CẢ XONG", round(time.time() - t0), "s", flush=True)
