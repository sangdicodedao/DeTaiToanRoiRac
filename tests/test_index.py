"""F5: chỉ mục cập nhật tăng dần luôn cho kết quả như dựng lại từ đầu."""

from __future__ import annotations

import json
import os
import tempfile
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule

from visearch.core import files
from visearch.core import index as index_module
from visearch.core.index import Index
from visearch.core.query import Phrase, Term
from visearch.core.resolver import FuzzyIndex, Resolver
from visearch.core.segment import Segment

from .oracle import Oracle
from .strategies import WORDS, corpora, texts, words


def check_against_oracle(index: Index, texts_by_id: dict[int, str]) -> None:
    oracle = Oracle(texts_by_id, fold=False)
    snapshot = index.snapshot
    assert snapshot.n_docs == len(texts_by_id)
    assert snapshot.live.to_sorted().tolist() == sorted(texts_by_id)
    assert snapshot.avgdl == pytest.approx(oracle.avgdl)
    assert snapshot.n_terms == len(oracle.vocabulary)
    for word in WORDS:
        expected = oracle.docs_of(Term(word))
        assert snapshot.docs(word).tolist() == expected
        assert snapshot.df(word) == len(expected)
        assert snapshot.intersect_compressed(snapshot.live.to_sorted(), word).tolist() == expected


class IndexMachine(RuleBasedStateMachine):
    """Chuỗi thêm, xóa, gộp, lưu rồi đọc lại bất kỳ; sau mỗi bước so với chuẩn vét cạn."""

    def __init__(self) -> None:
        super().__init__()
        self.folder = tempfile.TemporaryDirectory()
        self.index = Index()
        self.texts: dict[int, str] = {}
        self.next_id = 0

    @initialize(documents=st.lists(texts, max_size=8))
    def start(self, documents: list[str]) -> None:
        added = {i: text for i, text in enumerate(documents)}
        self.index.add_many(added.items())
        self.texts = added
        self.next_id = len(documents)

    @rule(text=texts, gap=st.integers(0, 70))
    def add(self, text: str, gap: int) -> None:
        doc = self.next_id + gap
        self.index.add(doc, text)
        self.texts[doc] = text
        self.next_id = doc + 1

    @precondition(lambda self: self.texts)
    @rule(data=st.data())
    def delete(self, data: st.DataObject) -> None:
        doc = data.draw(st.sampled_from(sorted(self.texts)))
        assert self.index.delete(doc, self.texts.pop(doc))

    @rule()
    def compact(self) -> None:
        self.index.compact()
        assert len(self.index.snapshot.segments) <= 1
        assert not self.index.snapshot.has_deleted
        assert not self.index.snapshot.deleted_df

    @rule()
    def reload(self) -> None:
        folder = Path(self.folder.name)
        self.index.save(folder)
        self.index = Index.load(folder)
        kept = {segment.file_name for segment in self.index.snapshot.segments}
        assert {path.name for path in folder.glob("segment-*.npz")} == kept

    @rule(data=st.data())
    def retain(self, data: st.DataObject) -> None:
        kept = data.draw(st.sets(st.sampled_from(sorted(self.texts)))) if self.texts else set()
        self.index.retain(np.array(sorted(kept), dtype=np.int64))
        self.texts = {doc: text for doc, text in self.texts.items() if doc in kept}

    @invariant()
    def agrees_with_brute_force(self) -> None:
        check_against_oracle(self.index, self.texts)

    @invariant()
    def segments_cover_disjoint_increasing_ranges(self) -> None:
        for left, right in pairwise(self.index.snapshot.segments):
            assert left.base + left.span <= right.base

    def teardown(self) -> None:
        self.folder.cleanup()


TestIndexMachine = IndexMachine.TestCase
TestIndexMachine.settings = settings(max_examples=40, stateful_step_count=20)


