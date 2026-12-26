"""T4: mã Elias-Fano, công thức kích thước, cận 2n + n*ceil(log2(u/n)) và tìm trên dữ liệu nén."""

from __future__ import annotations

import math
from bisect import bisect_left
from collections import Counter

import numpy as np
import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from visearch.core import bits
from visearch.core import elias_fano as ef
from visearch.core.bits import next_one
from visearch.core.elias_fano import DIRECTORY_BLOCK, EliasFano, EliasFanoLists

from .invariants import source

# Mật độ rất khác nhau: từ kín đặc (u = n) tới rất thưa.
sequences = st.integers(1, 5000).flatmap(
    lambda u: st.tuples(st.sets(st.integers(0, u - 1), max_size=150).map(sorted), st.just(u))
)


@given(sequences)
@example(([], 0))
@example((list(range(64)), 64))
@example((list(range(1, 2048, 2)), 2048))
def test_round_trip_and_random_access(case: tuple[list[int], int]) -> None:
    values, universe = case
    encoded = EliasFano(np.array(values), universe)
    assert encoded.to_array().tolist() == values
    assert len(encoded) == len(values)
    assert [encoded[i] for i in range(len(values))] == values


@given(sequences)
@example((list(range(0, 4096, 4)), 4096))
def test_size_matches_the_formula_and_the_bound(case: tuple[list[int], int]) -> None:
    """Định lý 4.1: nl + n + floor((u-1)/2^l) <= 2n + n*ceil(log2(u/n)), kiểm bằng số nguyên."""
    values, u = case
    n = len(values)
    encoded = EliasFano(np.array(values), u)
    if n == 0:
        assert encoded.size_in_bits() == encoded.bound_in_bits() == 0
        return
    low = max(w for w in range(u.bit_length() + 1) if n << w <= u)
    assert encoded.width == low
    assert encoded.size_in_bits() == n * low + n + ((u - 1) >> low)
    # Bộ nhớ thật chỉ hơn công thức phần làm tròn lên từ máy và một từ đệm cho mỗi mảng.
    assert 64 * encoded._low.size <= n * low + 128
    assert 64 * encoded._high.size <= encoded.high_bits + 127
    assert encoded.directory_bits() == 32 * (encoded.high_bits // DIRECTORY_BLOCK + 1)
    ceiling = next(c for c in range(u.bit_length() + 1) if u <= n << c)
    assert encoded.bound_in_bits() == 2 * n + n * ceiling
    assert encoded.size_in_bits() <= encoded.bound_in_bits()
    if n >= 2:  # không tốt hơn được cận dưới của lý thuyết thông tin: ceil(log2 C(u, n))
        assert encoded.size_in_bits() >= math.log2(math.comb(u, n)) - 1e-6


@given(sequences, st.lists(st.integers(-2, 5002), max_size=20))
def test_next_geq(case: tuple[list[int], int], targets: list[int]) -> None:
    values, universe = case
    encoded = EliasFano(np.array(values), universe)
    for x in targets:
        i = bisect_left(values, x)
        assert encoded.next_geq(x) == (values[i] if i < len(values) else None)


@given(
    st.integers(1, 3000).flatmap(
        lambda u: st.tuples(st.lists(st.sets(st.integers(0, u - 1), max_size=60), max_size=8), st.just(u))
    )
)
def test_many_lists_share_one_directory(case: tuple[list[set[int]], int]) -> None:
    """Phần tử thứ i của dãy c đọc bằng số thứ tự chung start[c] + i; đếm phần tử nhỏ hơn x cũng cho số thứ tự chung."""
    parts, universe = [sorted(part) for part in case[0]], case[1]
    start = np.cumsum([0, *map(len, parts)])
    values = np.array([x for part in parts for x in part], dtype=np.int64)
    lists = EliasFanoLists.packed(values, start, universe)
    reopened = EliasFanoLists(start, universe, lists.low, lists.high)
    for held in (lists, reopened):
        low, high, directory, _, width, zeros, shift = held.arrays
        for c, part in enumerate(parts):
            here = low, high, directory, width[c], zeros[c], shift[c]
            assert [ef.ef_get(*here, start[c] + i) for i in range(len(part))] == part
            for x in {0, universe - 1, universe // 2, *part[:3], *(x + 1 for x in part[-3:] if x + 1 < universe)}:
                assert ef.ef_rank(*here, x) == start[c] + bisect_left(part, x)
    sizes = [int(ef.ef_bits(len(part), universe)) for part in parts]
    assert (
        64 * (lists.low.size + lists.high.size) <= sum(sizes) + sum((universe - 1) >> w for w in lists.width) + 5 * 64
    )


def lumpy(seed: int, size: int = 3000) -> np.ndarray:
    """Dãy dài gồm những cụm sít nhau cách nhau rất xa, để phần cao có đoạn toàn 1 và đoạn toàn 0."""
    rng = np.random.default_rng(seed)
    gaps = np.where(rng.random(size) < 0.01, rng.integers(1, 60_000, size), rng.integers(1, 4, size))
    return np.cumsum(gaps) - gaps[0]


@pytest.mark.parametrize("seed", range(5))
def test_long_lumpy_sequences(seed: int) -> None:
    values = lumpy(seed)
    encoded = EliasFano(values)
    assert encoded.universe == values[-1] + 1
    rng = np.random.default_rng(seed)
    for i in rng.integers(0, values.size, 60).tolist():
        assert encoded[i] == values[i]
    for x in [-3, 0, *rng.integers(0, values[-1] + 1, 60).tolist(), int(values[-1]), encoded.universe]:
        i = int(np.searchsorted(values, x))
        assert encoded.next_geq(x) == (values[i] if i < values.size else None)


def test_many_long_lists() -> None:
    parts = [lumpy(seed) for seed in range(3)]
    universe = 1 + max(int(part[-1]) for part in parts)
    start = np.cumsum([0, *(part.size for part in parts)])
    low, high, directory, _, *layout = EliasFanoLists.packed(np.concatenate(parts), start, universe).arrays
    for c, part in enumerate(parts):
        here = low, high, directory, *(values[c] for values in layout)
        assert [ef.ef_get(*here, start[c] + i) for i in range(0, part.size, 40)] == part[::40].tolist()


def test_many_full_lists() -> None:
    """Dãy kín đặc dùng hết từng bit của phần cao: tính thiếu một bit mỗi dãy là các dãy sau đã sai."""
    n_lists, universe = 300, 5
    start = np.arange(n_lists + 1) * universe
    low, high, directory, _, *layout = EliasFanoLists.packed(np.arange(start[-1]) % universe, start, universe).arrays
    assert not layout[0].any(), "dãy kín thì không có phần thấp"
    for c in range(n_lists):
        here = low, high, directory, *(values[c] for values in layout)
        assert [ef.ef_get(*here, start[c] + i) for i in range(universe)] == list(range(universe))
        assert [ef.ef_rank(*here, x) - start[c] for x in range(universe)] == list(range(universe))


@pytest.mark.parametrize("seed", range(3))
def test_directory_finds_the_nearest_block(seed: int) -> None:
    """Khối bắt đầu là khối cuối cùng còn thiếu bit thứ k; lấy khối sớm hơn thì vẫn đúng nhưng chậm."""
    encoded = EliasFano(lumpy(seed))
    high = np.unpackbits(encoded._high.view(np.uint8), bitorder="little")
    ones = np.concatenate([[0], np.cumsum(high)])
    starts = np.arange(encoded._directory.size) * DIRECTORY_BLOCK
    for count_zeros, before in ((False, ones[starts]), (True, starts - ones[starts])):
        for k in range(1, int(before[-1]) + 2, 7):
            assert ef._seek(encoded._directory, k, count_zeros) == np.flatnonzero(before < k)[-1]


class CountedWords:
    """Mảng từ máy đếm số lần bị đọc."""

    def __init__(self, words: np.ndarray) -> None:
        self.words, self.size, self.reads = words, words.size, 0

    def __getitem__(self, i: int) -> np.generic:
        self.reads += 1
        return self.words[i]


def test_searching_never_scans_a_long_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """O(log n) cả khi x rơi vào một dãy bit 0 rất dài, hay vào một nhóm rất đông phần tử."""
    for name in ("_count_below", "_seek", "ef_get", "ef_rank", "skip_zeros", "skip_ones", "read_bits"):
        monkeypatch.setattr(ef, name, source(getattr(ef, name)))
    for name in ("skip_zeros", "skip_ones"):
        assert source(getattr(bits, name)).__globals__ is vars(bits)
    reads: dict[int, int] = {}
    for n in (1 << 10, 1 << 16):
        for values in ([*range(n - 1), 64 * n - 1], [0, *range(64 * n - n + 1, 64 * n)]):
            encoded = EliasFano(np.array(values))
            for x in (n + 5, 32 * n, 64 * n - n // 2):
                parts = [CountedWords(a) for a in (encoded._low, encoded._high, encoded._directory)]
                found = source(ef._next_geq)(*parts, encoded.width, encoded.n, x)
                assert found == values[bisect_left(values, x)]
                reads[n] = max(reads.get(n, 0), sum(part.reads for part in parts))
    assert reads[1 << 16] <= reads[1 << 10] + 6 * 6, "n tăng 2^6 lần thì chỉ thêm vài bước tìm nhị phân"


@pytest.mark.parametrize(("i", "x"), [(3, 5), (0, 10), (0, 99)])
def test_cursor_with_nothing_left_reads_nothing(i: int, x: int) -> None:
    """Dãy đã hết hoặc x >= u thì trả lời ngay, vì các bit đứng sau đó thuộc danh sách khác."""
    words = CountedWords(np.zeros(1, dtype=np.uint64))
    assert source(ef.ef_next_geq)(words, 0, 3, 1, 3, 10, i, 7, x) == (3, 7, 10)
    assert words.reads == 0


def test_cursor_jumps_over_whole_words(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tới x chỉ phải đọc nhóm có cùng phần cao với x, không duyệt mọi phần tử ở giữa."""
    values = lumpy(9)
    n, u = values.size, int(values[-1]) + 1
    width = int(ef.ef_low_width(n, u))
    words = np.zeros(int(ef.ef_bits(n, u)) // 64 + 2, dtype=np.uint64)
    ef.ef_encode(words, 0, values, u)
    groups = Counter((values >> width).tolist())
    calls = Counter[str]()

    def counted(*args: int) -> int:
        calls["next_one"] += 1
        return int(next_one(*args))

    monkeypatch.setattr(ef, "next_one", counted)
    start = next_one(words, n * width)
    for x in values[::97].tolist():
        calls.clear()
        _, _, value = source(ef.ef_next_geq)(words, 0, n * width, width, n, u, 0, start, x)
        assert value == x
        assert calls["next_one"] <= groups[x >> width] + 2


@given(sequences.filter(lambda case: case[0]), st.integers(0, 130), st.data())
def test_cursor_walks_forward_on_a_shared_bit_array(
    case: tuple[list[int], int], offset: int, data: st.DataObject
) -> None:
    """Nhiều danh sách nằm nối tiếp trong một mảng: đọc ở vị trí bit bất kỳ, con trỏ chỉ tiến."""
    values, u = case
    n = len(values)
    words = np.zeros((offset + int(ef.ef_bits(n, u))) // 64 + 2, dtype=np.uint64)
    ef.ef_encode(words, offset, np.array(values, dtype=np.int32), u)
    decoded = np.empty(n, dtype=np.int64)
    ef.ef_decode(words, offset, n, u, decoded)
    assert decoded.tolist() == values

    width = int(ef.ef_low_width(n, u))
    high = offset + n * width
    i, p = 0, next_one(words, high)
    for x in sorted(data.draw(st.lists(st.integers(0, u + 1), max_size=20))):
        i, p, value = ef.ef_next_geq(words, offset, high, width, n, u, i, p, x)
        expected = max(bisect_left(values, x), 0)
        assert i == expected
        assert value == (values[i] if i < n else u)
        if i == n:
            break


@given(sequences, st.integers(0, 50), st.sets(st.integers(0, 5100), max_size=40))
def test_intersection_with_a_plain_list(case: tuple[list[int], int], base: int, other: set[int]) -> None:
    values, u = case
    n = len(values)
    wanted = sorted(other | {base + u - 1, base + u, base + u + 1})  # có cả số ngay sau vũ trụ
    words = np.zeros(int(ef.ef_bits(n, u)) // 64 + 2, dtype=np.uint64)
    ef.ef_encode(words, 0, np.array(values, dtype=np.int32), u)
    found = ef.ef_intersect(words, 0, n, u, base, np.array(wanted, dtype=np.int32))
    assert found.tolist() == sorted({base + v for v in values} & set(wanted))


def test_directory_covers_long_high_parts() -> None:
    values = np.cumsum(np.random.default_rng(4).integers(1, 9, size=20_000))
    encoded = EliasFano(values)
    assert encoded.directory_bits() < 0.1 * encoded.size_in_bits()
    for i in (0, 1, 511, 512, 9_999, 19_999):
        assert encoded[i] == values[i]
        assert encoded.next_geq(int(values[i])) == values[i]
        assert encoded.next_geq(int(values[i]) + 1) == (values[i + 1] if i + 1 < values.size else None)


@pytest.mark.parametrize(("values", "universe"), [([3, 3], 10), ([5, 2], 10), ([-1, 2], 10), ([1, 10], 10)])
def test_invalid_sequences_are_rejected(values: list[int], universe: int) -> None:
    with pytest.raises(ValueError, match="tăng ngặt"):
        EliasFano(np.array(values), universe)


def test_decoding_nothing_reads_nothing() -> None:
    out = np.empty(0, dtype=np.int64)
    ef.ef_decode(np.empty(0, dtype=np.uint64), 0, 0, 10, out)
    assert ef.ef_intersect(np.empty(0, dtype=np.uint64), 0, 0, 10, 0, np.array([1])).size == 0


def test_index_outside_the_sequence() -> None:
    encoded = EliasFano(np.array([1, 4]))
    for i in (-1, 2):
        with pytest.raises(IndexError, match=f"^{i}$"):  # do chính lớp này từ chối, không phải do đọc tràn mảng
            encoded[i]


def test_universe_defaults_to_just_above_the_largest_value() -> None:
    assert EliasFano(np.array([0, 4])).universe == 5
    assert EliasFano(np.array([], dtype=np.int64)).universe == 0
    assert EliasFano(np.array([0, 4])).next_geq(-7) == 0
