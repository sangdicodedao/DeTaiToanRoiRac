"""Kho SQLite: tài liệu, truy vấn đánh giá và nhãn."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from visearch.service import store as store_module
from visearch.service.store import DuplicateDocument, Store, indexed_text


@pytest.fixture
def store(tmp_path: Path) -> Iterator[Store]:
    store = Store(tmp_path / "kho" / "documents.db")
    yield store
    store.close()


def test_a_file_that_is_not_a_store_is_released(tmp_path: Path) -> None:
    path = tmp_path / "documents.db"
    path.write_text("không phải tệp SQLite " * 100, encoding="utf-8")
    with pytest.raises(sqlite3.DatabaseError):
        Store(path)
    path.unlink()  # Windows không cho xóa tệp còn đang mở


def test_documents(store: Store) -> None:
    first = store.add("Một", "nội dung", "a.txt")
    second = store.add("Hai", "nội dung", "b.txt")
    assert (first, second) == (1, 2)
    with pytest.raises(DuplicateDocument) as caught:
        store.add("Một", "nội dung", "khác.txt")
    assert caught.value.doc_id == first
    assert store.count() == 2
    assert store.ids() == [1, 2]
    row = store.get(first)
    assert row is not None and (row["title"], row["text"], row["source"]) == ("Một", "nội dung", "a.txt")
    assert store.get(99) is None
    assert set(store.get_many([1, 2, 99])) == {1, 2}
    assert store.get_many([]) == {}
    assert store.delete(first)
    assert not store.delete(first)
    assert store.add("Ba", "x", "c.txt") == 3, "số hiệu đã xóa không được dùng lại"


def test_bulk_loading_skips_duplicates(store: Store) -> None:
    rows = [("A", "một", "1"), ("A", "một", "2"), ("B", "hai", "3")]
    assert store.add_many(rows) == 2
    first, second = store.ids()
    assert list(store.iter_texts()) == [(first, indexed_text("A", "một")), (second, indexed_text("B", "hai"))]
    assert [doc for doc, _ in store.iter_texts(after=first)] == [second]
    assert [doc for doc, _ in store.iter_texts(limit=1)] == [first]


def test_listing_filters_by_title_without_diacritics(store: Store) -> None:
    for title in ("Hà Nội", "Đà Nẵng", "HÀ TĨNH", "Huế 100%"):
        store.add(title, "nội dung " + title, "")
    total, rows = store.list_page(0, 2)
    assert total == 4
    assert [row["title"] for row in rows] == ["Huế 100%", "HÀ TĨNH"]
    assert rows[0]["n_chars"] == len("nội dung Huế 100%")
    assert [r["title"] for r in store.list_page(2, 2)[1]] == ["Đà Nẵng", "Hà Nội"]
    for needle, expected in {"ha ": ["HÀ TĨNH", "Hà Nội"], "đa n": ["Đà Nẵng"], "0%": ["Huế 100%"], "zz": []}.items():
        total, rows = store.list_page(0, 10, needle)
        assert total == len(expected)
        assert [row["title"] for row in rows] == expected, needle


def complete(store: Store, text: str, limit: int = 6) -> list[str]:
    return [row["title"] for row in store.complete_title(text, limit)]


def test_titles_are_completed_while_typing(store: Store) -> None:
    for title in ("Cầu Rồng ở Đà Nẵng", "Đà Nẵng về đêm", "Đà Nẵng", "Đa năng", "Quốc lộ 1A"):
        store.add(title, "nội dung " + title, "")
    names = ["Đa năng", "Đà Nẵng", "Đà Nẵng về đêm", "Cầu Rồng ở Đà Nẵng"]  # tên ngắn trước, rồi tới tên có từ như vậy
    assert complete(store, "da n") == names
    assert complete(store, "  ĐÀ N") == names, "không phân biệt dấu và hoa thường"
    assert complete(store, "da n", 3) == names[:3]
    assert complete(store, "nang") == names
    assert complete(store, "ang") == [], "chỉ nhận chỗ bắt đầu một từ"
    assert complete(store, "1a") == ["Quốc lộ 1A"]
    assert complete(store, " ") == []


def test_the_list_of_titles_follows_every_change(store: Store) -> None:
    store.add("Hà Nội", "một", "")
    assert complete(store, "ha") == ["Hà Nội"]
    store.add("Hà Nam", "hai", "")
    assert complete(store, "ha") == ["Hà Nam", "Hà Nội"]
    store.add_many([("Hà Giang", "ba", "")])
    assert complete(store, "ha g") == ["Hà Giang"]
    store.delete(1)
    assert complete(store, "ha") == ["Hà Nam", "Hà Giang"]
    another = Store(store.path)  # chương trình khác xóa thì kho này không được báo
    another.delete(2)
    another.close()
    assert complete(store, "ha") == ["Hà Giang"]


def test_titles_added_while_the_list_is_being_read(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    store.add("Cũ", "một", "")
    read = store_module._Names

    def slow(rows: Iterator[tuple[int, str]]) -> store_module._Names:
        names = read(rows)
        store.add("Mới", "hai", "")
        return names

    with monkeypatch.context() as patch:
        patch.setattr(store_module, "_Names", slow)
        assert complete(store, "moi") == []
    assert complete(store, "moi") == ["Mới"]


def test_failed_writes_are_rolled_back(store: Store) -> None:
    def rows() -> Iterator[tuple[str, str, str]]:
        yield "A", "x", ""
        raise RuntimeError("nguồn dữ liệu đứt giữa chừng")

    with pytest.raises(RuntimeError, match="giữa chừng"):
        store.add_many(rows())
    assert store.count() == 0


def test_many_threads_share_the_store(store: Store) -> None:
    with ThreadPoolExecutor(8) as pool:
        ids = list(pool.map(lambda i: store.add(f"T{i}", "x", ""), range(40)))
        assert sorted(ids) == list(range(1, 41))
        assert all(pool.map(lambda doc: store.get(doc) is not None, ids))
    assert store.count() == 40


def test_topics_and_judgments(store: Store) -> None:
    doc = store.add("A", "x", "")
    topic = store.add_topic("mượn sách")
    assert store.add_topic("mượn sách", "mô tả mới") == topic
    store.judge(topic, doc, "An", 1)
    store.judge(topic, doc, "An", 2)
    store.judge(topic, doc, "Bình", 0)
    assert store.topics() == [
        {"id": topic, "query": "mượn sách", "description": "mô tả mới", "judged": {"An": 1, "Bình": 1}}
    ]
    assert [(j["annotator"], j["grade"]) for j in store.judgments()] == [("An", 2), ("Bình", 0)]
    store.delete(doc)
    assert store.judgments() == [], "nhãn của tài liệu đã xóa không được tính"
    assert store.delete_topic(topic)
    assert not store.delete_topic(topic)
    assert store.topics() == []


def test_deleting_a_topic_removes_its_judgments(store: Store) -> None:
    doc, topic = store.add("A", "x", ""), store.add_topic("q")
    store.judge(topic, doc, "An", 1)
    store.delete_topic(topic)
    assert store.judgments() == []
