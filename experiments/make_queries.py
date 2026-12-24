"""Sinh các bộ truy vấn cố định cho N2 và N3, dùng chung cho ViSearch và Lucene.

    python experiments/make_queries.py

ranked.json   1 000 truy vấn xếp hạng: một nửa là tên bài viết, một nửa là đoạn 2 đến 6 âm tiết liền
              nhau trong thân bài. Cả hai đều là chữ thật, nên phân bố từ phổ biến và từ hiếm cũng thật.
boolean.json  2 000 truy vấn Boole ngẫu nhiên, 2 đến 6 lá, khoảng 30% gõ hoàn toàn không dấu và một số
              lẫn từ có dấu với từ không dấu. Mỗi truy vấn lưu cả chuỗi đưa cho ViSearch lẫn cây dạng
              danh sách lồng nhau, để bên vét cạn không phải dùng bộ phân tích của lõi.
typos.json    1 000 từ gõ sai, tạo bằng cách sửa ngẫu nhiên một hoặc hai chữ của từ có thật.

Hạt giống cố định và kết quả được lưu trong kho mã, nên mọi lần đo dùng đúng một bộ truy vấn.
"""

from __future__ import annotations

import json
import random
from typing import Any

from common import CORPUS, QUERIES, SEED

from visearch.core.textproc import strip_diacritics, tokenize
from visearch.service.store import Store

VOWELS = "aăâeêioôơuưy"
CONSONANTS = "bcdđghklmnpqrstvx"


def sample_documents(store: Store, rng: random.Random, count: int) -> list[tuple[str, list[str]]]:
    """(tên bài, các âm tiết của thân bài) của ``count`` tài liệu ngẫu nhiên."""
    ids = rng.sample(store.ids(), count)
    rows = store.get_many(ids)
    return [(rows[i]["title"], tokenize(rows[i]["text"])) for i in ids]


def ranked_queries(documents: list[tuple[str, list[str]]], rng: random.Random, half: int) -> list[dict[str, Any]]:
    titles: list[list[str]] = []
    passages: list[list[str]] = []
    for title, tokens in documents:
        words = list(dict.fromkeys(tokenize(title)))
        if len(titles) < half and 1 <= len(words) <= 8:
            titles.append(words)
        elif len(passages) < half and len(tokens) > 20:
            length = rng.randint(2, 6)
            start = rng.randrange(len(tokens) - length)
            passages.append(list(dict.fromkeys(tokens[start : start + length])))
    chosen = [("tên bài", words) for words in titles] + [("đoạn trích", words) for words in passages]
    assert len(chosen) == 2 * half
    return [{"id": i, "kind": kind, "terms": words} for i, (kind, words) in enumerate(chosen, 1)]


def boolean_queries(documents: list[tuple[str, list[str]]], rng: random.Random, count: int) -> list[dict[str, Any]]:
    def leaf(bare: float) -> list[Any]:
        """Một từ hay cụm từ có thật; bị gõ không dấu với xác suất ``bare``."""
        tokens: list[str] = []
        while len(tokens) < 10:
            _, tokens = rng.choice(documents)
        kind = rng.random()
        if kind < 0.25:  # cụm từ có thật
            length = rng.choice((2, 2, 3))
            start = rng.randrange(len(tokens) - length)
            words = tokens[start : start + length]
        else:
            words = [rng.choice(tokens)]
        if rng.random() < bare:
            words = [strip_diacritics(word) for word in words]
        return ["leaf", *words]

    def tree(leaves: int, bare: float) -> list[Any]:
        if leaves == 1:
            node = leaf(bare)
        else:
            operator = rng.choice(("and", "and", "or"))
            parts = rng.randint(2, min(3, leaves))
            sizes = [1] * parts
            for _ in range(leaves - parts):
                sizes[rng.randrange(parts)] += 1
            node = [operator, *(tree(size, bare) for size in sizes)]
        return ["not", node] if rng.random() < 0.2 else node

    trees = [tree(rng.randint(2, 6), 1.0 if rng.random() < 0.3 else 0.1) for _ in range(count)]
    return [{"id": i, "text": write(node), "tree": node} for i, node in enumerate(trees, 1)]


def write(node: list[Any]) -> str:
    """Viết cây thành truy vấn; mọi phép hai ngôi đều có ngoặc nên không phụ thuộc độ ưu tiên."""
    operator, *children = node
    if operator == "leaf":
        return f'"{" ".join(children)}"'
    if operator == "not":
        return f"NOT ({write(children[0])})"
    return f" {operator.upper()} ".join(f"({write(child)})" for child in children)


def typo(word: str, edits: int, rng: random.Random) -> str:
    letters = list(word)
    for _ in range(edits):
        i = rng.randrange(len(letters) + 1)
        letter = rng.choice(VOWELS + CONSONANTS)
        action = rng.choice(("chèn", "xóa", "thay"))
        if action == "chèn" or i == len(letters):
            letters.insert(i, letter)
        elif action == "xóa" and len(letters) > 1:
            del letters[i]
        else:
            letters[i] = letter
    return "".join(letters)


def typos(documents: list[tuple[str, list[str]]], rng: random.Random, count: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    while len(rows) < count:
        word = rng.choice(rng.choice(documents)[1] or [""])
        if len(word) >= 3 and word.isalpha():
            edits = rng.choice((1, 2))
            rows.append({"word": word, "edits": edits, "typed": typo(word, edits, rng)})
    return rows


def main() -> None:
    rng = random.Random(SEED)
    store = Store(CORPUS / "documents.db")
    documents = sample_documents(store, rng, 3000)
    store.close()
    QUERIES.mkdir(parents=True, exist_ok=True)
    for name, rows in {
        "ranked": ranked_queries(documents, rng, 500),
        "boolean": boolean_queries(documents, rng, 2000),
        "typos": typos(documents, rng, 1000),
    }.items():
        lines = ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
        (QUERIES / f"{name}.json").write_text(f"[\n{lines}\n]\n", encoding="utf-8")
        print(f"{name}: {len(rows)} truy vấn")


if __name__ == "__main__":
    main()
