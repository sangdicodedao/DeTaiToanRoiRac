"""Kho và chỉ mục luôn khớp nhau, kể cả sau khi tiến trình dừng giữa chừng hoặc tệp chỉ mục hỏng."""

from __future__ import annotations

import os
import shutil
import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np
import pytest

from visearch.core.index import Index
from visearch.service.library import Library, LibraryInUse
from visearch.service.store import DuplicateDocument, Store

Opener = Callable[[Path], Library]


@pytest.fixture
def open_library() -> Iterator[Opener]:
    """Mở kho; mở lại một thư mục thì đóng bản đang mở trước, như khi tiến trình cũ đã tắt."""
    opened: list[Library] = []

    def opener(folder: Path) -> Library:
        for library in opened:
            if library.folder == folder:
                library.close()
        opened.append(Library(folder))
        return opened[-1]

    yield opener
    for library in opened:
        library.close()


def found(library: Library, query: str) -> list[int]:
    return library.engine.match(query).tolist()


def consistent(library: Library) -> bool:
    indexes = (library.engine.index, library.engine.titles)
    return all(index.snapshot.live.to_sorted().tolist() == library.store.ids() for index in indexes)


@pytest.fixture
def library(tmp_path: Path, open_library: Opener) -> Library:
    library = open_library(tmp_path)
    library.add("Một", "toán rời rạc", "1.txt")
    library.add("Hai", "tin học", "2.txt")
    library.add("Ba", "toán học", "3.txt")
    library.save()
    return library


def test_add_search_delete_and_reopen(library: Library, open_library: Opener) -> None:
    assert found(library, "toán") == [1, 3]
    assert found(library, "một") == [1], "tiêu đề cũng được lập chỉ mục"
    assert library.delete(1)
    assert not library.delete(1)
    assert found(library, "toán") == [3]
    reopened = open_library(library.folder)
    assert found(reopened, "toán") == [3]
    assert consistent(reopened)


def test_titles_are_indexed_on_their_own(library: Library, open_library: Opener) -> None:
    library.add("Toán", "chữ " * 50 + "toán", "4.txt")
    library.save()
    for opened in (library, open_library(library.folder)):
        assert opened.engine.ranked("toán", 1).docs == [4], "bài đúng tên đứng trước dù dài nhất"
    library.delete(4)
    assert library.engine.titles.snapshot.df("toán") == 0


def test_duplicates_leave_the_index_untouched(library: Library) -> None:
    version = library.engine.index.snapshot.version
    with pytest.raises(DuplicateDocument):
        library.add("Một", "toán rời rạc", "khác.txt")
    assert library.engine.index.snapshot.version == version


def test_failed_indexing_is_rolled_back(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: object) -> None:
        raise MemoryError

    for index in (library.engine.titles, library.engine.index):
        monkeypatch.setattr(index, "add", fail)
        with pytest.raises(MemoryError):
            library.add("Bốn", "x", "4.txt")
        assert library.store.ids() == [1, 2, 3]
        assert consistent(library)


def test_documents_stored_but_not_indexed_are_picked_up(library: Library, open_library: Opener) -> None:
    """Dừng giữa một lượt nạp: một bài đã tìm được nhưng chỉ mục chưa lưu, một bài mới kịp ghi vào kho."""
    library.add("Bốn", "hình học", "4.txt")
    assert found(library, "hình") == [4]
    library.store.add("Năm", "số học", "5.txt")
    reopened = open_library(library.folder)
    assert found(reopened, "học") == [2, 3, 4, 5]
    assert consistent(reopened)


def test_documents_deleted_but_still_indexed_are_dropped(library: Library, open_library: Opener) -> None:
    """Dừng sau khi xóa khỏi kho, trước khi lưu chỉ mục."""
    library.store.delete(3)
    library.store.add("Bốn", "đại số", "4.txt")
    reopened = open_library(library.folder)
    assert found(reopened, "toán") == [1]
    assert found(reopened, "đại") == [4]
    assert reopened.engine.index.snapshot.df("học") == 1
    assert consistent(reopened)


@pytest.mark.parametrize("name", ["index", "titles"])
@pytest.mark.parametrize("damage", ["manifest", "changed", "segment", "missing"])
def test_damaged_index_is_rebuilt_from_the_store(
    library: Library, open_library: Opener, name: str, damage: str
) -> None:
    folder = library.folder / name
    manifest = folder / "manifest.json"
    segment = next(folder.glob("segment-*.npz"))
    if damage == "manifest":
        manifest.write_text("{", encoding="utf-8")
    elif damage == "changed":  # vẫn là JSON hợp lệ, nhưng một con số đã sai
        manifest.write_text(manifest.read_text(encoding="utf-8").replace('"n_docs": 3', '"n_docs": 2'), "utf-8")
    elif damage == "segment":
        segment.write_bytes(segment.read_bytes()[:100])
    else:
        segment.unlink()
    reopened = open_library(library.folder)
    assert found(reopened, "toán") == [1, 3]
    assert reopened.engine.index.snapshot.n_docs == reopened.engine.titles.snapshot.n_docs == 3
    assert consistent(reopened)


def test_index_missing_an_old_document_is_rebuilt(library: Library, open_library: Opener) -> None:
    index = Index.load(library.index_folder, library.store.identity)
    index.retain(np.array([1, 3]))
    index.save(library.index_folder, library.store.identity)
    reopened = open_library(library.folder)
    assert found(reopened, "tin") == [2]
    assert consistent(reopened)