@given(corpora(), st.lists(words, min_size=2, max_size=4))
def test_phrases_agree_with_brute_force(documents: dict[int, str], phrase: list[str]) -> None:
    """Mệnh đề 2.2: cụm từ là giao các danh sách địa chỉ đã tịnh tiến."""
    index = Index()
    for doc, text in documents.items():
        index.add(doc, text)
    leaf = Phrase(tuple(phrase))
    oracle = Oracle(documents)
    matches = Resolver(index.snapshot, FuzzyIndex()).phrase_matches(leaf)
    found = {int(d): int(c) for m in matches for d, c in zip(m.docs, m.counts, strict=True)}
    assert found == {d: oracle.frequency(leaf, d) for d in documents if oracle.holds(leaf, d)}


def test_number_of_segments_grows_logarithmically() -> None:
    index = Index()
    for doc in range(200):
        index.add(doc, "một hai ba bốn")
        assert len(index.snapshot.segments) <= (doc + 1).bit_length() + 1


def test_large_loads_are_split_into_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(index_module, "BUILD_CHUNK", 3)
    documents = {doc: WORDS[doc % len(WORDS)] for doc in range(10)}
    index = Index()
    index.add_many(documents.items())
    check_against_oracle(index, documents)


def test_compressed_intersection_skips_segments_without_the_word() -> None:
    index = Index()
    for start, text in ((0, "an"), (300, "ba"), (600, "an ba")):
        index.add_many((start + i, text) for i in range(200 if start == 0 else 60 if start == 300 else 5))
    snapshot = index.snapshot
    assert len(snapshot.segments) == 3
    everything = snapshot.live.to_sorted()
    assert snapshot.intersect_compressed(everything, "ba").tolist() == [*range(300, 360), *range(600, 605)]
    assert snapshot.intersect_compressed(np.array([5, 700], dtype=np.int32), "an").tolist() == [5]
    assert snapshot.intersect_compressed(everything, "zz").tolist() == []


def test_only_words_changed_by_unaccenting_are_listed() -> None:
    index = Index()
    index.add(1, "hoa hóa hòa đa 漢字 αβ")
    assert index.snapshot.segments[0].fold_map == {"hoa": ["hòa", "hóa"], "da": ["đa"]}


def test_document_ids_must_increase() -> None:
    index = Index()
    index.add(5, "an")
    for doc in (5, 3):
        with pytest.raises(ValueError, match="docID"):
            index.add(doc, "ba")
    with pytest.raises(ValueError, match="docID"):
        index.add_many([(8, "an"), (7, "ba")])
    check_against_oracle(index, {5: "an"})


def test_deleting() -> None:
    index = Index()
    index.add_many([(1, "an ba"), (2, "ca")])
    assert not index.delete(9, "an ba")
    with pytest.raises(ValueError, match="không khớp"):
        index.delete(1, "văn bản khác")
    assert index.delete(1, "an ba")
    assert not index.delete(1, "an ba")
    check_against_oracle(index, {2: "ca"})
    assert index.delete(2, "ca")
    check_against_oracle(index, {})
    index.add(3, "đa")
    check_against_oracle(index, {3: "đa"})


def test_readers_keep_a_consistent_snapshot() -> None:
    index = Index()
    index.add(1, "an")
    before = index.snapshot
    index.add(2, "an")
    index.delete(1, "an")
    assert before.docs("an").tolist() == [1]
    assert index.snapshot.docs("an").tolist() == [2]
    assert index.snapshot.version > before.version


@pytest.mark.parametrize("step", ["segment", "manifest"])
def test_interrupted_save_keeps_the_previous_index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str) -> None:
    index = Index()
    index.add(1, "an ba")
    index.save(tmp_path)
    index.add(2, "ca")
    replace = os.replace

    def power_cut(source: Path, target: Path) -> None:
        if target.name.startswith(step):
            raise OSError("mất điện")
        replace(source, target)

    monkeypatch.setattr(os, "replace", power_cut)
    with pytest.raises(OSError, match="mất điện"):
        index.save(tmp_path)
    check_against_oracle(Index.load(tmp_path), {1: "an ba"})

    monkeypatch.undo()
    index.save(tmp_path)  # lần sau lưu được, và dọn luôn những gì lần hỏng để lại
    check_against_oracle(Index.load(tmp_path), {1: "an ba", 2: "ca"})
    kept = {segment.file_name for segment in index.snapshot.segments}
    assert {path.name for path in tmp_path.iterdir()} == {"manifest.json", *kept}


