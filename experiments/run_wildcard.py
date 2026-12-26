"""E15: tìm theo mẫu có dấu * bằng chỉ mục FM trên từ điển của 100 000 văn bản (phần mở rộng).

    python experiments/run_wildcard.py

* Chỉ mục dựng mất bao lâu, mỗi ký hiệu tốn bao nhiêu bit so với entropy và so với cận của Mệnh đề 8.2.
* Năm dạng mẫu, cắt ngẫu nhiên từ những từ có thật: đếm trên chỉ mục, rồi tìm và lọc, mất bao lâu so với quét hết từ
  điển, và hai cách có cho cùng một tập từ hay không. Bên quét là một automat hữu hạn viết thẳng từ định nghĩa, chạy
  bằng mã máy.
* Truy vấn trọn vẹn: một mẫu, mẫu kèm một từ khác, mẫu nằm trong cụm từ. Thời gian đo trên cả kho; tập kết quả đối
  chiếu với vét cạn trên những văn bản rút ngẫu nhiên, đọc lại từ văn bản gốc chứ không qua chỉ mục.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from contextlib import suppress
from functools import partial
from time import perf_counter
from typing import Any

import numpy as np
from common import CORPUS, SEED, open_engine, quiet, save, summary
from numba import njit

from visearch.core.engine import SearchEngine, compile_kernels
from visearch.core.fm_index import ANY, FMIndex, TooBroad
from visearch.core.query import QueryError
from visearch.core.textproc import strip_diacritics, tokenize
from visearch.service.store import Store, indexed_text

PATTERNS = 300  # số mẫu của mỗi dạng
QUERIES = 200  # số truy vấn của mỗi loại
CHECKED = 10_000  # số văn bản đem đối chiếu
REPEAT = 3


def cuts(word: str, count: int, rng: random.Random) -> list[int]:
    return sorted(rng.sample(range(1, len(word)), count))


def middle(word: str, rng: random.Random) -> str:
    first = rng.randint(1, len(word) - 3)
    return f"*{word[first : rng.randint(first + 2, len(word) - 1)]}*"


def three_pieces(word: str, rng: random.Random) -> str:
    a, b, c, d = cuts(word, 4, rng)
    return f"{word[:a]}*{word[b:c]}*{word[d:]}"


def two_pieces(word: str, rng: random.Random) -> str:
    a, b = cuts(word, 2, rng)
    return f"{word[:a]}*{word[b:]}"


SHAPES: dict[str, Callable[[str, random.Random], str]] = {
    "đầu*": lambda word, rng: word[: rng.randint(2, len(word) - 1)] + "*",
    "*đuôi": lambda word, rng: "*" + word[rng.randint(1, len(word) - 2) :],
    "đầu*đuôi": two_pieces,
    "*giữa*": middle,
    "đầu*giữa*đuôi": three_pieces,
}


@njit
def _scan(codes, starts, masks, loops, accept, out):
    """Số thứ tự các từ mà automat của mẫu chấp nhận.

    Automat đứng ở trạng thái i khi đã khớp i chữ của mẫu; tập trạng thái là một số 64 bit. Đọc chữ x thì từ i sang
    i + 1 nếu chữ thứ i + 1 của mẫu là x, và được ở lại i nếu ngay sau chữ thứ i của mẫu là dấu *.
    """
    found = 0
    for k in range(starts.size - 1):
        states = np.uint64(1)
        for i in range(starts[k], starts[k + 1]):
            states = ((states & masks[codes[i]]) << np.uint64(1)) | (states & loops)
            if states == 0:
                break
        if states & accept:
            out[found] = k
            found += 1
    return found


class Dictionary:
    """Các từ viết liền nhau dưới dạng mã chữ, để quét hết bằng ``_scan``."""

    def __init__(self, words: list[str]) -> None:
        self.codes = np.frombuffer("".join(words).encode("utf-32-le"), dtype=np.int32)
        self.starts = np.concatenate([[0], np.cumsum([len(word) for word in words])])
        self.masks = np.zeros(int(self.codes.max()) + 1, dtype=np.uint64)
        self.out = np.empty(len(words), dtype=np.int64)

    def scan(self, pattern: str) -> np.ndarray:
        letters = pattern.replace(ANY, "")
        loops, at = 0, 0
        for symbol in pattern:
            if symbol == ANY:
                loops |= 1 << at
            else:
                at += 1
        known = [ord(letter) for letter in letters if ord(letter) < self.masks.size]
        for i, letter in enumerate(letters):
            if ord(letter) < self.masks.size:
                self.masks[ord(letter)] |= np.uint64(1 << i)
        size = _scan(
            self.codes, self.starts, self.masks, np.uint64(loops), np.uint64(1 << len(letters)), self.out
        )  # fmt: skip
        self.masks[known] = 0
        return self.out[:size]


def timed(work: Callable[[], Any]) -> tuple[float, Any]:
    """Trung vị của vài lần chạy, mili giây, và kết quả."""
    times = []
    for _ in range(REPEAT):
        started = perf_counter()
        result = work()
        times.append((perf_counter() - started) * 1000)
    return float(np.median(times)), result


def build(terms: list[str]) -> dict[str, Any]:
    bare = sorted(map(strip_diacritics, terms))
    seconds, index = timed(lambda: FMIndex.of(bare))
    lists, n = index.lists, index.n_rows
    size = np.diff(lists.start)
    entropy = float(size @ np.log2(n / size)) / n
    bits = int(lists.width @ size) + n - 1 + int(sum((n - 1 >> lists.width) + 1))
    tables = index.letters.nbytes + sum(part.nbytes for part in (lists.start, lists.width, lists.zeros, lists.shift))
    report = {
        "words": index.n_words,
        "symbols": n,
        "letters": int(index.letters.size),
        "longest_word": max(map(len, bare)),
        "seconds": round(seconds / 1000, 2),
        "entropy": round(entropy, 3),
        "bits_per_symbol": round(bits / n, 3),
        "directory_bits_per_symbol": round(lists.directory.nbytes * 8 / n, 3),
        "table_bits_per_symbol": round(tables * 8 / n, 3),
        "bytes": {
            "index": lists.low.nbytes + lists.high.nbytes + lists.directory.nbytes + tables,
            "dictionary": sum(len(word.encode()) + 1 for word in bare),
            "suffix_array": 4 * n,
        },
    }
    assert bits / n <= entropy + 3 + index.letters.size / n, "vượt cận của Mệnh đề 8.2"
    print(f"Chỉ mục: {report}", flush=True)
    return report


def lookups(engine: SearchEngine, rng: random.Random) -> dict[str, Any]:
    """Năm dạng mẫu: chỉ mục FM so với quét hết từ điển."""
    (segment,) = engine.index.snapshot.segments
    terms = segment.terms
    plain = {False: Dictionary(terms), True: Dictionary([strip_diacritics(term) for term in terms])}
    source = [term for term, df in zip(terms, segment.df.tolist(), strict=True) if df >= 5 and len(term) >= 5]
    fm, _ = segment.patterns

    def count(pattern: str) -> None:
        with suppress(TooBroad):  # đếm xong thấy nhiều hơn trần thì dừng, chưa liệt kê từ nào
            fm.candidates(pattern, most=-1)

    report: dict[str, Any] = {"source_words": len(source)}
    for shape, cut in SHAPES.items():
        rows: list[tuple[float, float, float, int]] = []
        rejected = 0
        for number in range(PATTERNS):
            pattern = cut(rng.choice(source), rng)
            if unaccented := number % 2 == 0:
                pattern = strip_diacritics(pattern)
            on_scan, kept = timed(partial(plain[unaccented].scan, pattern))
            expected = {terms[tid] for tid in kept.tolist()}
            try:
                on_index, found = timed(partial(segment.matching, pattern, unaccented))
            except TooBroad:
                rejected += 1
                continue
            assert len(found) == len(expected) and set(found) == expected, f"sai ở mẫu {pattern}"
            counting, _ = timed(partial(count, strip_diacritics(pattern)))
            rows.append((counting, on_index, on_scan, len(found)))
        counting, on_index, on_scan, matched = np.array(rows).T
        report[shape] = {
            "patterns": PATTERNS,
            "rejected": rejected,
            "equal": len(rows),
            "count_ms": summary(counting),
            "index_ms": summary(on_index),
            "scan_ms": summary(on_scan),
            "speedup": summary(on_scan / on_index),
            "matches": summary(matched),
        }
        row = report[shape]
        print(f"  {shape:14} đếm {row['count_ms']['median']:.3f} ms, tìm {row['index_ms']['median']:.3f} ms, "
              f"quét hết {row['scan_ms']['median']:.1f} ms; {row['matches']['median']:.0f} từ khớp; "
              f"trùng cả {len(rows)} mẫu, từ chối {rejected}", flush=True)  # fmt: skip
    return report


Query = list[list[str]]  # các cụm phải cùng có mặt; mỗi cụm là các từ hoặc mẫu đứng liền nhau


def make_queries(documents: list[list[str]], rng: random.Random) -> dict[str, list[Query]]:
    def passage(size: int) -> list[str]:
        """Vài âm tiết liền nhau có thật, một âm tiết chỉ gõ mấy chữ đầu rồi tới dấu *."""
        while True:
            tokens = rng.choice(documents)
            start, place = rng.randrange(len(tokens) - size), rng.randrange(size)
            words = tokens[start : start + size]
            if len(words[place]) >= 3 and words[place].isalpha():
                words[place] = words[place][: rng.randint(1, len(words[place]) - 1)] + ANY
                return words

    def word() -> list[str]:
        return [rng.choice(rng.choice(documents))]

    made = {
        "một mẫu": [[passage(1)] for _ in range(QUERIES)],
        "mẫu và một từ": [[passage(1), word()] for _ in range(QUERIES)],
        "mẫu trong cụm từ": [[passage(3)] for _ in range(QUERIES)],
    }
    return {
        kind: [
            query if number % 2 else [[strip_diacritics(word) for word in words] for words in query]
            for number, query in enumerate(queries)
        ]
        for kind, queries in made.items()
    }


class Texts:
    """Các văn bản đem đối chiếu, nối thành một dãy số hiệu từ; hai văn bản cách nhau một ô không khớp với từ nào."""

    def __init__(self, documents: dict[int, list[str]]) -> None:
        self.ids = np.array(list(documents))
        numbers: dict[str, int] = {}
        flat: list[int] = []
        starts = []
        for tokens in documents.values():
            starts.append(len(flat))
            flat += [numbers.setdefault(token, len(numbers)) for token in tokens]
            flat.append(-1)
        self.tokens, self.starts = np.array(flat), np.array(starts)
        self.dictionaries = {False: Dictionary(list(numbers)), True: Dictionary(list(map(strip_diacritics, numbers)))}

    def holding(self, query: Query) -> list[int]:
        """Các văn bản có đủ mọi cụm, theo đúng định nghĩa."""
        bare = all(strip_diacritics(word) == word for words in query for word in words)
        held = np.ones(self.ids.size, dtype=bool)
        for words in query:
            at = np.ones(self.tokens.size, dtype=bool)
            for j, word in enumerate(words):
                allowed = np.zeros(self.dictionaries[bare].out.size + 1, dtype=bool)  # ô cuối dành cho số hiệu -1
                allowed[self.dictionaries[bare].scan(word)] = True
                here = allowed[self.tokens]
                at[: at.size - j] &= here[j:]
                at[at.size - j :] = False
            held &= np.add.reduceat(at, self.starts) > 0
        return self.ids[held].tolist()


def whole_queries(engine: SearchEngine, store: Store, rng: random.Random) -> dict[str, Any]:
    ids = store.ids()
    rows = store.get_many(rng.sample(ids, CHECKED))
    texts = {doc: tokenize(indexed_text(rows[doc]["title"], rows[doc]["text"])) for doc in sorted(rows)}
    raw = Texts(texts)
    chosen = np.zeros(ids[-1] + 1, dtype=bool)
    chosen[raw.ids] = True
    report: dict[str, Any] = {"documents_checked": CHECKED, "tokens_checked": raw.tokens.size - CHECKED}
    for kind, queries in make_queries([tokens for tokens in texts.values() if len(tokens) > 3], rng).items():
        times, sizes, words = [], [], []
        rejected = 0
        for query in queries:
            text = " AND ".join(f'"{" ".join(words)}"' for words in query)

            def ask(text: str = text) -> Any:
                engine.forget()
                return engine.boolean(text, 10)

            try:
                with quiet():
                    spent, result = timed(ask)
            except QueryError:
                rejected += 1
                continue
            found = engine.match(text)
            assert found[chosen[found]].tolist() == raw.holding(query), f"sai ở truy vấn {text}"
            times.append(spent)
            sizes.append(result.total)
            words.append(sum(group["count"] for group in engine.expansions(result)))
        report[kind] = {
            "queries": len(queries),
            "rejected": rejected,
            "equal": len(times),
            "ms": summary(times),
            "documents": summary(sizes),
            "words": summary(words),
        }
        row = report[kind]
        print(f"  {kind:17} trung vị {row['ms']['median']:.1f} ms, p95 {row['ms']['p95']:.0f} ms, "
              f"{row['words']['median']:.0f} từ khớp, {row['documents']['median']:.0f} tài liệu; "
              f"trùng vét cạn cả {len(times)} truy vấn, từ chối {rejected}", flush=True)  # fmt: skip
    return report


def main() -> None:
    rng = random.Random(SEED)
    compile_kernels()
    engine = open_engine()
    for index in (engine.index, engine.titles):
        for part in index.snapshot.segments:
            part.warm_up()
    store = Store(CORPUS / "documents.db")
    (segment,) = engine.index.snapshot.segments
    size = build(segment.terms)
    patterns = lookups(engine, rng)
    queries = whole_queries(engine, store, rng)
    store.close()
    save("wildcard", {"index": size, "patterns": patterns, "queries": queries})


if __name__ == "__main__":
    main()
