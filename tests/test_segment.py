"""Đoạn chỉ mục nén: đọc lại đúng tần suất, vị trí; kích thước đúng như công thức."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core.elias_fano import ef_bits, ef_decode
from visearch.core.segment import K1, B, Segment, SegmentBuilder, merge_segments
from visearch.core.textproc import tokenize

from .strategies import corpora


def build(documents: dict[int, str]) -> Segment:
    builder = SegmentBuilder()
    for doc, text in documents.items():
        builder.add(doc, text)
    return builder.build()


def positions(tokens: list[str], word: str) -> list[int]:
    return [i for i, token in enumerate(tokens) if token == word]


@given(corpora(), st.data())
def test_frequencies_and_positions_are_recovered(documents: dict[int, str], data: st.DataObject) -> None:
    segment = build(documents)
    tokens = {doc: tokenize(text) for doc, text in documents.items()}
    assert segment.terms == sorted({t for words in tokens.values() for t in words})
    wanted = data.draw(st.sets(st.sampled_from(sorted(documents)))) | {max(documents)}
    for tid, term in enumerate(segment.terms):
        docs = [doc for doc, words in tokens.items() if term in words]
        counts = [tokens[doc].count(term) for doc in docs]
        assert segment.docs(tid).tolist() == docs
        assert segment.frequencies(tid).tolist() == counts
        addresses = segment.addresses([tid], np.array(sorted(wanted), dtype=np.int32))
        expected = [
            int(segment.token_start[doc - segment.base]) + p
            for doc in sorted(wanted)
            for p in positions(tokens[doc], term)
        ]
        assert addresses.tolist() == expected
        found, hits = segment.docs_at(addresses)
        assert dict(zip(found.tolist(), hits.tolist(), strict=True)) == {
            doc: count for doc, count in zip(docs, counts, strict=True) if doc in wanted
        }


@given(corpora(), st.data())
def test_several_words_at_once(documents: dict[int, str], data: st.DataObject) -> None:
    segment = build(documents)
    if not segment.terms:
        return
    tokens = {doc: tokenize(text) for doc, text in documents.items()}
    group = data.draw(st.lists(st.sampled_from(segment.terms), min_size=1, max_size=5, unique=True))
    tids = [segment.vocab[term] for term in group]
    assert segment.docs_of_any(tids).tolist() == [d for d, words in tokens.items() if set(group) & set(words)]
    wanted = data.draw(st.sets(st.sampled_from(sorted(documents))))
    addresses = segment.addresses(tids, np.array(sorted(wanted), dtype=np.int32))
    assert np.all(np.diff(addresses) > 0)
    docs, places = segment.locate(addresses)
    assert list(zip(docs.tolist(), places.tolist(), strict=True)) == [
        (doc, i) for doc in sorted(wanted) for i, word in enumerate(tokens[doc]) if word in group
    ]


def peaks_by_definition(
    segment: Segment, docs: np.ndarray, tfs: np.ndarray, saturating: bool, scale: int, shift: int
) -> list[float]:
    peaks = [0.0] * (((segment.span - 1) >> shift) + 1)
    for doc, tf in zip((docs - segment.base).tolist(), (tfs / scale).tolist(), strict=True):
        length = K1 * (1 - B + B * segment.doc_len[doc] / segment.avgdl)
        peaks[doc >> shift] = max(peaks[doc >> shift], tf / (tf + length) if saturating else tf)
    return peaks


@given(corpora(), st.booleans(), st.integers(0, 6))
def test_peaks_of_every_window(documents: dict[int, str], saturating: bool, shift: int) -> None:
    segment = build(documents)
    assert segment.avgdl == pytest.approx(np.mean([len(tokenize(text)) for text in documents.values()]))
    for tid in range(len(segment.terms)):
        peaks = segment.peaks(segment.block(tid), saturating, 1, shift)
        expected = peaks_by_definition(segment, segment.docs(tid), segment.frequencies(tid), saturating, 1, shift)
        assert peaks.tolist() == pytest.approx(expected, rel=1e-12)
        # Bảng chỉ được giữ lại khi không tốn hơn một số thực cho mỗi mục của danh sách.
        kept = segment.peaks(segment.block(tid), saturating, 1, shift) is peaks
        assert kept == (segment.df[tid] >= peaks.size)


@given(corpora())
def test_component_sizes_add_up(documents: dict[int, str]) -> None:
    segment = build(documents)
    sizes = segment.sizes
    assert sizes["docs"] + sizes["tfs"] + sizes["positions"] == segment.offsets[-1]
    assert sizes["docs"] == sum(int(ef_bits(int(df), segment.span)) for df in segment.df)
    assert sizes["tfs"] == sum(int(ef_bits(int(df), int(cf))) for df, cf in zip(segment.df, segment.cf, strict=True))
    assert (sizes["postings"], segment.n_terms) == (segment.df.sum(), len(segment.terms))


@given(corpora(), corpora(), st.data())
def test_merging_equals_building_from_the_surviving_documents(
    first: dict[int, str], second: dict[int, str], data: st.DataObject
) -> None:
    offset = max(first) + 1
    second = {doc + offset: text for doc, text in second.items()}
    documents = first | second
    dead = data.draw(st.sets(st.sampled_from(sorted(documents)))) - {min(documents)}
    live = np.zeros(max(documents) // 64 + 1, dtype=np.uint64)
    for doc in documents.keys() - dead:
        live[doc >> 6] |= np.uint64(1) << np.uint64(doc & 63)
    a, b = build(first), build(second)
    merged, purged = merge_segments(a, b, live)
    expected = build({doc: text for doc, text in documents.items() if doc not in dead})
    assert merged.terms == expected.terms
    assert merged.n_docs == expected.n_docs
    assert merged.avgdl == pytest.approx(expected.avgdl)
    for tid in range(len(merged.terms)):
        assert merged.docs(tid).tolist() == expected.docs(tid).tolist()
        assert merged.frequencies(tid).tolist() == expected.frequencies(tid).tolist()
        everywhere = np.array(sorted(documents.keys() - dead), dtype=np.int32)
        relative = [
            s.addresses([tid], everywhere) - s.token_start[np.repeat(s.docs(tid), s.frequencies(tid)) - s.base]
            for s in (merged, expected)
        ]
        assert relative[0].tolist() == relative[1].tolist()
    lost = {t: sum(t in tokenize(documents[doc]) for doc in dead) for t in {*a.terms, *b.terms}}
    assert purged == {term: count for term, count in lost.items() if count}


def test_segments_must_not_overlap() -> None:
    a, b = build({0: "an", 5: "ba"}), build({5: "ca"})
    with pytest.raises(ValueError, match="rời nhau"):
        merge_segments(a, b, np.full(1, 2**64 - 1, dtype=np.uint64))


@given(st.dictionaries(st.integers(0, 40), st.integers(1, 90), min_size=1), st.sampled_from([1, 16]))
def test_temporary_block(frequencies: dict[int, int], scale: int) -> None:
    segment = build({doc + 100: "an " * (doc % 7 + 1) for doc in range(41)})
    docs = np.array(sorted(frequencies), dtype=np.int32) + np.int32(100)
    tfs = np.array([frequencies[d - 100] for d in docs], dtype=np.int32)
    block = segment.make_block(docs, tfs)
    assert (block.df, block.cf) == (docs.size, int(tfs.sum()))
    decoded = np.empty(docs.size, dtype=np.int64)
    ef_decode(block.words, block.offset, block.df, segment.span, decoded)
    assert (decoded + segment.base).tolist() == docs.tolist()
    for saturating in (True, False):
        peaks = segment.peaks(block, saturating, scale, 3)
        assert peaks.tolist() == pytest.approx(peaks_by_definition(segment, docs, tfs, saturating, scale, 3))
        assert segment.peaks(block, saturating, scale, 3) is not peaks, "danh sách tạm không được nhớ"


def test_builder_rejects_bad_input() -> None:
    builder = SegmentBuilder()
    with pytest.raises(ValueError, match="chưa có tài liệu"):
        builder.build()
    with pytest.raises(ValueError, match="docID"):
        builder.add(-1, "an")
    builder.add(3, "an")
    with pytest.raises(ValueError, match="docID"):
        builder.add(3, "ba")


def test_segment_too_large_for_addresses() -> None:
    segment = build({0: "an", 1: "ba"})
    segment.doc_len = np.array([2**31 - 5, 10], dtype=np.int32)
    with pytest.raises(OverflowError, match="32 bit"):
        _ = segment.token_start


def test_documents_without_any_word() -> None:
    segment = build({0: "", 3: "..."})
    assert (segment.n_docs, segment.span, segment.terms, segment.n_tokens) == (2, 4, [], 0)