def test_busy_files_are_retried(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Chương trình sao lưu giữ tệp trong chốc lát thì chờ; giữ mãi thì báo lỗi chứ không treo."""
    monkeypatch.setattr(files, "PAUSE", 0)
    replace = os.replace
    refusals = 0

    def busy(source: Path, target: Path) -> None:
        nonlocal refusals
        if refusals > 0:
            refusals -= 1
            raise PermissionError("tệp đang được dùng")
        replace(source, target)

    monkeypatch.setattr(os, "replace", busy)
    index = Index()
    index.add(1, "an")
    refusals = files.ATTEMPTS - 1
    index.save(tmp_path)
    check_against_oracle(Index.load(tmp_path), {1: "an"})
    refusals = files.ATTEMPTS
    with pytest.raises(PermissionError):
        index.save(tmp_path)
    assert refusals == 0


def test_leftover_files_that_cannot_be_deleted_are_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    index = Index()
    index.add(1, "an")
    index.save(tmp_path)
    old = next(tmp_path.glob("segment-*.npz"))

    def refuse(*_: object, **__: object) -> None:
        raise PermissionError("tệp đang được dùng")

    index.add(2, "ba")
    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", refuse)
        index.save(tmp_path)
    assert old.exists()
    index.save(tmp_path)
    assert not old.exists()
    check_against_oracle(Index.load(tmp_path), {1: "an", 2: "ba"})


def rewrite_manifest(folder: Path, sealed: bool, **changes: object) -> None:
    path = folder / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) | changes
    if sealed:
        del manifest["checksum"]
        manifest["checksum"] = index_module._checksum(manifest)
    path.write_text(json.dumps(manifest), encoding="utf-8")


def test_an_index_belongs_to_one_store(tmp_path: Path) -> None:
    index = Index()
    index.add(1, "an")
    index.save(tmp_path, "kho thứ nhất")
    assert Index.load(tmp_path, "kho thứ nhất").snapshot.n_docs == 1
    with pytest.raises(ValueError, match="kho khác"):
        Index.load(tmp_path, "kho thứ hai")


@pytest.mark.parametrize(
    ("changes", "sealed", "message"),
    [
        ({"format": 99}, True, "phiên bản"),
        ({"n_docs": 7}, False, "mã kiểm"),
        ({"live": "zz"}, True, "hex"),
        ({"segments": ["segment-khong-co.npz"]}, True, "tệp chỉ mục hỏng"),
        ({"segments": 5}, True, "không đọc được chỉ mục"),
    ],
)
def test_a_damaged_manifest_is_reported(tmp_path: Path, changes: dict[str, object], sealed: bool, message: str) -> None:
    index = Index()
    index.add(1, "an ba")
    index.save(tmp_path)
    rewrite_manifest(tmp_path, sealed, **changes)
    with pytest.raises(ValueError, match=message):
        Index.load(tmp_path)


@pytest.mark.parametrize("content", [b"", b"{", b"[]", b"null", b"\xff\xfe", b'{"checksum": 0}'])
def test_an_unreadable_manifest_is_reported(tmp_path: Path, content: bytes) -> None:
    (tmp_path / "manifest.json").write_bytes(content)
    with pytest.raises(ValueError):
        Index.load(tmp_path)


def test_damaged_files_are_reported(tmp_path: Path) -> None:
    index = Index()
    index.add(1, "an ba")
    index.save(tmp_path)

    path = next(tmp_path.glob("segment-*.npz"))
    whole = path.read_bytes()
    segment = index.snapshot.segments[0]
    segment.words = segment.words[:0]
    segment.save(tmp_path / "thiếu.npz")
    for damaged in (b"", whole[:200], whole[: len(whole) // 2], (tmp_path / "thiếu.npz").read_bytes()):
        path.write_bytes(damaged)
        with pytest.raises(ValueError, match="tệp chỉ mục hỏng"):
            Segment.load(path)
        path.unlink()  # tệp phải được đóng, nếu không Windows sẽ không cho xóa
