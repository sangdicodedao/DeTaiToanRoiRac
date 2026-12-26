"""Kho tài liệu và nhãn đánh giá trong SQLite.

SQLite là nguồn sự thật: chỉ mục luôn dựng lại được từ bảng ``documents``. Tên và nội dung được chuẩn hóa trước
khi ghi, nên văn bản lấy ra dùng được ngay để đếm âm tiết và cắt đoạn trích.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from bisect import bisect_right
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..core.textproc import normalize_text, strip_diacritics

BUSY_SECONDS = 30.0  # thời gian chờ một chương trình khác nhả khóa ghi
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    title    TEXT NOT NULL,
    source   TEXT NOT NULL,
    added_at TEXT NOT NULL,
    sha256   TEXT NOT NULL UNIQUE,
    text     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS documents_title ON documents (title);
CREATE TABLE IF NOT EXISTS topics (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    query       TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS judgments (
    topic_id  INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    doc_id    INTEGER NOT NULL,
    annotator TEXT NOT NULL,
    grade     INTEGER NOT NULL CHECK (grade BETWEEN 0 AND 2),
    judged_at TEXT NOT NULL,
    PRIMARY KEY (topic_id, doc_id, annotator)
);
CREATE TABLE IF NOT EXISTS store (identity TEXT NOT NULL);
INSERT INTO store SELECT lower(hex(randomblob(16))) WHERE NOT EXISTS (SELECT 1 FROM store);
"""


class DuplicateDocument(ValueError):
    """Tài liệu trùng nội dung với một tài liệu đã có."""

    def __init__(self, doc_id: int) -> None:
        super().__init__(f"nội dung trùng với tài liệu số {doc_id}")
        self.doc_id = doc_id


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _plain(text: str) -> str:
    """Chữ thường không dấu, để lọc tên mà không phân biệt dấu và hoa thường."""
    return strip_diacritics.__wrapped__(normalize_text(text).lower())  # chuỗi dài, không đáng nhớ lại


def digest_of(title: str, text: str) -> str:
    return hashlib.sha256(f"{title}\n{text}".encode()).hexdigest()


class _Names:
    """Mọi tên bài, không dấu, nối thành một chuỗi: tìm một đoạn tên chỉ cần quét chuỗi đó một lượt."""

    def __init__(self, rows: Iterable[tuple[int, str]]) -> None:
        self.ids: list[int] = []
        lines = []
        for doc_id, title in rows:
            self.ids.append(doc_id)
            lines.append("\n" + title.replace("\n", " "))
        self.text = _plain("".join(lines))  # bỏ dấu cả chuỗi một lần nhanh hơn từng tên, và không làm đổi số dòng
        self.starts = [*(found.start() for found in re.finditer("\n", self.text)), len(self.text)]

    def find(self, part: str) -> Iterator[int]:
        """Số thứ tự các tên có chứa ``part``. Mỗi tên đứng sau một dấu xuống dòng, nên ``"\\n" + chữ`` là tên bắt
        đầu bằng chữ đó.
        """
        at = self.text.find(part)
        while at >= 0:
            i = bisect_right(self.starts, at) - 1
            yield i
            at = self.text.find(part, self.starts[i + 1])

    def length(self, i: int) -> int:
        return self.starts[i + 1] - self.starts[i]


