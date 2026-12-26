"""Đo một lượt nạp 50 tệp nhỏ: tổng thời gian, phần lưu chỉ mục, số lần fsync, trên từng bản."""
import os, shutil, sys, tempfile, time
from pathlib import Path
from visearch.core import files
from visearch.core.engine import compile_kernels
from visearch.service import app
from visearch.service.library import Library
compile_kernels()
source = Path(sys.argv[1]) if len(sys.argv) > 1 else None
where = Path(tempfile.mkdtemp(dir=sys.argv[2] if len(sys.argv) > 2 else None))
folder = where / "kho"
if source: shutil.copytree(source, folder)
syncs = [0, 0.0]
real = os.fsync
def counted(fd):
    began = time.perf_counter(); real(fd); syncs[0] += 1; syncs[1] += time.perf_counter() - began
os.fsync = counted
library = Library(folder)
saving = [0, 0.0]
inner = library._save_both
def timed():
    began = time.perf_counter(); inner(); saving[0] += 1; saving[1] += time.perf_counter() - began
library._save_both = timed
syncs[:] = [0, 0.0]
began = time.perf_counter()
files = [(f"Vé chợ {i}.txt", f"Chợ phiên thứ {i}.".encode()) for i in range(50)]
answers = app._ingest_all(library, files) if hasattr(app, "_ingest_all") else [app._ingest(library, *f) for f in files]
total = time.perf_counter() - began
assert all(a["ok"] for a in answers), answers[:2]
print(f"tổng {total*1000:.0f} ms; lưu chỉ mục {saving[0]} lần, {saving[1]*1000:.0f} ms; fsync {syncs[0]} lần, {syncs[1]*1000:.0f} ms")
library.close()
shutil.rmtree(where)
