"""Kho của bản trực tuyến: các bài có sẵn nằm trong những tệp tĩnh, mỗi yêu cầu chỉ tải những khoảng byte nó cần.

Phần tìm kiếm vẫn là mã của bản cài; các lớp ở đây chỉ thay chỗ lấy dữ liệu. Gặp phần chưa tải thì chúng gọi
``Loader.need``. Với một phép đọc, ``need`` bỏ dở phép đọc ấy, ``Loader.run`` tải phần thiếu rồi chạy lại từ đầu; phép
đọc không để lại dấu vết nên chạy lại mấy lần cũng được. Lệnh ghi không chạy lại được, nên ``need`` đứng chờ tải xong.

Tài liệu người dùng thêm vẫn nằm trong SQLite và trong các đoạn chỉ mục nhỏ như ở bản cài, số hiệu nối tiếp các bài có
sẵn. ``corpus.py`` ghi ra các tệp mà mô-đun này đọc.
"""

from __future__ import annotations

import asyncio
import io
import json
import sqlite3
import zlib
from bisect import bisect_left, bisect_right
from collections import OrderedDict
from collections.abc import Callable, Iterable, Iterator
from functools import cached_property, partial
from itertools import chain, islice, pairwise
from operator import itemgetter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any, NamedTuple, Protocol

import numpy as np
from numba import njit

from visearch.core.bitset import BitSet
from visearch.core.elias_fano import EliasFanoLists
from visearch.core.engine import Options, SearchEngine
from visearch.core.fm_index import ANY, FMIndex, TooBroad
from visearch.core.fuzzy import BKTree, Tree, codes_of
from visearch.core.index import Index, Snapshot
from visearch.core.query import Phrase, Term
from visearch.core.ranking import Unit
from visearch.core.resolver import MAX_FUZZY_LENGTH, FuzzyIndex, Matches, Resolver
from visearch.core.segment import Segment, decode_docs, decode_tfs, next_uid, term_offsets
from visearch.core.textproc import normalize_text, strip_diacritics, tokenize
from visearch.core.vbyte import decode_numbers
from visearch.service.library import Library, Texts
from visearch.service.loaders import LoadError
from visearch.service.store import DuplicateDocument, Store, digest_of, indexed_text

PAGE = 512  # số từ máy của một trang, đơn vị nhỏ nhất khi tải danh sách nén
PAGES_PER_FILE = 256  # mỗi tệp danh sách nén dài 1 MB
ARTICLES_PER_FILE = 1000
GAP = 4  # hai trang hay hai khối cần tải cách nhau không quá ngần này thì tải luôn phần ở giữa
MOST = 300  # số quãng nhiều nhất của một lần tải, chưa kể chỗ sang tệp mới
MOST_WORDS = 10_000  # mẫu có dấu * phải lọc nhiều từ hơn thế, hoặc
MOST_BYTES = 16 << 20  # phải tải nhiều danh sách nén hơn thế, thì quá rộng để tìm qua mạng
KEPT_ARTICLES = 500  # số bài vừa đọc được giữ trong bộ nhớ
GIVE_WAY_SECONDS = 0.02  # việc không gấp nghỉ chừng này rồi xem lại đã tới lượt mình chưa

REMOVED = """
CREATE TABLE IF NOT EXISTS removed (id INTEGER PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL);
INSERT INTO sqlite_sequence SELECT 'documents', {count}
    WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'documents');
"""


# ---- tải dữ liệu -----------------------------------------------------------------------------------------------------


class Part(NamedTuple):
    """Một khoảng byte của một tệp; ``stop`` là None thì lấy tới hết tệp."""

    name: str
    start: int
    stop: int | None
    keep: Callable[[bytes], None]  # cất phần vừa tải vào chỗ của nó


class Source(Protocol):
    """Nơi giữ các tệp; ném ``Unreachable`` khi không lấy được."""

    def read(self, name: str, start: int, stop: int | None) -> bytes: ...

    async def fetch(self, name: str, start: int, stop: int | None) -> bytes: ...


class Unreachable(LoadError):
    """Không tải được dữ liệu của kho; thông điệp dành cho người dùng."""


class Missing(BaseException):
    """Phép đọc phải dừng vì thiếu dữ liệu. Không phải một lỗi, nên không để ``except Exception`` nào bắt mất."""

    def __init__(self, parts: list[Part]) -> None:
        super().__init__(f"còn thiếu {len(parts)} phần")
        self.parts = parts