def test_index_of_another_store_is_not_used(library: Library, open_library: Opener, tmp_path: Path) -> None:
    """Chép đè documents.db của kho khác: số hiệu tài liệu trùng nhau nhưng nội dung thì không."""
    other = open_library(tmp_path / "khác")
    for number in range(3):
        other.add(f"Bài {number}", "lịch sử", "")
    other.close()
    library.close()
    for path in library.folder.glob("documents.db*"):
        path.unlink()
    shutil.copy(other.store.path, library.store.path)
    reopened = open_library(library.folder)
    assert found(reopened, "toán") == []
    assert found(reopened, "lịch") == [1, 2, 3]
    assert consistent(reopened)


def test_index_newer_than_the_store_is_not_used(library: Library, open_library: Opener) -> None:
    """Phục hồi documents.db từ bản sao lưu cũ rồi thêm bài: số hiệu được cấp lại cho nội dung khác."""
    library.store.close()
    backup = library.store.path.read_bytes()
    library.add("Bốn", "hình học", "4.txt")
    library.add("Năm", "đại số", "5.txt")
    library.save()
    library.close()
    library.store.path.write_bytes(backup)
    reopened = open_library(library.folder)
    assert found(reopened, "hình") == []
    assert consistent(reopened)


def test_a_folder_is_opened_by_one_program_at_a_time(library: Library) -> None:
    with pytest.raises(LibraryInUse, match="đang được mở"):
        Library(library.folder)
    library.add("Bốn", "hình học", "4.txt")
    assert found(library, "hình") == [4], "bản đang mở vẫn chạy bình thường"
    library.close()
    again = Library(library.folder)
    assert found(again, "hình") == [4]
    again.close()


def test_a_full_disk_does_not_lose_the_document(
    library: Library, open_library: Opener, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Không lưu được chỉ mục thì tài liệu vẫn nằm trong kho, tìm được ngay và lần sau lưu bù."""

    def disk_full(*_: object) -> None:
        raise OSError("đĩa đầy")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", disk_full)
        assert library.add("Bốn", "hình học", "4.txt") == 4
        library.save()
        assert library.delete(1)
    assert "Chưa lưu được chỉ mục (đĩa đầy)" in caplog.text
    assert found(library, "hình") == [4]
    reopened = open_library(library.folder)
    assert found(reopened, "hình") == [4]
    assert found(reopened, "toán") == [3]
    assert consistent(reopened)


def test_failed_deletion_leaves_everything_in_place(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    def locked(*_: object) -> None:
        raise sqlite3.OperationalError("database is locked")

    with monkeypatch.context() as patch:
        patch.setattr(library.store, "delete", locked)
        with pytest.raises(sqlite3.OperationalError):
            library.delete(1)
    assert found(library, "toán") == [1, 3]
    assert consistent(library)


def test_text_is_stored_the_way_it_is_indexed(library: Library) -> None:
    """Chữ tổ hợp, ký tự ẩn và chữ Eth được sửa trước khi ghi, nên đoạn trích cắt đúng chỗ."""
    doc = library.add(
        "Ða\u0323i ho\u0323c", "Tru\u031bo\u031b\u0300ng Ða\u0323i ho\u200b\u0323c Vie\u0323\u0302t Nam", "5.txt"
    )
    row = library.store.get(doc)
    assert row is not None
    assert (row["title"], row["text"]) == ("Đại học", "Trường Đại học Việt Nam")
    with pytest.raises(DuplicateDocument):
        library.add("Đại học", "Trường Đại học Việt Nam", "khác.txt")
    assert library.delete(doc)


def test_empty_folder_and_prepared_store(tmp_path: Path, open_library: Opener) -> None:
    assert open_library(tmp_path / "trống").engine.index.snapshot.n_docs == 0
    store = Store(tmp_path / "sẵn" / "documents.db")
    store.add_many([("A", "một hai", ""), ("B", "hai ba", "")])
    store.close()
    assert found(open_library(tmp_path / "sẵn"), "hai") == [1, 2]


def test_statistics(library: Library) -> None:
    assert library.timing_summary() == {"count": 0, "buckets": []}
    for millis in (0.5, 1.0, 3.0, 500.0):
        library.record(millis, millis / 2)
    timing = library.timing_summary()
    assert (timing["count"], timing["median"], timing["max"]) == (4, 2.0, 500.0)
    assert [b["count"] for b in timing["buckets"]] == [1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
    assert timing["buckets"][-1]["to"] is None

    sizes = library.index_sizes()
    assert sizes["n_docs"] == 3
    assert sizes["n_terms"] == 8
    assert sizes["postings"] == sizes["occurrences"] == 10
    assert sizes["file_bytes"] > sizes["titles_file_bytes"] > 0
    library.compact()
    assert len(library.index_sizes()["segments"]) == 1


def test_sizes_while_another_request_replaces_the_files(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    size, listing = library.index_sizes()["file_bytes"], Path.glob
    monkeypatch.setattr(Path, "glob", lambda folder, name: [*listing(folder, name), folder / "segment-vừa-dọn.npz"])
    assert library.index_sizes()["file_bytes"] == size


def test_warm_up_prepares_fuzzy_search(library: Library) -> None:
    assert not library.ready.is_set()
    library.warm_up()
    assert library.ready.is_set()
    assert len(library.engine.fuzzy.exact) == 8