class Store:
    """Mỗi kết nối chỉ phục vụ một việc tại một thời điểm; chế độ WAL cho phép đọc trong lúc ghi."""

    _judged_alive = "doc_id IN (SELECT id FROM documents)"  # nhãn này của một tài liệu còn trong kho

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._idle: list[sqlite3.Connection] = []
        self._version = object()  # sau mỗi lần thêm hay xóa tài liệu thì thay bằng một vật khác
        self._names: tuple[object, _Names] | None = None  # danh sách tên, và phiên bản mà nó được đọc ra
        try:
            with self._connect() as db:
                db.execute("PRAGMA journal_mode = WAL")
                db.executescript(SCHEMA)
                # Mã ngẫu nhiên của kho: chỉ mục ghi kèm mã này để không bị đem dùng cho kho khác.
                self.identity = str(db.execute("SELECT identity FROM store").fetchone()[0])
        except sqlite3.Error:
            self.close()  # tệp không phải kho SQLite: không giữ nó mở
            raise

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Mượn một kết nối đang rảnh, hoặc mở kết nối mới; khối ``with`` là một giao dịch."""
        try:
            db = self._idle.pop()
        except IndexError:
            db = sqlite3.connect(self.path, timeout=BUSY_SECONDS, check_same_thread=False)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            self._idle.append(db)

    def close(self) -> None:
        """Đóng các kết nối đang rảnh; kho vẫn dùng tiếp được và sẽ mở lại khi cần."""
        while self._idle:
            self._idle.pop().close()

    # ---- tài liệu ----------------------------------------------------------------------

    def add(self, title: str, text: str, source: str) -> int:
        title, text = normalize_text(title), normalize_text(text)
        digest = digest_of(title, text)
        with self._connect() as db:
            row = db.execute("SELECT id FROM documents WHERE sha256 = ?", (digest,)).fetchone()
            if row is not None:
                raise DuplicateDocument(row["id"])
            cursor = db.execute(
                "INSERT INTO documents (title, source, added_at, sha256, text) VALUES (?, ?, ?, ?, ?)",
                (title, source, _now(), digest, text),
            )
            assert cursor.lastrowid is not None
        self._version = object()
        return cursor.lastrowid

    def add_many(self, rows: Iterable[tuple[str, str, str]]) -> int:
        """Thêm hàng loạt (title, text, source) trong một giao dịch; bỏ qua bản trùng."""
        now = _now()
        clean = ((normalize_text(title), normalize_text(text), source) for title, text, source in rows)
        with self._connect() as db:
            before = db.total_changes
            db.executemany(
                "INSERT OR IGNORE INTO documents (title, source, added_at, sha256, text) VALUES (?, ?, ?, ?, ?)",
                ((title, source, now, digest_of(title, text), text) for title, text, source in clean),
            )
            added = db.total_changes - before
        self._version = object()
        return added

    def delete(self, doc_id: int) -> bool:
        with self._connect() as db:
            deleted = db.execute("DELETE FROM documents WHERE id = ?", (doc_id,)).rowcount > 0
        self._version = object()
        return deleted

    def get(self, doc_id: int) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row) if row else None

    def get_many(self, doc_ids: list[int]) -> dict[int, dict[str, Any]]:
        if not doc_ids:
            return {}
        marks = ",".join("?" * len(doc_ids))
        with self._connect() as db:
            rows = db.execute(f"SELECT * FROM documents WHERE id IN ({marks})", doc_ids).fetchall()
        return {row["id"]: dict(row) for row in rows}

    def list_page(self, offset: int, limit: int, title: str = "") -> tuple[int, list[dict[str, Any]]]:
        """(tổng số, một trang) tài liệu mới nhất trước, lọc theo tên nếu có.

        Lọc không phân biệt dấu và hoa thường.
        """
        if needle := _plain(title.strip()):
            names = self._all_names()
            found = sorted((names.ids[i] for i in names.find(needle)), reverse=True)
            total, ids = len(found), found[offset : offset + limit]
        else:
            total, ids = self.count(), self._newest(offset, limit)
        return total, self._summaries(ids)

    def _newest(self, offset: int, limit: int) -> list[int]:
        with self._connect() as db:
            page = db.execute("SELECT id FROM documents ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset))
            return [row["id"] for row in page]

    def _summaries(self, ids: list[int]) -> list[dict[str, Any]]:
        """Thông tin của các tài liệu ``ids``, trừ nội dung, mới nhất trước."""
        marks = ",".join("?" * len(ids))
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, title, source, added_at, length(text) AS n_chars FROM documents"
                f" WHERE id IN ({marks}) ORDER BY id DESC",
                ids,
            )
            return [dict(row) for row in rows]

    def complete_title(self, text: str, limit: int) -> list[dict[str, Any]]:
        """Các tài liệu có tên bắt đầu bằng ``text``, rồi tới tên có một từ bắt đầu như vậy; tên ngắn đứng trước."""
        needle = _plain(text.strip())
        if not needle:
            return []
        names = self._all_names()
        found: dict[int, None] = {}
        for part in ("\n" + needle, " " + needle):
            if len(found) < limit:
                found |= dict.fromkeys(sorted(names.find(part), key=names.length))
        ids = [names.ids[i] for i in found][:limit]
        titles = self._titles_of(ids)
        return [{"id": doc_id, "title": titles[doc_id]} for doc_id in ids if doc_id in titles]

    def _titles_of(self, ids: list[int]) -> dict[int, str]:
        marks = ",".join("?" * len(ids))
        with self._connect() as db:
            return dict(db.execute(f"SELECT id, title FROM documents WHERE id IN ({marks})", ids).fetchall())

    def _all_names(self) -> _Names:
        """Danh sách tên mới nhất. Phiên bản được ghi lại trước khi đọc, nên nếu có ai thêm hay xóa tài liệu trong lúc
        đang đọc thì lần hỏi sau sẽ đọc lại.
        """
        version, kept = self._version, self._names
        if kept is None or kept[0] is not version:
            kept = self._names = (version, _Names(self._title_rows()))
        return kept[1]

    def _title_rows(self) -> Iterator[tuple[int, str]]:
        """(id, tên) của mọi tài liệu, xếp theo tên."""
        with self._connect() as db:
            # Chỉ đọc chỉ mục documents_title, không mở nội dung các tài liệu.
            for row in db.execute("SELECT id, title FROM documents INDEXED BY documents_title"):
                yield row["id"], row["title"]

    def count(self) -> int:
        with self._connect() as db:
            return int(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0])

    def last_id(self) -> int:
        """Số hiệu lớn nhất từng cấp, kể cả cho tài liệu đã xóa; 0 nếu chưa cấp số nào."""
        with self._connect() as db:
            row = db.execute("SELECT seq FROM sqlite_sequence WHERE name = 'documents'").fetchone()
        return int(row[0]) if row else 0

    def iter_texts(self, after: int = -1, limit: int | None = None) -> Iterator[tuple[int, str]]:
        """Duyệt (id, tiêu đề + nội dung) theo id tăng dần: đúng văn bản được lập chỉ mục."""
        with self._connect() as db:
            cursor = db.execute(
                "SELECT id, title, text FROM documents WHERE id > ? ORDER BY id LIMIT ?",
                (after, -1 if limit is None else limit),
            )
            for row in cursor:
                yield row["id"], indexed_text(row["title"], row["text"])

    def iter_titles(self, after: int = -1) -> Iterator[tuple[int, str]]:
        """Duyệt (id, tiêu đề) theo id tăng dần."""
        with self._connect() as db:
            for row in db.execute("SELECT id, title FROM documents WHERE id > ? ORDER BY id", (after,)):
                yield row["id"], row["title"]

    def ids(self) -> list[int]:
        with self._connect() as db:
            return [row["id"] for row in db.execute("SELECT id FROM documents ORDER BY id")]

    # ---- truy vấn có nhãn (F6, N4) -----------------------------------------------------

    def add_topic(self, query: str, description: str = "") -> int:
        """Thêm truy vấn, hoặc cập nhật mô tả nếu đã có; mô tả rỗng không xóa mô tả cũ."""
        with self._connect() as db:
            db.execute(
                "INSERT INTO topics (query, description) VALUES (?, ?) ON CONFLICT (query)"
                " DO UPDATE SET description = excluded.description WHERE excluded.description <> ''",
                (query, description),
            )
            row = db.execute("SELECT id FROM topics WHERE query = ?", (query,)).fetchone()
        return int(row["id"])

    def delete_topic(self, topic_id: int) -> bool:
        with self._connect() as db:
            return db.execute("DELETE FROM topics WHERE id = ?", (topic_id,)).rowcount > 0

    def topics(self) -> list[dict[str, Any]]:
        """Các truy vấn kèm số nhãn của từng người gán, chỉ tính tài liệu còn trong kho."""
        with self._connect() as db:
            topics = [dict(row) for row in db.execute("SELECT * FROM topics ORDER BY id")]
            counts = db.execute(
                f"SELECT topic_id, annotator, COUNT(*) AS n FROM judgments WHERE {self._judged_alive}"
                " GROUP BY topic_id, annotator"
            ).fetchall()
        for topic in topics:
            topic["judged"] = {c["annotator"]: c["n"] for c in counts if c["topic_id"] == topic["id"]}
        return topics

    def judge(self, topic_id: int, doc_id: int, annotator: str, grade: int) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO judgments (topic_id, doc_id, annotator, grade, judged_at)"
                " VALUES (?, ?, ?, ?, ?) ON CONFLICT (topic_id, doc_id, annotator)"
                " DO UPDATE SET grade = excluded.grade, judged_at = excluded.judged_at",
                (topic_id, doc_id, annotator, grade, _now()),
            )

    def judgments(self) -> list[dict[str, Any]]:
        """Mọi nhãn của các tài liệu còn trong kho."""
        with self._connect() as db:
            rows = db.execute(
                f"SELECT * FROM judgments WHERE {self._judged_alive} ORDER BY topic_id, doc_id, annotator"
            )
            return [dict(row) for row in rows]


def indexed_text(title: str, text: str) -> str:
    """Văn bản đưa vào chỉ mục: tiêu đề và nội dung, cách nhau một dòng trống."""
    return f"{title}\n\n{text}"