class Loader:
    def __init__(self, source: Source) -> None:
        self.source = source
        self.lacking: list[Part] = []  # những phần mà lượt chạy hiện tại thấy thiếu
        self.began = 0.0  # lúc người dùng bắt đầu chờ phép đọc hiện tại
        self._restartable = False
        self._waited_for = 0  # số phép đọc không ``patient`` chưa xong
        self._coming: dict[tuple[Any, ...], asyncio.Future[None]] = {}
        self._files: dict[str, Any] = {}

    def need(self, parts: list[Part]) -> None:
        """Bảo đảm đã có ``parts``: phép đọc thì ném ``Missing``, lệnh ghi thì đứng chờ tải xong."""
        if self._restartable:
            raise Missing(parts)
        for part in parts:
            part.keep(self.source.read(*part[:3]))

    def attempt[T](self, work: Callable[..., T], *given: Any, otherwise: T) -> T:
        """``work(*given)``; nếu thiếu dữ liệu thì ghi lại phần thiếu và trả ``otherwise`` để phép đọc đi tiếp.

        Nhờ vậy một lượt chạy gom được mọi phần nó cần. Kết quả của lượt ấy là tạm, ``run`` sẽ bỏ đi.
        """
        try:
            return work(*given)
        except Missing as stopped:
            self.lacking += stopped.parts
            return otherwise

    def check(self) -> None:
        """Dừng phép đọc tại đây nếu nó đang chạy với kết quả tạm."""
        if self.lacking:
            raise Missing([])

    async def run[T](self, work: Callable[[], T], patient: bool = False) -> T:
        """Kết quả của phép đọc ``work``: chạy, thiếu gì thì tải rồi chạy lại, tới khi đủ dữ liệu.

        Python trong trình duyệt chỉ làm được một việc một lúc. Việc ``patient`` nhường cho tới khi mọi phép đọc khác đã
        xong, để người đang chờ kết quả tìm kiếm không phải chờ thêm việc ấy.
        """
        began = perf_counter()
        self._waited_for += not patient
        try:
            while True:
                while patient and self._waited_for:
                    await asyncio.sleep(GIVE_WAY_SECONDS)
                self.began, self._restartable = began, True
                try:
                    result = work()
                except Missing as stopped:
                    self.lacking += stopped.parts
                except Exception:
                    if not self.lacking:  # nếu thiếu dữ liệu thì lỗi này chỉ là hậu quả
                        raise
                finally:
                    self._restartable = False
                    lacking, self.lacking = self.lacking, []  # trong lúc chờ tải, yêu cầu khác có thể chạy
                if not lacking:
                    return result
                await asyncio.gather(*map(self._bring, lacking))
        finally:
            self._waited_for -= not patient

    async def _bring(self, part: Part) -> None:
        """Tải một phần; hai yêu cầu cùng cần một phần thì chỉ tải một lần."""
        key = part[:3]
        if key not in self._coming:
            self._coming[key] = asyncio.ensure_future(self._fetch(part))
            self._coming[key].add_done_callback(lambda _: self._coming.pop(key))
        await self._coming[key]

    async def _fetch(self, part: Part) -> None:
        part.keep(await self.source.fetch(*part[:3]))

    def file[T](self, name: str, read: Callable[[bytes], T]) -> T:
        """Nội dung trọn một tệp, đọc bằng ``read`` khi vừa tải về."""
        if name not in self._files:
            self.need([Part(name, 0, None, lambda data: self._files.update({name: read(data)}))])
        found: T = self._files[name]
        return found


def arrays(data: bytes) -> dict[str, np.ndarray]:
    with np.load(io.BytesIO(data)) as packed:
        return dict(packed)


