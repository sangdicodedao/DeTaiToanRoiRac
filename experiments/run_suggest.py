"""E12: câu gợi ý "Có phải bạn muốn tìm" sửa đúng bao nhiêu lỗi gõ và sửa oan bao nhiêu câu gõ đúng.

Câu hỏi là các cụm 2 đến 4 âm tiết liền nhau lấy từ nửa sau của kho Wikipedia; kho để tìm lấy từ nửa đầu, nên câu
hỏi không nằm sẵn trong kho. Kho nhỏ là trường hợp khó: phần lớn từ đúng chưa từng xuất hiện, dễ bị tưởng là gõ
sai. Mỗi lỗi được gieo ngẫu nhiên vào đúng một âm tiết, riêng lỗi quên bật bộ gõ thì cả câu bị gõ thành phím Telex.
Hai loại cuối là câu sai hai chỗ.

    python experiments/run_suggest.py                 # các kho cỡ 9 (tài liệu mẫu), 20, 200, 2000 bài và cả kho
"""

from __future__ import annotations

import argparse
import random
import unicodedata
from collections.abc import Callable
from time import perf_counter
from typing import Any

import common

from visearch.core.engine import SearchEngine
from visearch.core.textproc import TONE_MARKS, canonical, has_tone, is_syllable, strip_diacritics, tokenize
from visearch.service import loaders
from visearch.service.app import SAMPLES
from visearch.service.store import Store, indexed_text

