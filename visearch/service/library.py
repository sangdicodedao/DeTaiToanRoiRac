"""Nối kho SQLite với hai chỉ mục (toàn văn, tên bài) và giữ chúng nhất quán, kể cả khi tiến trình
dừng giữa chừng.

Kho là nguồn sự thật. Thêm hay xóa đều ghi kho trước, rồi tới chỉ mục trong bộ nhớ, rồi lưu chỉ mục. Dừng ở
bước nào thì khi mở lại, ``_reconcile`` cũng bù được phần lệch; chỉ mục hỏng hoặc của kho khác thì dựng lại.
"""

from __future__ import annotations

import logging
import threading
from collections import Counter, deque
from collections.abc import Callable, Iterator
from contextlib import ExitStack, suppress
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np

from ..core import has_machine_code
from ..core.engine import SearchEngine, compile_kernels
from ..core.index import Index, Snapshot
from .lock import FolderLock, LibraryInUse
from .store import Store, indexed_text

__all__ = ["Library", "LibraryInUse"]

TIMING_WINDOW = 10_000  # số truy vấn gần nhất dùng cho thống kê thời gian
# Mốc chia nhóm, mili giây. Bản chạy trong trình duyệt tải chỉ mục qua mạng nên cần những mốc tới hàng giây.
TIMING_EDGES = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000)

log = logging.getLogger("visearch")

Texts = Callable[[int], Iterator[tuple[int, str]]]  # các (docID, văn bản) có docID lớn hơn số đã cho


@dataclass(frozen=True)
class Timing:
    total: float  # cả lượt trả lời, mili giây
    index: float  # riêng phần tra chỉ mục