def runs(places: np.ndarray, gap: int, per_file: int) -> Iterator[tuple[int, int]]:
    """Gom các chỗ tăng dần thành từng quãng [đầu, sau cuối).

    Hai chỗ cách nhau không quá ``gap`` thì chung một quãng, nhưng không quãng nào vắt qua hai tệp.
    """
    if places.size:
        cut = (np.diff(places) > gap) | (np.diff(places // per_file) > 0)
        for run in np.split(places, np.flatnonzero(cut) + 1):
            yield int(run[0]), int(run[-1]) + 1


def widest(places: np.ndarray) -> int:
    """Khoảng trống lớn nhất nên tải luôn cho đỡ phải xin thêm lượt: ``GAP``, trừ khi các chỗ rời rạc tới mức vẫn còn
    hơn ``MOST`` lượt.
    """
    gaps = np.diff(places)
    return GAP if gaps.size < MOST else max(GAP, int(np.partition(gaps, -MOST)[-MOST]))


# ---- từ điển và danh sách nén ----------------------------------------------------------------------------------------


def low_width(n: np.ndarray, u: np.ndarray | int) -> np.ndarray:
    """``ef_low_width`` cho cả mảng: bề rộng phần thấp của các danh sách có n > 0 phần tử nhỏ hơn u."""
    return np.maximum(np.frexp(u / n)[1].astype(np.int64) - 1, 0)


def list_bits(n: np.ndarray, u: np.ndarray | int) -> np.ndarray:
    """``ef_bits`` cho cả mảng: số bit của các danh sách ấy."""
    width = low_width(n, u)
    bits: np.ndarray = n * width + n + (u - 1 >> width)
    return bits


@njit(cache=True)
def prefix_sizes(words, offsets, df, cf, span, doc_len, tids, last):
    """Với mỗi từ, xét các bài chứa nó cho tới bài ``last`` (tính từ base), ít nhất là bài đầu tiên: số lần từ xuất hiện
    trong các bài ấy và tổng số âm tiết của chúng.
    """
    counts = np.zeros(tids.size, dtype=np.int64)
    lengths = np.zeros(tids.size, dtype=np.int64)
    for k in range(tids.size):
        t = tids[k]
        docs = decode_docs(words, offsets[t], np.int64(df[t]), span, 0)
        tfs = decode_tfs(words, offsets[t], np.int64(df[t]), cf[t], span)
        for i in range(docs.size):
            if i > 0 and docs[i] > last:
                break
            counts[k] += tfs[i]
            lengths[k] += doc_len[docs[i]]
    return counts, lengths


class _Table[T](dict[str, T]):
    """Bảng tra điền dần: hỏi chữ nào thì mở khối từ điển có thể chứa chữ ấy."""

    def __init__(self, lexicon: Lexicon) -> None:
        super().__init__()
        self._lexicon = lexicon

    def get(self, key: str, default: Any = None) -> Any:
        found = super().get(key)
        if found is None:
            self._lexicon.open_for([key])
            found = super().get(key, default)
        return found

    def __contains__(self, key: object) -> bool:
        return self.get(str(key)) is not None


class Lexicon:
    """Từ điển của các bài có sẵn, xếp theo (dạng bỏ dấu, từ) để mọi biến thể dấu của một chữ nằm cạnh nhau.

    Nó được cắt thành khối nén chừng 500 từ, các từ cùng dạng bỏ dấu luôn chung một khối. Hỏi tới khối nào mới giải nén
    khối ấy.
    """

    NAME = "dictionary.bin"

    def __init__(self, loader: Loader, base: dict[str, np.ndarray], span: int) -> None:
        self._loader = loader
        self._span = span
        self._first = base["first"].tobytes().decode().split("\n")  # dạng bỏ dấu đứng đầu mỗi khối
        self._term_at, self._byte_at, self._bit_at = (base[name].tolist() for name in ("term_at", "byte_at", "bit_at"))
        self._terms: list[list[str]] = [[] for _ in self._first]  # các từ của từng khối đã mở
        self._whole: bytes | None = None  # cả tệp từ điển, khi đã tải xong
        self.size = self._term_at[-1]
        self.vocab: _Table[int] = _Table(self)
        self.fold_map: _Table[list[str]] = _Table(self)
        self.df = np.empty(self.size, np.int32)
        self.cf, self.pos_total = np.empty(self.size, np.int64), np.empty(self.size, np.int64)
        self.offsets = np.empty(self.size + 1, np.int64)

    def open_for(self, words: Iterable[str]) -> None:
        """Mở mọi khối có thể chứa ``words``, để các bảng đã có đủ những gì liên quan tới chúng."""
        self._open_all({max(bisect_right(self._first, strip_diacritics(word)) - 1, 0) for word in words})

    def starting_with(self, head: str) -> list[str]:
        """Một dãy từ liền nhau có đủ mọi từ mà dạng bỏ dấu bắt đầu bằng ``head``."""
        low = max(bisect_left(self._first, head) - 1, 0)
        high = bisect_right(self._first, head, lo=low, key=lambda bare: bare[: len(head)])
        self._open_all(range(low, high))
        return list(chain.from_iterable(self._terms[low:high]))

    def names(self, tids: list[int]) -> list[str]:
        self._open_all({bisect_right(self._term_at, tid) - 1 for tid in tids})
        return [self.name(tid) for tid in tids]

    def _open_all(self, blocks: Iterable[int]) -> None:
        closed = np.array(sorted(block for block in blocks if not self._terms[block]), np.int64)
        parts = [self._part(closed, *run) for run in runs(closed, widest(closed), len(self._first))]
        if self._whole is not None:
            for _, start, stop, keep in parts:
                keep(self._whole[start:stop])
        elif parts:
            self._loader.need(parts)

    def _part(self, wanted: np.ndarray, first: int, stop: int) -> Part:
        """Các khối trong [first, stop); tải cả quãng nhưng chỉ mở những khối ``wanted``."""
        start = self._byte_at[first]

        def keep(data: bytes) -> None:
            for block in wanted[(wanted >= first) & (wanted < stop)].tolist():
                self._open(block, data[self._byte_at[block] - start : self._byte_at[block + 1] - start])

        return Part(self.NAME, start, self._byte_at[stop], keep)

    def fetch_all(self) -> None:
        """Có trọn từ điển thì không tra cứu nào còn phải chờ mạng."""
        self._whole = self._loader.file(self.NAME, bytes)

    def _open(self, block: int, data: bytes) -> None:
        if self._terms[block]:
            return
        raw = zlib.decompress(data)
        text_end = 4 + int.from_bytes(raw[:4], "little")
        terms = raw[4:text_end].decode().split("\n")
        packed = np.frombuffer(raw, np.uint8, offset=text_end).copy()  # Numba dịch riêng cho mảng chỉ đọc
        numbers = decode_numbers(packed, 3 * len(terms)).reshape(3, len(terms))
        low, high = self._term_at[block], self._term_at[block + 1]
        self.df[low:high] = numbers[0]
        self.cf[low:high] = numbers[0] + numbers[1]
        self.pos_total[low:high] = numbers[2]
        inside = term_offsets(self.df[low:high], self.cf[low:high], self.pos_total[low:high], self._span)
        self.offsets[low : high + 1] = inside + self._bit_at[block]
        self.vocab.update(zip(terms, range(low, high), strict=True))
        for term in terms:
            if not term.isascii() and (bare := strip_diacritics(term)) != term:
                dict.setdefault(self.fold_map, bare, []).append(term)
        self._terms[block] = terms

    def name(self, tid: int) -> str:
        """Từ mang số hiệu ``tid``, thuộc một khối đã mở."""
        block = bisect_right(self._term_at, tid) - 1
        return self._terms[block][tid - self._term_at[block]]


class RemoteSegment(Segment):
    """Đoạn chỉ mục của các bài có sẵn. Mảng từ máy có đủ chỗ ngay từ đầu, còn nội dung thì tải dần theo trang."""

    def __init__(self, loader: Loader, articles: Articles, base: dict[str, np.ndarray], header: dict[str, Any]) -> None:
        self._loader = loader
        self._articles = articles
        self.uid = next_uid()
        self.base, self.span, self.n_docs = 1, articles.count, articles.count
        self.doc_len = decode_numbers(base["doc_len"], self.span).astype(np.int32)
        self.n_tokens, self.n_terms, self.sizes = header["n_tokens"], header["n_terms"], header["sizes"]
        self.lexicon = Lexicon(loader, base, self.span)
        self.vocab, self.fold_map = self.lexicon.vocab, self.lexicon.fold_map
        self.df, self.cf, self.pos_total = self.lexicon.df, self.lexicon.cf, self.lexicon.pos_total
        self.offsets = self.lexicon.offsets
        self.words = np.empty(header["n_words"], np.uint64)
        self._here = np.zeros(self.words.size // PAGE + 1, dtype=bool)  # các trang đã tải
        self._listed = np.zeros(self.lexicon.size, dtype=bool)  # đã có dãy tài liệu và dãy tần suất của từ này
        self._reached = np.zeros(self.lexicon.size, np.int32)  # đã có dãy vị trí của từ này tới hết tài liệu nào
        self._peaks = {}

    def words_for(self, tids: Iterable[int]) -> np.ndarray:
        asked = np.fromiter(tids, np.int64)
        absent = asked[~self._listed[asked]]
        if absent.size:
            self._load(*self._lists(absent))
            self._listed[absent] = True
        return self.words

    def _lists(self, tids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Chỗ của dãy tài liệu và dãy tần suất: bit đầu, và bit sau cuối cũng là bit đầu của dãy vị trí."""
        start, df = self.offsets[tids], self.df[tids].astype(np.int64)
        return start, start + list_bits(df, self.span) + list_bits(df, self.cf[tids])

    def warm_up(self) -> None:
        _ = self.token_start

    def candidates(self, pattern: str) -> list[str]:
        """Từ điển xếp theo dạng bỏ dấu nên chỉ mẫu mở đầu bằng dấu * mới cần tải chỉ mục FM."""
        if head := pattern.partition(ANY)[0]:
            return self.lexicon.starting_with(head)
        return self.lexicon.names(
            self._loader.file("patterns.npz", opened_index).candidates(pattern, MOST_WORDS).tolist()
        )

    def matching(self, pattern: str, unaccented: bool) -> list[str]:
        found = super().matching(pattern, unaccented)
        lists = self._lists(np.array([self.vocab[term] for term in found], np.int64))
        if sum(stop - first for first, stop in self._absent(*lists)) * PAGE * 8 > MOST_BYTES:
            raise TooBroad
        return found

    def _absent(self, start: np.ndarray, stop: np.ndarray) -> Iterator[tuple[int, int]]:
        """Các quãng trang còn thiếu để có mọi bit trong từng khoảng [start, stop), kèm một từ máy đệm mà hạt nhân luôn
        đọc thêm.
        """
        edges = np.zeros(self._here.size + 1, np.int32)
        np.add.at(edges, (start >> 6) // PAGE, 1)
        np.add.at(edges, (stop + 63 >> 6) // PAGE + 1, -1)
        absent = np.flatnonzero((np.cumsum(edges[:-1]) > 0) & ~self._here)
        return runs(absent, widest(absent), PAGES_PER_FILE)

    def _load(self, start: np.ndarray, stop: np.ndarray) -> None:
        parts = [self._part(*run) for run in self._absent(start, stop)]
        if parts:
            self._loader.need(parts)

    def _part(self, first: int, stop: int) -> Part:
        number, inside = divmod(first, PAGES_PER_FILE)
        low, high = first * PAGE, min(stop * PAGE, self.words.size)

        def keep(data: bytes) -> None:
            self.words[low:high] = np.frombuffer(data, np.uint64)
            self._here[first:stop] = True

        start = inside * PAGE * 8
        return Part(f"words/{number:03}.bin", start, start + (high - low) * 8, keep)

    def addresses(self, tids: list[int], wanted: np.ndarray) -> np.ndarray:
        """Đã có toàn văn của mọi bài ``wanted`` thì đếm thẳng trên toàn văn, khỏi tải dãy vị trí."""
        if self.has_articles(wanted):
            docs, names = wanted.tolist(), {self.lexicon.name(tid) for tid in tids}
            starts = self.token_start[wanted - self.base].tolist()
            found = [
                start + i
                for doc, start in zip(docs, starts, strict=True)
                for i, token in enumerate(self._articles.tokens(doc))
                if token in names
            ]
            return np.array(found, dtype=np.int32)
        self.fetch_positions(tids, wanted)
        return super().addresses(tids, wanted)

    def has_articles(self, docs: np.ndarray) -> bool:
        return self._articles.has(docs.tolist())

    def fetch_positions(self, tids: list[int], wanted: np.ndarray) -> None:
        """Tải dãy vị trí của các từ, chỉ tới bài cuối cùng trong ``wanted``.

        Phần đầu dãy gồm k số đầu tiên: k phần thấp, và phần cao tới bit 1 thứ k. Bit ấy không nằm xa hơn k cộng với
        phần cao của tổng độ dài các bài đã qua.
        """
        words, last, asked = self.words_for(tids), int(wanted[-1]), np.array(tids, np.int64)
        short = asked[self._reached[asked] < last]
        if not short.size:
            return
        # Kể cả bài đầu tiên của mỗi từ dù nó nằm sau ``wanted``: hạt nhân luôn tìm bit 1 đầu tiên của phần cao.
        k, reach = prefix_sizes(
            words, self.offsets, self.df, self.cf, self.span, self.doc_len, short, last - self.base
        )  # fmt: skip
        low, cf = self._lists(short)[1], self.cf[short]
        width = low_width(cf, self.pos_total[short])
        high = low + cf * width
        self._load(np.concatenate([low, high]), np.concatenate([low + k * width, high + k + (reach >> width) + 1]))
        self._reached[short] = last


def opened_index(data: bytes) -> FMIndex:
    saved = arrays(data)
    start = saved["start"]
    return FMIndex(saved["letters"], EliasFanoLists(start, int(start[-1]) + 1, saved["low"], saved["high"]))


# ---- chịu lỗi gõ -----------------------------------------------------------------------------------------------------


class _Words:
    """Các từ của một cây BK, cắt ra từ một chuỗi dài khi được hỏi: cả triệu chuỗi nhỏ tốn bộ nhớ gấp nhiều lần."""

    def __init__(self, text: str, starts: np.ndarray, more: list[str]) -> None:
        self._text, self._starts, self._more = text, starts, more

    def __len__(self) -> int:
        return len(self._starts) - 1 + len(self._more)

    def __getitem__(self, i: int) -> str:
        own = len(self._starts) - 1
        return self._text[self._starts[i] : self._starts[i + 1]] if i < own else self._more[i - own]

    def __add__(self, more: list[str]) -> _Words:
        return _Words(self._text, self._starts, self._more + more)


def plant(seeds: dict[str, np.ndarray], name: str) -> Tree:
    """Dựng lại cây BK từ phần mà ``corpus.seeds`` đã ghi, và bỏ phần ấy khỏi ``seeds`` cho đỡ tốn bộ nhớ.

    Các từ xếp theo thứ tự thăm. Cha của một nút là nút gần nhất đứng trước nó mà nông hơn nó một tầng, nên chỉ cần độ
    sâu, không cần con trỏ nào.
    """
    text = seeds.pop(f"{name}_words").tobytes().decode()
    low, high = seeds.pop(f"{name}_depth").astype(np.int32)
    depth, edge = low + (high << 8), seeds.pop(f"{name}_edge").astype(np.int32)
    letters = np.frombuffer(text.encode("utf-32-le"), dtype=np.int32)
    breaks = np.flatnonzero(letters == ord("\n"))
    starts = np.zeros(breaks.size + 2, np.int64)
    starts[1:-1] = breaks - np.arange(breaks.size)
    joined = text.replace("\n", "")
    starts[-1] = len(joined)

    child, sibling = np.full(depth.size, -1, np.int32), np.full(depth.size, -1, np.int32)
    by_level = np.argsort(depth, kind="stable").astype(np.int32)
    levels = np.split(by_level, np.cumsum(np.bincount(depth))[:-1])
    for above, here in pairwise(levels):
        parent = above[np.searchsorted(above, here) - 1]
        same = np.flatnonzero(parent[1:] == parent[:-1]) + 1
        sibling[here[same]] = here[same - 1]
        child[parent] = here
    words: Any = _Words(joined, starts, [])
    return Tree(codes_of(joined), starts, child, sibling, edge, int(np.diff(starts).max()), words)


class _Known(set[str]):
    """Các từ đã có trong một cây: những từ có sẵn thì tra từ điển, chỉ ghi lại từ mới của người dùng."""

    def __init__(self, has: Callable[[str], bool]) -> None:
        super().__init__()
        self._has = has

    def __contains__(self, word: object) -> bool:
        return super().__contains__(word) or self._has(str(word))


class RemoteFuzzy(FuzzyIndex):
    """Hai cây BK của các bài có sẵn được tải về trong lúc người dùng đã tìm được; từ của tài liệu mới chèn thêm vào."""

    def __init__(self, loader: Loader, lexicon: Lexicon, ready: list[Segment]) -> None:
        super().__init__()
        self._loader = loader
        self._lexicon = lexicon
        self._planted = False
        self._seen = {segment.uid for segment in ready}

    def sync(self, snapshot: Snapshot) -> None:
        if not self._planted:
            self._loader.attempt(self._lexicon.fetch_all, otherwise=None)  # tải cùng lúc với hai cây
            trees = self._loader.file("trees.npz", arrays)
            self._loader.check()
            self.exact = BKTree.grown(plant(trees, "exact"), _Known(self._lexicon.vocab.__contains__))
            self.folded = BKTree.grown(plant(trees, "folded"), _Known(self._has_folded))
            self._planted = True
            self.forget()
        super().sync(snapshot)

    def _has_folded(self, bare: str) -> bool:
        accented = self._lexicon.fold_map.get(bare, ())
        return bare in self._lexicon.vocab or any(len(term) <= MAX_FUZZY_LENGTH for term in accented)


class PatientResolver(Resolver):
    """Lá nào thiếu dữ liệu thì trả một kết quả tạm, để cả truy vấn chỉ mất vài lượt tải dù có bao nhiêu lá."""

    def __init__(self, loader: Loader, *given: Any) -> None:
        super().__init__(*given)
        self._loader = loader

    def _fetch_lists(self, leaf: Term | Phrase) -> None:
        """Tải một lượt danh sách của mọi biến thể."""
        for segment in self.snapshot.segments:
            if isinstance(segment, RemoteSegment):
                words = (v.text for group in self.groups(leaf) for v in group)
                segment.words_for(tid for word in words if (tid := segment.vocab.get(word)) is not None)

    def docs(self, leaf: Term | Phrase) -> np.ndarray:
        def read() -> np.ndarray:
            self._fetch_lists(leaf)
            return super(PatientResolver, self).docs(leaf)

        # Chưa biết thì coi như lá khớp mọi tài liệu: phép giao với các lá khác vẫn được làm tiếp.
        return self._loader.attempt(read, otherwise=self.snapshot.live.to_sorted())

    def single(self, leaf: Term | Phrase) -> str | None:
        def read() -> str | None:
            word = super(PatientResolver, self).single(leaf)
            if word is not None:
                self._fetch_lists(leaf)
            return word

        return self._loader.attempt(read, otherwise=None)

    def size_bound(self, leaf: Term | Phrase) -> int:
        return self._loader.attempt(super().size_bound, leaf, otherwise=0)

    def unit(self, leaf: Term | Phrase) -> Unit:
        return self._loader.attempt(super().unit, leaf, otherwise=Unit("", 0.0, (None,) * len(self.snapshot.segments)))

    def count_phrase(self, phrase: Phrase, enough: int) -> int:
        return self._loader.attempt(super().count_phrase, phrase, enough, otherwise=enough)

    def _phrase_in(self, segment: Segment, phrase: Phrase, docs: np.ndarray | None = None) -> Matches:
        """Tải một lượt mọi dãy vị trí của cụm từ."""
        if isinstance(segment, RemoteSegment):
            tids = self._phrase_tids(segment, phrase)
            if docs is None:
                docs = self._holding_all(segment, tids)
            if docs.size and not segment.has_articles(docs):
                segment.fetch_positions([tid for group in tids for tid in group], docs)
        return super()._phrase_in(segment, phrase, docs)

    def _holding_all(self, segment: Segment, tids: list[list[int]]) -> np.ndarray:
        """Tải một lượt mọi danh sách của cụm từ."""
        if all(tids):
            segment.words_for([tid for group in tids for tid in group])
        return super()._holding_all(segment, tids)


class RemoteEngine(SearchEngine):
    def __init__(self, index: Index, titles: Index, loader: Loader, lexicon: Lexicon) -> None:
        super().__init__(index, titles)
        self.resolver: Any = partial(PatientResolver, loader)
        self.fuzzy = RemoteFuzzy(loader, lexicon, [index.snapshot.segments[0], titles.snapshot.segments[0]])
        self._loader = loader
        self._lexicon = lexicon

    def _resolver(self, options: Options, words: Iterable[str], titles: bool = False, ranked: bool = False) -> Resolver:
        words = list(words)
        known = [word for word in words if ANY not in word]
        self._loader.attempt(self._lexicon.open_for, known, otherwise=None)  # mọi khối của truy vấn trong một lượt tải
        return super()._resolver(options, words, titles, ranked)


# ---- toàn văn --------------------------------------------------------------------------------------------------------


class _Article:
    def __init__(self, packed: bytes) -> None:
        self.title, self.source, self.text = zlib.decompress(packed).decode().split("\n", 2)

    @cached_property
    def tokens(self) -> list[str]:
        return tokenize(indexed_text(self.title, self.text))


class Articles:
    """Toàn văn các bài có sẵn, số hiệu từ 1 tới ``count``; mỗi bài nén riêng để tải được từng bài."""

    def __init__(self, loader: Loader, base: dict[str, np.ndarray], count: int, added_at: str) -> None:
        self._loader = loader
        self.count = count
        self.added_at = added_at
        lengths = decode_numbers(base["article_bytes"], count)
        self._at = np.concatenate([[0], np.cumsum(lengths, dtype=np.int64)])  # vị trí nếu các tệp nối liền nhau
        self._kept: OrderedDict[int, _Article] = OrderedDict()

    def has(self, ids: list[int]) -> bool:
        return all(doc_id in self._kept for doc_id in ids)

    def tokens(self, doc_id: int) -> list[str]:
        return self._kept[doc_id].tokens

    def get(self, ids: Iterable[int]) -> dict[int, dict[str, Any]]:
        """Các hàng giống như đọc từ bảng ``documents``, số hiệu tăng dần."""
        absent, ids = [], sorted(ids)
        for doc_id in ids:
            if doc_id in self._kept:
                self._kept.move_to_end(doc_id)
            else:
                absent.append(doc_id - 1)
        if absent:
            self._loader.need([self._part(*run) for run in runs(np.array(absent), 1, ARTICLES_PER_FILE)])
        return {
            doc_id: {"id": doc_id, "title": a.title, "source": a.source, "added_at": self.added_at, "text": a.text}
            for doc_id, a in ((doc_id, self._kept[doc_id]) for doc_id in ids)
        }

    def _part(self, first: int, stop: int) -> Part:
        number = first // ARTICLES_PER_FILE
        cuts = (self._at[first : stop + 1] - self._at[first]).tolist()

        def keep(data: bytes) -> None:
            for i in range(stop - first):
                self._kept[first + i + 1] = _Article(data[cuts[i] : cuts[i + 1]])
            while len(self._kept) > KEPT_ARTICLES:  # một yêu cầu không bao giờ cần tới chừng ấy bài
                self._kept.popitem(last=False)

        start = int(self._at[first] - self._at[number * ARTICLES_PER_FILE])
        return Part(f"texts/{number:03}.bin", start, start + cuts[-1], keep)

    def titles(self) -> dict[int, str]:
        """Tên của mọi bài theo số hiệu, xếp theo tên."""

        def read(data: bytes) -> dict[int, str]:
            found = arrays(data)
            return dict(zip(found["ids"].tolist(), found["titles"].tobytes().decode().split("\n"), strict=True))

        return self._loader.file("titles.npz", read)

    def find(self, digest: str) -> int | None:
        """Số hiệu của bài có mã băm này.

        Chỉ so 64 bit đầu: khả năng một tệp khác hẳn mà trùng chừng ấy bit với một trong 100.000 bài là 5 phần 10^15.
        """
        hashes = self._loader.file("hashes.bin", lambda data: np.frombuffer(data, np.uint64))
        found = np.flatnonzero(hashes == np.uint64(int(digest[:16], 16)))
        return int(found[0]) + 1 if found.size else None


# ---- kho -------------------------------------------------------------------------------------------------------------


class RemoteStore(Store):
    """Các bài có sẵn chỉ đọc, cộng với tài liệu của người dùng trong SQLite.

    Xóa một bài có sẵn là ghi nó vào bảng ``removed``.
    """

    def __init__(self, path: Path, articles: Articles, loader: Loader) -> None:
        self._articles = articles
        self._loader = loader
        super().__init__(path)
        with self._connect() as db:
            db.executescript(REMOVED.format(count=articles.count))
            self._removed = {row["id"] for row in db.execute("SELECT id FROM removed")}
        ours = f"doc_id BETWEEN 1 AND {articles.count} AND doc_id NOT IN (SELECT id FROM removed)"
        self._judged_alive = f"({ours} OR {Store._judged_alive})"

    def _is_ours(self, doc_id: int) -> bool:
        return 1 <= doc_id <= self._articles.count and doc_id not in self._removed

    def removed(self) -> list[sqlite3.Row]:
        with self._connect() as db:
            return db.execute("SELECT * FROM removed").fetchall()

    def add(self, title: str, text: str, source: str) -> int:
        known = self._articles.find(digest_of(normalize_text(title), normalize_text(text)))
        if known is not None and known not in self._removed:
            raise DuplicateDocument(known)
        return super().add(title, text, source)

    def delete(self, doc_id: int) -> bool:
        if not self._is_ours(doc_id):
            return super().delete(doc_id)
        article = self._articles.get([doc_id])[doc_id]
        with self._connect() as db:
            db.execute("INSERT INTO removed VALUES (?, ?, ?)", (doc_id, article["title"], article["text"]))
        self._removed.add(doc_id)
        self._version = object()
        return True

    def get(self, doc_id: int) -> dict[str, Any] | None:
        return self._articles.get([doc_id])[doc_id] if self._is_ours(doc_id) else super().get(doc_id)

    def get_many(self, doc_ids: list[int]) -> dict[int, dict[str, Any]]:
        self._loader.check()  # đừng tải toàn văn của những bài lấy nhầm
        theirs = super().get_many([doc_id for doc_id in doc_ids if doc_id > self._articles.count])
        return theirs | self._articles.get(filter(self._is_ours, doc_ids))

    def count(self) -> int:
        return self._articles.count - len(self._removed) + super().count()

    def _newest(self, offset: int, limit: int) -> list[int]:
        theirs, skipped = super()._newest(offset, limit), max(offset - super().count(), 0)
        ours = filter(self._is_ours, range(self._articles.count, 0, -1))
        return theirs + list(islice(ours, skipped, skipped + limit - len(theirs)))

    def _summaries(self, ids: list[int]) -> list[dict[str, Any]]:
        theirs = super()._summaries([doc_id for doc_id in ids if doc_id > self._articles.count])
        ours = self._articles.get(doc_id for doc_id in ids if doc_id <= self._articles.count)
        for row in reversed(ours.values()):
            theirs.append({name: row[name] for name in ("id", "title", "source", "added_at")})
            theirs[-1]["n_chars"] = len(row["text"])
        return theirs

    def _titles_of(self, ids: list[int]) -> dict[int, str]:
        titles = self._articles.titles()
        return {doc_id: titles[doc_id] for doc_id in ids if self._is_ours(doc_id)} | super()._titles_of(ids)

    def _title_rows(self) -> Iterator[tuple[int, str]]:
        ours = (row for row in self._articles.titles().items() if row[0] not in self._removed)
        yield from sorted(chain(ours, super()._title_rows()), key=itemgetter(1))


class RemoteLibrary(Library):
    def __init__(self, folder: Path, loader: Loader, base: bytes, titles: bytes) -> None:
        """``base`` và ``titles`` là nội dung hai tệp ``base.npz`` và ``titles.idx``."""
        opened = arrays(base)
        self._header = json.loads(opened["header"].tobytes())
        self._loader = loader
        self._articles = Articles(loader, opened, self._header["n_docs"], self._header["added_at"])
        self._body = RemoteSegment(loader, self._articles, opened, self._header)
        with TemporaryDirectory() as name:
            Path(name, "titles.idx").write_bytes(titles)
            self._titles = Segment.load(Path(name, "titles.idx"))
        super().__init__(folder)
        (folder / "runs").mkdir(exist_ok=True)
        for name, results in self._header["runs"].items():
            (folder / "runs" / name).write_text(results, encoding="utf-8")
        self.engine = RemoteEngine(self.engine.index, self.engine.titles, loader, self._body.lexicon)

    def _open_store(self) -> Store:
        path = self.folder / "documents.db"
        new = not path.exists()
        store = RemoteStore(path, self._articles, self._loader)
        if new:
            for query, description in self._header["topics"]:
                store.add_topic(query, description)
        return store

    def _open_index(self, folder: Path, texts: Texts) -> Index:
        """Đoạn có sẵn, bỏ các bài đã xóa, cộng với tài liệu của người dùng; lập chỉ mục lại nhanh hơn là cất nó đi."""
        assert isinstance(self.store, RemoteStore)
        count, only_titles = self._articles.count, folder == self.titles_folder
        segment = self._titles if only_titles else self._body
        live = BitSet.from_sorted(np.arange(1, count + 1, dtype=np.int64), count + 1)
        index = Index(Snapshot((segment,), live, count, segment.n_tokens), fixed=1)
        for doc_id, title, text in self.store.removed():
            index.delete(doc_id, title if only_titles else indexed_text(title, text))
        index.add_many(texts(count))
        return index

    def _save_both(self) -> None:
        pass

    def record(self, total: float, index: float) -> float:
        """Người xem chờ cả lúc tải dữ liệu, nên tính từ khi yêu cầu bắt đầu."""
        self._loader.check()
        return super().record((perf_counter() - self._loader.began) * 1000, index)

    def timing_summary(self) -> dict[str, Any]:
        return super().timing_summary() | {"downloads": True}  # để giao diện nói rõ thời gian gồm những gì

    def index_sizes(self) -> dict[str, Any]:
        if self.engine.index.snapshot.version:  # đã thêm hoặc xóa: đếm từ khác nhau thì phải hỏi cả từ điển
            self._body.lexicon.fetch_all()
        return super().index_sizes() | self._header["files"]
