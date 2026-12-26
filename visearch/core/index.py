"""Chỉ mục ngược cập nhật tăng dần (F5).

Chỉ mục là một dãy đoạn bất biến phủ các khoảng docID rời nhau, tăng dần, cộng với:

* ``live``: xâu bit tập tài liệu hiện có D (xóa một tài liệu = tắt bit của nó);
* ``deleted_df``: với mỗi từ, số tài liệu đã xóa nhưng còn nằm trong danh sách nén.

Nhờ vậy df(t) = tổng df của các đoạn - deleted_df[t] luôn đúng bằng |I(t)| trên D, và chỉ mục
sau mọi chuỗi thêm/xóa cho cùng kết quả với chỉ mục dựng lại từ đầu.

Thêm tài liệu tạo một đoạn nhỏ rồi gộp theo quy tắc logarit: còn hai đoạn cuối mà đoạn trước
không lớn hơn hai lần đoạn sau thì gộp chúng. Khi dừng, kích thước các đoạn giảm hơn một nửa sau
mỗi bước, nên có O(log n) đoạn.
"""

from __future__ import annotations

import json
import threading
import zlib
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass, field
from functools import cached_property
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from .bitset import BitSet, keep_members
from .files import write_whole
from .segment import Segment, SegmentBuilder, merge_segments
from .textproc import tokenize

BUILD_CHUNK = 20_000  # số tài liệu mỗi đoạn khi nạp hàng loạt, để giới hạn bộ nhớ
PURGE_RATIO = 0.2  # tỷ lệ tài liệu đã xóa làm chỉ mục được dọn lại
FORMAT_VERSION = 3


@dataclass(frozen=True)
class Snapshot:
    """Trạng thái bất biến của chỉ mục; truy vấn giữ một ảnh chụp nên không cần khóa."""

    segments: tuple[Segment, ...] = ()
    live: BitSet = field(default_factory=lambda: BitSet(0))
    n_docs: int = 0
    total_len: int = 0
    deleted_df: dict[str, int] = field(default_factory=dict)
    version: int = 0

    @property
    def avgdl(self) -> float:
        return self.total_len / self.n_docs if self.n_docs else 0.0

    @property
    def universe(self) -> int:
        return self.live.n

    @cached_property
    def has_deleted(self) -> bool:
        """Còn tài liệu đã xóa nằm trong danh sách nén hay không."""
        return sum(segment.n_docs for segment in self.segments) > self.n_docs

    @cached_property
    def n_terms(self) -> int:
        """|T|: số từ còn xuất hiện trong ít nhất một tài liệu."""
        size = 0
        for i, segment in enumerate(self.segments):  # đoạn lớn đứng trước, nên phần lớn từ không phải tra lại
            earlier = [other.vocab for other in self.segments[:i]]
            size += sum(1 for t in segment.terms if not any(t in v for v in earlier)) if earlier else segment.n_terms
        return size - sum(1 for term in self.deleted_df if self.df(term) == 0)

    def df(self, term: str) -> int:
        """|I(t)|: số tài liệu hiện có chứa từ."""
        total = 0
        for segment in self.segments:
            tid = segment.vocab.get(term)
            if tid is not None:
                total += int(segment.df[tid])
        return total - self.deleted_df.get(term, 0)

    def docs(self, term: str) -> np.ndarray:
        """I(t) dưới dạng danh sách tăng ngặt."""
        parts = [s.docs(s.vocab[term]) for s in self.segments if term in s.vocab]
        return self._finish(parts)

    def docs_of_any(self, terms: list[str]) -> np.ndarray:
        """Hợp của I(t) với mọi t trong ``terms``."""
        held = [(s, [tid for t in terms if (tid := s.vocab.get(t)) is not None]) for s in self.segments]
        return self._finish([s.docs_of_any(tids) for s, tids in held if tids])

    def _finish(self, parts: list[np.ndarray]) -> np.ndarray:
        if not parts:
            return np.empty(0, dtype=np.int32)
        joined = parts[0] if len(parts) == 1 else np.concatenate(parts)
        return keep_members(joined, self.live.words) if self.has_deleted else joined

    def alive(self, docs: np.ndarray) -> np.ndarray:
        """Các tài liệu của danh sách tăng ngặt ``docs`` thuộc D."""
        return keep_members(docs[: np.searchsorted(docs, self.universe)], self.live.words)

    def intersect_compressed(self, docs: np.ndarray, term: str) -> np.ndarray:
        """docs giao I(t), tìm trực tiếp trên danh sách nén; docs phải nằm trong D."""
        parts = []
        for segment in self.segments:
            tid = segment.vocab.get(term)
            if tid is not None:
                low, high = np.searchsorted(docs, (segment.base, segment.base + segment.span))
                if low < high:
                    parts.append(segment.intersect(tid, docs[low:high]))
        if not parts:
            return np.empty(0, dtype=np.int32)
        return parts[0] if len(parts) == 1 else np.concatenate(parts)

    def fold_variants(self, bare: str) -> list[str]:
        """Các từ có dấu mà khi bỏ dấu cho đúng ``bare``."""
        found: dict[str, None] = {}
        for segment in self.segments:
            found.update(dict.fromkeys(segment.fold_map.get(bare, ())))
        return [term for term in found if self.df(term) > 0]

    def matching(self, pattern: str, unaccented: bool) -> list[str]:
        """Các từ khớp một mẫu có dấu *, kể cả từ không còn tài liệu nào."""
        found: dict[str, None] = {}
        for segment in self.segments:
            found.update(dict.fromkeys(segment.matching(pattern, unaccented)))
        return list(found)


