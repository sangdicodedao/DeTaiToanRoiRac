"""Ghi một kho đã lập chỉ mục ra các tệp tĩnh mà ``remote.py`` đọc dần trong trình duyệt.

base.npz        độ dài từng bài, mục lục của từ điển và của toàn văn: những gì phải có để mở kho
titles.idx      chỉ mục tên bài
dictionary.bin  từ điển cắt thành khối, xếp theo (dạng bỏ dấu, từ)
words/          danh sách nén của các từ, cùng thứ tự với từ điển
trees.npz       hai cây BK
patterns.npz    chỉ mục FM của từ điển, để tìm theo mẫu có dấu *
texts/          toàn văn, mỗi bài nén riêng
titles.npz      tên bài xếp theo vần, để gợi ý trong lúc gõ
hashes.bin      64 bit đầu của mã băm từng bài, để nhận ra tệp trùng nội dung
"""

from __future__ import annotations

import io
import json
import zlib
from itertools import pairwise
from operator import itemgetter
from pathlib import Path
from typing import Any

import numpy as np
from remote import ARTICLES_PER_FILE, PAGE, PAGES_PER_FILE, Lexicon

from visearch.core.fm_index import FMIndex
from visearch.core.fuzzy import Tree
from visearch.core.index import Snapshot
from visearch.core.resolver import FuzzyIndex
from visearch.core.segment import Segment, merge_segments
from visearch.core.textproc import strip_diacritics
from visearch.core.vbyte import encode_numbers
from visearch.service.library import Library
from visearch.service.store import Store

BLOCK = 512  # số từ ít nhất của một khối từ điển


def write(library: Library, folder: Path) -> None:
    """``library`` phải vừa được gộp thành một đoạn và có các bài mang số hiệu 1, 2, 3, ..."""
    for name in ("words", "texts"):
        (folder / name).mkdir(parents=True)
    store, engine = library.store, library.engine
    (body,), (titles,) = engine.index.snapshot.segments, engine.titles.snapshot.segments
    if store.ids() != list(range(1, body.n_docs + 1)) or body.base != 1:
        raise ValueError("số hiệu các bài phải liền nhau từ 1")

    body, _ = merge_segments(
        body, None, engine.index.snapshot.live.words, order=lambda term: (strip_diacritics(term), term)
    )
    per_file = PAGE * PAGES_PER_FILE
    for number, start in enumerate(range(0, body.words.size, per_file)):
        (folder / f"words/{number:03}.bin").write_bytes(body.words[start : start + per_file].tobytes())
    lexicon = _write_dictionary(body, folder / Lexicon.NAME)
    lengths = _write_texts(store, folder / "texts")
    _write_trees(engine.index.snapshot, folder / "trees.npz")
    _write_patterns(body, folder / "patterns.npz")

    titles.save(folder / "titles.idx")
    rows = sorted(store.iter_titles(), key=itemgetter(1))
    ids, names = np.array([row[0] for row in rows], dtype=np.int32), _bytes("\n".join(row[1] for row in rows))
    (folder / "titles.npz").write_bytes(_packed(ids=ids, titles=names))

    kept = [*(folder / "words").iterdir(), folder / Lexicon.NAME]
    header = {
        "n_docs": body.n_docs,
        "n_terms": body.n_terms,
        "n_tokens": body.n_tokens,
        "n_words": body.words.size,
        "sizes": body.sizes,
        "files": {
            "file_bytes": sum(path.stat().st_size for path in kept),
            "titles_file_bytes": (folder / "titles.idx").stat().st_size,
        },
        "added_at": store.get_many([1])[1]["added_at"],
        "topics": [(topic["query"], topic["description"]) for topic in store.topics()],
        "runs": {path.name: path.read_text(encoding="utf-8") for path in (library.folder / "runs").glob("*.json")},
    }
    base = _packed(
        header=_bytes(json.dumps(header, ensure_ascii=False)),
        doc_len=encode_numbers(body.doc_len),
        article_bytes=encode_numbers(np.array(lengths)),
        **lexicon,
    )
    (folder / "base.npz").write_bytes(base)