LETTERS = "abcdeghiklmnoprstuvy"
TELEX = {"ă": "aw", "â": "aa", "ê": "ee", "ô": "oo", "ơ": "ow", "ư": "uw", "đ": "dd"}
Words = list[str]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sizes", type=int, nargs="*", default=[20, 200, 2000], help="cỡ các kho lấy từ Wikipedia")
    parser.add_argument("--phrases", type=int, default=600, help="số câu hỏi gõ đúng")
    parser.add_argument("--skip-full", action="store_true", help="bỏ qua kho đầy đủ")
    args = parser.parse_args()

    store = Store(common.CORPUS / "documents.db")
    last = store.last_id()
    rng = random.Random(common.SEED)
    native, foreign = draw_queries(store, range(last // 2, last + 1), args.phrases, args.phrases // 2, rng)
    typed = {name: with_typos(native[i :: len(TYPOS)], make, rng) for i, (name, make) in enumerate(TYPOS.items())}
    apart = random.Random(common.SEED)  # hạt giống riêng, để câu sai hai chỗ không làm đổi các mẫu khác
    typed |= {name: with_typos(native[:300], make, apart) for name, make in TWO_SLIPS.items()}
    print(f"{len(native)} câu tiếng Việt, {len(foreign)} câu có chữ nước ngoài")

    report = {"samples": measure(small_engine(sample_documents()), native, foreign, typed)}
    for size in args.sizes:
        ids = sorted(rng.sample(range(1, last // 2), size))
        rows = [(doc, row["title"], row["text"]) for doc, row in store.get_many(ids).items()]
        report[str(size)] = measure(small_engine(rows), native, foreign, typed)
    if not args.skip_full:
        report["full"] = measure(common.open_engine(), native, foreign, typed)
    common.save("suggest", {"phrases": len(native), "foreign": len(foreign), "collections": report})


# ---- câu hỏi và lỗi gõ -------------------------------------------------------------------


def draw_queries(
    store: Store, ids: range, n_native: int, n_foreign: int, rng: random.Random
) -> tuple[list[Words], list[Words]]:
    """Câu chỉ gồm âm tiết tiếng Việt (ít nhất một âm tiết có dấu) và câu có đúng một chữ nước ngoài."""
    native: list[Words] = []
    foreign: list[Words] = []
    while len(native) < n_native or len(foreign) < n_foreign:
        row = store.get(rng.choice(ids))
        words = tokenize(row["text"]) if row else []
        for _ in range(8 if len(words) > 100 else 0):
            start = rng.randrange(len(words) - 4)
            phrase = words[start : start + rng.randint(2, 4)]
            if any(len(word) < 2 or not word.isalpha() for word in phrase):
                continue
            strange = [word for word in phrase if not is_syllable(word)]
            if not strange and any(strip_diacritics(word) != word for word in phrase) and len(native) < n_native:
                native.append(phrase)
                break
            if len(strange) == 1 and strange[0].isascii() and len(foreign) < n_foreign:
                foreign.append(phrase)
                break
    return native, foreign


def wrong_tone(word: str, rng: random.Random) -> str:
    parts = unicodedata.normalize("NFD", word)
    marks = [char for char in parts if char in TONE_MARKS]
    if not marks:
        return word
    return parts.replace(marks[0], rng.choice(["", *TONE_MARKS]))


def missing_letter(word: str, rng: random.Random) -> str:
    at = rng.randrange(len(word))
    return word[:at] + word[at + 1 :] if len(word) > 2 else word


def extra_letter(word: str, rng: random.Random) -> str:
    at = rng.randrange(len(word))
    return word[: at + 1] + rng.choice(word[at] + LETTERS) + word[at + 1 :]


def wrong_letter(word: str, rng: random.Random) -> str:
    at = rng.randrange(len(word))
    return word[:at] + rng.choice(LETTERS) + word[at + 1 :]


def swapped_letters(word: str, rng: random.Random) -> str:
    if len(word) < 2:
        return word
    at = rng.randrange(len(word) - 1)
    return word[:at] + word[at + 1] + word[at] + word[at + 2 :]


def bare_and_wrong(word: str, rng: random.Random) -> str:
    """Mất hết dấu rồi nhầm thêm một chữ: "dịch" thành "dicj"."""
    bare = strip_diacritics(word)
    return wrong_letter(bare, rng) if bare != word else word


def telex(word: str) -> str:
    """Chuỗi phím Telex của một âm tiết, dấu thanh gõ sau cùng."""
    keys = tone = ""
    for char in unicodedata.normalize("NFD", word):
        if char in TONE_MARKS:
            tone = "fsxrj"[TONE_MARKS.index(char)]
        else:
            keys += char
    letters = unicodedata.normalize("NFC", keys)
    return "".join(TELEX.get(char, char) for char in letters).replace("uwow", "uow") + tone


def one_slip(change: Callable[[str, random.Random], str]) -> Callable[[Words, random.Random], Words | None]:
    """Gieo một lỗi vào một âm tiết ngẫu nhiên; None nếu thử mãi mà câu không đổi."""

    def make(phrase: Words, rng: random.Random) -> Words | None:
        for _ in range(100):
            at = rng.randrange(len(phrase))
            changed = canonical(unicodedata.normalize("NFC", change(phrase[at], rng)))
            if changed != phrase[at] and tokenize(changed) == [changed]:
                return [*phrase[:at], changed, *phrase[at + 1 :]]
        return None

    return make


def telex_missing_tone(phrase: Words, rng: random.Random) -> Words | None:
    """Quên bật bộ gõ, và một âm tiết còn sót phím dấu thanh: "truowng ddaij hocj"."""
    toned = [i for i, word in enumerate(phrase) if has_tone(word)]
    if not toned:
        return None
    at = rng.choice(toned)
    keys = [telex(word) for word in phrase]
    keys[at] = keys[at][:-1]
    return keys if keys != [strip_diacritics(word) for word in phrase] else None  # không còn phím dấu nào


TYPOS: dict[str, Callable[[Words, random.Random], Words | None]] = {
    "sai dấu thanh": one_slip(wrong_tone),
    "thiếu một chữ": one_slip(missing_letter),
    "thừa một chữ": one_slip(extra_letter),
    "nhầm một chữ": one_slip(wrong_letter),
    "đảo hai chữ": one_slip(swapped_letters),
    "quên bật bộ gõ": lambda phrase, _: [telex(word) for word in phrase],
}
TWO_SLIPS: dict[str, Callable[[Words, random.Random], Words | None]] = {
    "mất dấu và nhầm một chữ": one_slip(bare_and_wrong),
    "quên bật bộ gõ và sót một dấu thanh": telex_missing_tone,
}


def with_typos(
    phrases: list[Words], make: Callable[[Words, random.Random], Words | None], rng: random.Random
) -> list[tuple[str, str]]:
    """Các cặp (câu đúng, câu gõ sai)."""
    pairs = [(phrase, make(phrase, rng)) for phrase in phrases]
    return [(" ".join(phrase), " ".join(wrong)) for phrase, wrong in pairs if wrong and wrong != phrase]


# ---- đo ----------------------------------------------------------------------------------


def sample_documents() -> list[tuple[int, str, str]]:
    paths = sorted(path for path in SAMPLES.iterdir() if path.suffix in loaders.READERS)
    loaded = [loaders.load(path.name, path.read_bytes()) for path in paths]
    return [(i, path.stem, text.text) for i, (path, text) in enumerate(zip(paths, loaded, strict=True))]


def small_engine(rows: list[tuple[int, str, str]]) -> SearchEngine:
    engine = SearchEngine()
    engine.index.add_many((doc, indexed_text(title, text)) for doc, title, text in rows)
    engine.titles.add_many((doc, title) for doc, title, _ in rows)
    return engine


def measure(
    engine: SearchEngine, native: list[Words], foreign: list[Words], typed: dict[str, list[tuple[str, str]]]
) -> dict[str, Any]:
    engine.warm_up()
    engine.suggest("khởi động")
    times: list[float] = []

    def suggest(text: str) -> str | None:
        started = perf_counter()
        answer = engine.suggest(text)
        times.append((perf_counter() - started) * 1000)
        return answer

    def disturbed(phrases: list[Words]) -> float:
        return sum(suggest(" ".join(phrase)) is not None for phrase in phrases) / len(phrases)

    snapshot = engine.index.snapshot
    unknown = [[word] for phrase in native for word in phrase if not snapshot.df(word)][:300]
    result: dict[str, Any] = {
        "n_docs": snapshot.n_docs,
        "n_terms": snapshot.n_terms,
        "wrongly_corrected": {"native": disturbed(native), "foreign": disturbed(foreign)},
        "typos": {},
    }
    if len(unknown) >= 20:
        result["wrongly_corrected"]["one_unknown_word"] = disturbed(unknown)
    for name, pairs in typed.items():
        answers = [(right, suggest(wrong)) for right, wrong in pairs]
        result["typos"][name] = {
            "n": len(pairs),
            "right": sum(right == answer for right, answer in answers) / len(pairs),
            "other": sum(answer is not None and right != answer for right, answer in answers) / len(pairs),
        }
    result["ms"] = common.summary(times)
    rates = result["wrongly_corrected"]
    print(f"{snapshot.n_docs} bài: sửa oan " + ", ".join(f"{name} {rate:.1%}" for name, rate in rates.items()))
    for name, row in result["typos"].items():
        print(f"    {name}: đúng {row['right']:.0%}, thành câu khác {row['other']:.0%} (n={row['n']})")
    print(f"    {result['ms']['median']:.2f} ms trung vị, p95 {result['ms']['p95']:.2f} ms", flush=True)
    return result


if __name__ == "__main__":
    main()