class Index:
    """Bên ghi của chỉ mục. Mọi thao tác ghi tạo ảnh chụp mới rồi thay trong một phép gán."""

    def __init__(self, snapshot: Snapshot | None = None, fixed: int = 0) -> None:
        """``fixed`` đoạn đầu không bao giờ bị gộp: đoạn có sẵn của bản trực tuyến không nằm trọn trong bộ nhớ."""
        self.snapshot = snapshot or Snapshot()
        self.fixed = fixed
        self._write_lock = threading.RLock()

    # ---- cập nhật ----------------------------------------------------------------------

    def add(self, doc_id: int, text: str) -> None:
        self.add_many([(doc_id, text)])

    def add_many(self, documents: Iterable[tuple[int, str]]) -> None:
        """Thêm các tài liệu có docID tăng ngặt và lớn hơn mọi docID đã dùng."""
        with self._write_lock:
            builder = SegmentBuilder()
            for doc_id, text in documents:
                if not len(builder) and doc_id < self.snapshot.universe:
                    raise ValueError("docID phải lớn hơn mọi docID đã dùng")
                builder.add(doc_id, text)
                if len(builder) == BUILD_CHUNK:
                    self._append(builder)
                    builder = SegmentBuilder()
            if len(builder):
                self._append(builder)

    def _append(self, builder: SegmentBuilder) -> None:
        segment = builder.build()
        old = self.snapshot
        live = old.live.resized(segment.base + segment.span)
        live.add_all(np.array(builder.doc_ids, dtype=np.int64))
        self._publish(
            (*old.segments, segment),
            live,
            old.n_docs + segment.n_docs,
            old.total_len + segment.n_tokens,
            old.deleted_df,
        )
        while len(self.snapshot.segments) >= self.fixed + 2:
            before, last = self.snapshot.segments[-2:]
            if before.n_tokens > 2 * last.n_tokens:
                break
            self._merge_at(len(self.snapshot.segments) - 2)

    def delete(self, doc_id: int, text: str) -> bool:
        """Xóa một tài liệu; ``text`` là đúng văn bản đã dùng khi thêm."""
        with self._write_lock:
            old = self.snapshot
            if doc_id not in old.live:
                return False
            tokens = tokenize(text)
            segment = next(s for s in old.segments if s.base <= doc_id < s.base + s.span)
            if len(tokens) != int(segment.doc_len[doc_id - segment.base]):
                raise ValueError("văn bản không khớp với tài liệu đã lập chỉ mục")
            live = old.live.resized(old.live.n)
            live.discard(doc_id)
            deleted_df = dict(old.deleted_df)
            for term in set(tokens):
                deleted_df[term] = deleted_df.get(term, 0) + 1
            self._publish(old.segments, live, old.n_docs - 1, old.total_len - len(tokens), deleted_df)
            stored = sum(s.n_docs for s in self.snapshot.segments)
            if stored - self.snapshot.n_docs > PURGE_RATIO * stored:
                self.compact()
            return True

    @property
    def mergeable(self) -> bool:
        """Còn đoạn để gộp hay không."""
        return len(self.snapshot.segments) > self.fixed + 1

    def compact(self) -> None:
        """Gộp tất cả, trừ các đoạn cố định, thành một đoạn và bỏ hẳn các tài liệu đã xóa."""
        with self._write_lock:
            while self.mergeable:
                sizes = [s.n_tokens for s in self.snapshot.segments[self.fixed :]]
                pair_sizes = [a + b for a, b in pairwise(sizes)]
                self._merge_at(self.fixed + pair_sizes.index(min(pair_sizes)))
            if len(self.snapshot.segments) > self.fixed and self.snapshot.has_deleted:
                self._merge_at(self.fixed)

    def _merge_at(self, i: int) -> None:
        """Gộp đoạn i với đoạn i + 1 (hoặc chỉ dọn đoạn i nếu nó là đoạn duy nhất)."""
        old = self.snapshot
        pair = old.segments[i : i + 2]
        merged, purged = merge_segments(pair[0], pair[1] if len(pair) == 2 else None, old.live.words)
        deleted_df = old.deleted_df
        if purged:
            deleted_df = dict(deleted_df)
            for term, count in purged.items():
                deleted_df[term] -= count
                if deleted_df[term] == 0:
                    del deleted_df[term]
        kept = (merged,) if merged.n_docs else ()
        self._publish(
            old.segments[:i] + kept + old.segments[i + 2 :],
            old.live, old.n_docs, old.total_len, deleted_df,
        )  # fmt: skip

    def _publish(
        self,
        segments: tuple[Segment, ...],
        live: BitSet,
        n_docs: int,
        total_len: int,
        deleted_df: dict[str, int],
    ) -> None:
        self.snapshot = Snapshot(segments, live, n_docs, total_len, deleted_df, self.snapshot.version + 1)

    # ---- lưu trữ -----------------------------------------------------------------------

    def save(self, folder: Path, owner: str = "") -> None:
        """Ghi các đoạn mới, rồi thay tệp kê khai, rồi mới xóa đoạn cũ.

        Dừng ở bước nào thì tệp kê khai cũng trỏ tới một bộ đoạn đầy đủ. ``owner`` là mã của kho văn bản, để lần
        sau không mở nhầm chỉ mục của kho khác.
        """
        with self._write_lock:
            folder.mkdir(parents=True, exist_ok=True)
            snapshot = self.snapshot
            names = []
            for segment in snapshot.segments:
                name = segment.file_name
                if name is None or not (folder / name).exists():
                    name = f"segment-{snapshot.version:08d}-{segment.base:09d}.npz"
                    segment.save(folder / name)
                    segment.file_name = name  # chỉ nhớ tên khi tệp đã ghi trọn vẹn
                names.append(name)
            manifest = {
                "format": FORMAT_VERSION,
                "owner": owner,
                "version": snapshot.version,
                "segments": names,
                "n_docs": snapshot.n_docs,
                "total_len": snapshot.total_len,
                "universe": snapshot.live.n,
                "live": snapshot.live.words.tobytes().hex(),
                "deleted_df": snapshot.deleted_df,
            }
            manifest["checksum"] = _checksum(manifest)
            text = json.dumps(manifest, ensure_ascii=False).encode()
            write_whole(folder / "manifest.json", lambda handle: handle.write(text))
            for path in folder.glob("segment-*.npz*"):
                if path.name not in names:
                    with suppress(OSError):  # chương trình khác đang đọc tệp thừa này: lần lưu sau lại dọn
                        path.unlink()

    @classmethod
    def load(cls, folder: Path, owner: str | None = None) -> Index:
        """Đọc chỉ mục đã lưu; ném ``ValueError`` nếu tệp hỏng, khác phiên bản, hoặc không thuộc kho ``owner``."""
        try:
            manifest = json.loads((folder / "manifest.json").read_bytes())
            if manifest.pop("checksum") != _checksum(manifest):
                raise ValueError("mã kiểm của tệp kê khai không khớp")
            if manifest["format"] != FORMAT_VERSION:
                raise ValueError("tệp chỉ mục thuộc phiên bản khác")
            if owner is not None and manifest["owner"] != owner:
                raise ValueError("chỉ mục thuộc một kho khác")
            segments = []
            for name in manifest["segments"]:
                segment = Segment.load(folder / name)
                segment.file_name = name
                segments.append(segment)
            words = np.frombuffer(bytes.fromhex(manifest["live"]), dtype=np.uint64).copy()
            return cls(
                Snapshot(
                    tuple(segments),
                    BitSet(manifest["universe"], words),
                    manifest["n_docs"],
                    manifest["total_len"],
                    manifest["deleted_df"],
                    manifest["version"],
                )
            )
        except ValueError:
            raise
        except Exception as error:  # thiếu tệp, thiếu trường, sai kiểu
            raise ValueError(f"không đọc được chỉ mục: {error!r}") from error

    def retain(self, doc_ids: np.ndarray) -> None:
        """Chỉ giữ các tài liệu có mặt trong ``doc_ids`` (tăng ngặt) và dọn lại toàn bộ.

        Dùng khi khởi động mà kho đã mất vài tài liệu do tiến trình dừng giữa chừng: không còn
        văn bản để gọi ``delete``, nên số liệu được tính lại từ chính các danh sách nén.
        """
        with self._write_lock:
            old = self.snapshot
            live = old.live & BitSet.from_sorted(doc_ids[doc_ids < old.universe], old.universe)
            segments = list(old.segments)
            while len(segments) > 1:
                merged, _ = merge_segments(segments[-2], segments[-1], live.words)
                segments[-2:] = [merged]
            segments = [merge_segments(s, None, live.words)[0] for s in segments]
            segments = [s for s in segments if s.n_docs]
            n_docs = sum(s.n_docs for s in segments)
            self._publish(tuple(segments), live, n_docs, sum(s.n_tokens for s in segments), {})


def _checksum(manifest: dict[str, Any]) -> int:
    return zlib.crc32(json.dumps(manifest, ensure_ascii=False).encode())