class Library:
    def __init__(self, folder: Path) -> None:
        """Mở kho ở ``folder``; ném ``LibraryInUse`` nếu một tiến trình khác đang mở nó."""
        self.folder = folder
        with ExitStack() as undo:  # mở được nửa chừng rồi gặp lỗi thì đóng lại những gì đã mở
            self._lock = FolderLock(folder)
            undo.callback(self._lock.release)
            if not has_machine_code():
                log.info("Lần chạy đầu tiên: đang biên dịch phần tính toán ra mã máy, có thể mất tới một phút…")
            compile_kernels()
            self.store = self._open_store()
            undo.callback(self.store.close)
            self.engine = SearchEngine(
                self._open_index(self.index_folder, self.store.iter_texts),
                self._open_index(self.titles_folder, self.store.iter_titles),
            )
            undo.pop_all()
        self.timings: deque[Timing] = deque(maxlen=TIMING_WINDOW)
        self.ready = threading.Event()  # bật khi đã dựng xong cây BK
        self._write_lock = threading.Lock()
        self._sizes: tuple[int, dict[str, Any]] = (-1, {})

    @property
    def index_folder(self) -> Path:
        return self.folder / "index"

    @property
    def titles_folder(self) -> Path:
        return self.folder / "titles"

    # ---- mở kho ------------------------------------------------------------------------

    def _open_store(self) -> Store:
        return Store(self.folder / "documents.db")

    def _open_index(self, folder: Path, texts: Texts) -> Index:
        index = Index()
        if (folder / "manifest.json").exists():
            try:
                index = Index.load(folder, self.store.identity)
                if index.snapshot.universe > self.store.last_id() + 1:
                    raise ValueError("chỉ mục mới hơn kho")
            except ValueError as error:
                log.warning("Chỉ mục đã lưu không dùng được (%s); dựng lại từ kho.", error)
                index = Index()
        index, changed = self._reconcile(index, texts)
        if changed:
            self._save(index, folder)
        return index

    def _reconcile(self, index: Index, texts: Texts) -> tuple[Index, bool]:
        """Đưa chỉ mục về đúng tập tài liệu trong kho; trả về kèm việc nó có thay đổi hay không."""
        stored = np.array(self.store.ids(), dtype=np.int64)
        known = stored[stored < index.snapshot.universe]
        indexed = index.snapshot.live.to_sorted()
        if np.setdiff1d(known, indexed).size:
            log.warning("Chỉ mục thiếu tài liệu cũ; dựng lại từ kho.")
            index, known, indexed = Index(), known[:0], indexed[:0]
        changed = False
        if indexed.size > known.size:
            index.retain(known)
            changed = True
        missing = stored.size - known.size
        if missing:
            log.info("Đang lập chỉ mục %d tài liệu…", missing)
            started = perf_counter()
            index.add_many(texts(index.snapshot.universe - 1))
            log.info("Lập chỉ mục xong sau %.1f giây.", perf_counter() - started)
            changed = True
        return index, changed

    def _save(self, index: Index, folder: Path) -> None:
        """Lưu chỉ mục. Tài liệu đã nằm an toàn trong kho, nên không ghi được thì chỉ cảnh báo: lần lưu sau hoặc
        lần mở sau sẽ bù.
        """
        try:
            index.save(folder, self.store.identity)
        except OSError as error:
            log.warning("Chưa lưu được chỉ mục (%s); sẽ lưu lại ở lần thay đổi sau.", error)

    def _save_both(self) -> None:
        self._save(self.engine.index, self.index_folder)
        self._save(self.engine.titles, self.titles_folder)

    def warm_up(self) -> None:
        """Chạy ở luồng nền khi khởi động; tìm không chịu lỗi vẫn dùng được trong lúc chờ."""
        self.engine.warm_up()
        self.ready.set()

    def close(self) -> None:
        self.store.close()
        self._lock.release()

    # ---- cập nhật ----------------------------------------------------------------------

    def add(self, title: str, text: str, source: str) -> int:
        """Thêm một tài liệu và trả về số hiệu; ném ``DuplicateDocument`` nếu trùng nội dung.

        Tìm được ngay, nhưng chỉ mục trên đĩa chưa đổi: nạp xong cả lượt thì gọi ``save``. Dừng trước lúc đó cũng
        không mất gì, vì lần mở sau sẽ bù từ kho.
        """
        with self._write_lock:
            doc_id = self.store.add(title, text, source)
            try:
                self.engine.index.add(doc_id, indexed_text(title, text))
                self.engine.titles.add(doc_id, title)
            except Exception:
                self._remove(doc_id, title, text)
                raise
            return doc_id

    def save(self) -> None:
        with self._write_lock:
            self._save_both()

    def delete(self, doc_id: int) -> bool:
        with self._write_lock:
            row = self.store.get(doc_id)
            if row is None:
                return False
            self._remove(doc_id, row["title"], row["text"])
            self._save_both()
            return True

    def _remove(self, doc_id: int, title: str, text: str) -> None:
        self.store.delete(doc_id)  # kho trước: kho không ghi được thì chỉ mục vẫn nguyên
        self.engine.index.delete(doc_id, indexed_text(title, text))
        self.engine.titles.delete(doc_id, title)

    def compact(self) -> None:
        with self._write_lock:
            self.engine.index.compact()
            self.engine.titles.compact()
            self._save_both()

    # ---- thống kê ----------------------------------------------------------------------

    def record(self, total: float, index: float) -> float:
        """Ghi lại thời gian của một lượt tìm và trả về thời gian cả lượt."""
        self.timings.append(Timing(total, index))
        return total

    def index_sizes(self) -> dict[str, Any]:
        """Kích thước các thành phần của chỉ mục; tính lại khi chỉ mục đổi phiên bản."""
        index = self.engine.index
        snapshot = index.snapshot
        if self._sizes[0] != snapshot.version:
            self._sizes = (snapshot.version, _measure(snapshot))
        return self._sizes[1] | {
            "mergeable": index.mergeable,
            "file_bytes": _files_size(self.index_folder),
            "titles_file_bytes": _files_size(self.titles_folder),
        }

    def timing_summary(self) -> dict[str, Any]:
        """Trung vị, tứ phân vị, p95 và số truy vấn trong từng khoảng thời gian, tính cả lượt trả lời."""
        timings = list(self.timings)
        millis = np.array([t.total for t in timings])
        if not timings:
            return {"count": 0, "buckets": []}
        q1, median, q3, p95 = np.percentile(millis, [25, 50, 75, 95])
        edges = (0, *TIMING_EDGES, np.inf)
        counts, _ = np.histogram(millis, bins=edges)
        return {
            "count": int(millis.size),
            "q1": float(q1),
            "median": float(median),
            "q3": float(q3),
            "p95": float(p95),
            "max": float(millis.max()),
            "index_median": float(np.median([t.index for t in timings])),
            "buckets": [
                {"from": low, "to": None if high == np.inf else high, "count": int(count)}
                for low, high, count in zip(edges, edges[1:], counts, strict=False)
            ],
        }


def _files_size(folder: Path) -> int:
    total = 0
    for path in folder.glob("segment-*.npz"):
        with suppress(FileNotFoundError):  # một lượt lưu khác vừa dọn tệp này
            total += path.stat().st_size
    return total


def _measure(snapshot: Snapshot) -> dict[str, Any]:
    sizes = Counter({"docs": 0, "tfs": 0, "positions": 0, "postings": 0, "dictionary": 0})
    for segment in snapshot.segments:
        sizes.update(segment.sizes)
    return {
        "n_docs": snapshot.n_docs,
        "n_terms": snapshot.n_terms,
        "n_tokens": snapshot.total_len,
        "avgdl": snapshot.avgdl,
        "postings": sizes["postings"],
        "occurrences": sum(segment.n_tokens for segment in snapshot.segments),
        "bits": {name: sizes[name] for name in ("docs", "tfs", "positions")},
        "dictionary_bytes": sizes["dictionary"],
        "segments": [
            {"n_docs": s.n_docs, "n_tokens": s.n_tokens, "bytes": int(s.words.nbytes)} for s in snapshot.segments
        ],
    }