def _bytes(text: str) -> np.ndarray:
    return np.frombuffer(text.encode(), dtype=np.uint8)


def _packed(**arrays: Any) -> bytes:
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    return buffer.getvalue()


def _write_dictionary(body: Segment, path: Path) -> dict[str, np.ndarray]:
    """Ghi từ điển và trả về mục lục của nó."""
    bare = [strip_diacritics(term) for term in body.terms]
    cuts = [0]
    for i, (last, word) in enumerate(pairwise(bare), 1):
        if i - cuts[-1] >= BLOCK and word != last:  # các từ cùng dạng bỏ dấu phải nằm chung một khối
            cuts.append(i)
    cuts.append(len(bare))
    byte_at = [0]
    with open(path, "wb") as file:
        for low, high in pairwise(cuts):
            df, cf, pos_total = (column[low:high] for column in (body.df, body.cf, body.pos_total))
            text = "\n".join(body.terms[low:high]).encode()
            numbers = encode_numbers(np.concatenate([df, cf - df, pos_total])).tobytes()
            byte_at.append(byte_at[-1] + file.write(zlib.compress(len(text).to_bytes(4, "little") + text + numbers, 9)))
    return {
        "first": _bytes("\n".join(bare[cut] for cut in cuts[:-1])),
        "term_at": np.array(cuts, dtype=np.int64),
        "byte_at": np.array(byte_at, dtype=np.int64),
        "bit_at": body.offsets[cuts[:-1]],
    }


def _write_texts(store: Store, folder: Path) -> list[int]:
    """Ghi toàn văn, mã băm và trả về số byte của từng bài sau khi nén."""
    lengths: list[int] = []
    hashes: list[int] = []
    for number, start in enumerate(range(1, store.count() + 1, ARTICLES_PER_FILE)):
        rows = store.get_many(list(range(start, start + ARTICLES_PER_FILE)))
        packed = []
        for _, row in sorted(rows.items()):
            if "\n" in row["title"] + row["source"]:
                raise ValueError(f"tên hoặc nguồn của bài {row['id']} có dấu xuống dòng")
            packed.append(zlib.compress(f"{row['title']}\n{row['source']}\n{row['text']}".encode(), 9))
            hashes.append(int(row["sha256"][:16], 16))
        (folder / f"{number:03}.bin").write_bytes(b"".join(packed))
        lengths += map(len, packed)
    (folder.parent / "hashes.bin").write_bytes(np.array(hashes, dtype=np.uint64).tobytes())
    return lengths


def _write_trees(snapshot: Snapshot, path: Path) -> None:
    fuzzy = FuzzyIndex()
    fuzzy.sync(snapshot)
    path.write_bytes(_packed(**seeds(fuzzy.exact.nodes, "exact"), **seeds(fuzzy.folded.nodes, "folded")))


def _write_patterns(body: Segment, path: Path) -> None:
    """Từ điển của ``body`` đã xếp theo dạng bỏ dấu, nên từ đứng thứ mấy trong chỉ mục FM cũng mang số hiệu ấy."""
    index = FMIndex.of(map(strip_diacritics, body.terms))
    path.write_bytes(
        _packed(letters=index.letters, start=index.lists.start, low=index.lists.low, high=index.lists.high)
    )


def seeds(tree: Tree, name: str) -> dict[str, np.ndarray]:
    """Các từ, độ sâu và khoảng cách tới nút cha của từng nút: đủ để ``remote.plant`` dựng lại cây.

    Hai byte của độ sâu tách riêng thì nén được nhỏ hơn.
    """
    if tree.edge.max(initial=0) > 255:
        raise ValueError("khoảng cách tới nút cha không vừa một byte")
    depth, sibling = [0] * len(tree.words), tree.sibling.tolist()
    for node, below in enumerate(tree.child.tolist()):  # nút cha luôn đứng trước nút con
        while below >= 0:
            depth[below] = depth[node] + 1
            below = sibling[below]
    planes = np.array(depth, dtype="<u2").view(np.uint8).reshape(-1, 2).T
    words = _bytes("\n".join(tree.words))
    return {f"{name}_words": words, f"{name}_depth": planes, f"{name}_edge": tree.edge.astype(np.uint8)}
