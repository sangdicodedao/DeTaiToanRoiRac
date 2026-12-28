"""Tài liệu phải khớp với mã: đoạn mã trích trong docs/giai-thich-ma.md có thật trong mã nguồn, ví dụ tính
tay của báo cáo (chương 3) cho đúng những số mà chương trình tính ra, hướng dẫn gán nhãn đếm đúng số tài liệu, và
báo cáo tự đổi lời khi đã có nhãn."""

from __future__ import annotations

import importlib
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pytest

from visearch.core.bitset import BitSet
from visearch.core.engine import Options, SearchEngine
from visearch.core.fm_index import FMIndex
from visearch.core.optimizer import Plan
from visearch.core.query import Diff, Or, Phrase, Term
from visearch.core.ranking import idf
from visearch.service import evaluation

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "docs" / "giai-thich-ma.md").read_text(encoding="utf-8")
# Mỗi đoạn mã mở đầu bằng một dòng "# tên_tệp.py" hoặc "-- TênTệp.lean"; dòng "..." là chỗ đã lược.
QUOTES = re.findall(r"```(?:python\n#|lean\n--) (\w+\.\w+)\n(.*?)```", GUIDE, re.DOTALL)
SOURCES = {".py": ROOT / "visearch" / "core", ".lean": ROOT / "lean" / "ViSearch"}
EXAMPLE = (ROOT / "docs" / "bao-cao" / "3-mo-hinh.typ").read_text(encoding="utf-8").split("<vi-du-tay>")[1]
TEXTS = ("nội quy thư viện", "thư viện mở cửa", "quy trình mượn sách thư viện", "viện phí")


@pytest.mark.parametrize(("name", "code"), QUOTES, ids=[f"{name}-{i}" for i, (name, _) in enumerate(QUOTES)])
def test_quoted_code_is_in_the_source(name: str, code: str) -> None:
    source = (SOURCES[Path(name).suffix] / name).read_text(encoding="utf-8")
    at = 0
    for part in re.split(r"^ *\.\.\.\n", code, flags=re.MULTILINE):
        at = source.find(part, at)
        assert at >= 0, f"{name} không còn đoạn:\n{part}"


def test_every_code_block_names_its_file() -> None:
    assert GUIDE.count("```python") + GUIDE.count("```lean") == len(QUOTES) > 20


def test_every_core_file_is_explained() -> None:
    files = {path.name for suffix, folder in SOURCES.items() for path in folder.glob(f"*{suffix}")}
    files -= {"__init__.py", "Audit.lean"}
    assert {name for name in files if f"`{name}`" not in GUIDE} == set()


@pytest.fixture(scope="module")
def example() -> SearchEngine:
    """Kho bốn tài liệu của ví dụ tính tay."""
    engine = SearchEngine()
    engine.index.add_many(enumerate(TEXTS))
    return engine


def test_the_worked_example_uses_these_documents(example: SearchEngine) -> None:
    assert all(f'$d_{i}$ = "{text}"' in EXAMPLE for i, text in enumerate(TEXTS))
    snapshot = example.index.snapshot
    assert (snapshot.n_docs, snapshot.avgdl) == (4, 4)


@pytest.mark.parametrize(
    ("word", "docs", "bits"),
    [("thư", [0, 1, 2], "1110"), ("viện", [0, 1, 2, 3], "1111"), ("quy", [0, 2], "1010"), ("phí", [3], "0001")],
)
def test_worked_example_index(example: SearchEngine, word: str, docs: list[int], bits: str) -> None:
    found = example.index.snapshot.docs(word)
    assert found.tolist() == docs
    held = BitSet.from_sorted(found, 4)
    assert "".join("01"[d in held] for d in range(4)) == bits
    assert f'I("{word}") = {{{", ".join(map(str, docs))}}}' in EXAMPLE
    assert bits in EXAMPLE


@pytest.mark.parametrize(
    ("query", "plan", "docs"),
    [
        ("viện AND NOT quy", Plan(Diff(Term("viện"), Term("quy")), False), [1, 3]),
        ("NOT quy AND NOT phí", Plan(Or((Term("quy"), Term("phí"))), True), [1]),
    ],
)
def test_worked_example_boolean(example: SearchEngine, query: str, plan: Plan, docs: list[int]) -> None:
    result = example.search(query, options=Options(titles=False))
    assert result.plan == plan
    assert sorted(result.docs) == docs
    assert f"`{query}`" in EXAMPLE


def test_worked_example_phrase(example: SearchEngine) -> None:
    [segment] = example.index.snapshot.segments
    everything = np.arange(4, dtype=np.int32)
    first, second = (segment.addresses([segment.vocab[word]], everything) for word in ("thư", "viện"))
    for found, expected in (
        (segment.token_start[:4], [0, 5, 10, 17]),
        (first, [2, 5, 14]),
        (second, [3, 6, 15, 17]),
        (second - 1, [2, 5, 14, 16]),
    ):
        assert found.tolist() == expected
        assert ", ".join(map(str, expected)) in EXAMPLE
    result = example.search('"thư viện"', options=Options(titles=False))
    [phrase] = result.leaves
    assert isinstance(phrase, Phrase)
    [(docs, positions)] = result.resolver.places(phrase, everything)
    assert (docs.tolist(), positions.tolist()) == ([0, 1, 2], [2, 0, 4])
    assert "vị trí 2 của $d_0$, vị trí 0 của $d_1$ và vị trí 4 của $d_2$" in EXAMPLE


def test_worked_example_ranking(example: SearchEngine) -> None:
    result = example.search("thư quy", options=Options(titles=False))
    assert result.docs == [0, 2, 1]
    weight = result.scores[1] / result.scores[0]  # d0 dài đúng bằng trung bình nên hệ số tần suất của nó là 1
    numbers = [idf("bm25", 4, 3), idf("bm25", 4, 2), *result.scores, weight]
    shown = [f"{number:.4f}".replace(".", ",") for number in numbers]
    assert shown == ["0,3567", "0,6931", "1,0498", "0,8716", "0,3567", "0,8302"]
    assert round(2.2 / weight - 1, 4) == 1.65
    assert all(number in EXAMPLE for number in shown)


def test_worked_example_typos(example: SearchEngine) -> None:
    fuzzy = example.search("viên", options=Options(delta=1, titles=False))
    assert [(v.text, v.distance) for v in fuzzy.resolver.variants(Term("viên"))] == [("viện", 0.5)]
    bare = example.search("thu vien", options=Options(titles=False))
    assert [[v.text for v in bare.resolver.variants(Term(word))] for word in ("thu", "vien")] == [["thư"], ["viện"]]
    full = example.search("thư viện", options=Options(titles=False))
    assert (bare.docs, bare.scores) == (full.docs, full.scores)


def test_worked_example_patterns() -> None:
    """Bảng hậu tố và các phép tìm lùi trong phần 13 của giai-thich-ma.md."""
    words = ["an", "ba", "ban", "lan"]
    text = f"${'$'.join(words)}$#"
    order = {"$": "\0", "#": "\uffff"}
    rows = sorted(range(len(text)), key=lambda i: [order.get(c, c) for c in text[i:]])
    table = re.findall(r"\| (\d+) \| `([^`]*#)` \| ?([^|\s]?)", GUIDE)
    shown = {int(row): (suffix, before) for row, suffix, before in table}
    assert shown == {row: (text[i:], text[i - 1] if i else "") for row, i in enumerate(rows)}

    index = FMIndex.of(words)
    values = [index._rows(piece, 1, 5) for piece in ("n", "an")]
    assert values == [(12, 15), (6, 9)]
    assert index._rows("\0b", 0, index.n_rows - 1) == (1, 3)
    assert index._rows("n", 2, 4) == (13, 14)
    assert index.candidates("b*n").tolist() == [2]
    for letter, code in zip("$abln", index.letters.tolist(), strict=True):
        held = [row for row, i in enumerate(rows) if i and order.get(text[i - 1], text[i - 1]) == chr(code)]
        assert f"A({letter}) = {', '.join(map(str, held))}" in GUIDE


def test_the_labelling_guide_counts_the_documents() -> None:
    """Nhóm chia việc theo các con số trong bản hướng dẫn, nên chúng phải khớp với danh sách thật."""
    guide = " ".join((ROOT / "docs" / "huong-dan-gan-nhan.md").read_text(encoding="utf-8").split())
    queries = ROOT / "experiments" / "queries"
    ours, lucene = (
        json.loads((queries / name).read_text(encoding="utf-8")) for name in ("visearch_runs.json", "lucene_run.json")
    )
    runs = [run["results"].get for run in (*ours, lucene)]
    topics = [line.split("|")[0].strip() for line in (queries / "topics.txt").read_text(encoding="utf-8").splitlines()]
    sizes = [len(evaluation.pool(topic, runs)) for topic in topics]
    each = round(sum(sizes) / len(sizes))
    for said in (
        f"{len(sizes)} truy vấn, mỗi truy vấn khoảng {each} tài liệu, tổng cộng {sum(sizes)} tài liệu.",
        f"30 truy vấn: {sum(sizes[:30])} hoặc {sum(sizes[30:])} nhãn",
        f"đủ {len(sizes)} truy vấn | {sum(sizes)} nhãn",
        f"50 truy vấn đầu danh sách | {sum(sizes[:50])} nhãn",
        f'bấm vào truy vấn "{topics[30]}" trong danh sách',
        f"*Cặp thứ nhất* gán 30 truy vấn đầu: bấm **Bắt đầu gán nhãn** rồi làm lần lượt. Dừng khi nút cuối trang ghi "
        f'"Truy vấn kế tiếp: “{topics[30]}”".',
        f'Dừng khi nút cuối trang ghi "Truy vấn kế tiếp: “{topics[0]}”".',
    ):
        assert said in guide
    shares = re.findall(
        r"(\d+) nhãn cho 30 truy vấn (đầu|sau)", (ROOT / "docs" / "nhom.toml").read_text(encoding="utf-8")
    )
    assert all(int(count) == sum(sizes[:30] if half == "đầu" else sizes[30:]) for count, half in shares)


@pytest.mark.parametrize("labelled", [False, True])
def test_the_report_follows_the_labels(labelled: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Chưa có nhãn của hai người (N4) thì báo cáo nói rõ là chưa; có rồi thì không còn chỗ nào nói ngược lại."""
    shutil.copytree(ROOT / "docs" / "bao-cao", tmp_path / "docs" / "bao-cao")
    shutil.copy(ROOT / "docs" / "nhom.toml", tmp_path / "docs")
    results = shutil.copytree(ROOT / "experiments" / "results", tmp_path / "experiments" / "results")
    quality = {
        "n_topics": 57,
        "systems": [{"system": "Lucene BM25", "precision": 0.5, "map": 0.4, "ndcg": 0.6, "judged_ratio": 1.0}],
        "agreement": [
            {"a": "An", "b": "Bình", "count": 314, "kappa": 0.613},
            {"a": "Chi", "b": "Dũng", "count": 337, "kappa": 0.549},
        ],
        "ndcg_minus_lucene": {"mean": 0.0123, "low": -0.0045, "high": 0.0291},
    }
    (results / "quality.json").unlink(missing_ok=True)
    if labelled:
        (results / "quality.json").write_text(json.dumps(quality), encoding="utf-8")

    monkeypatch.syspath_prepend(ROOT / "docs")
    report = importlib.import_module("report")
    monkeypatch.setattr(report, "ROOT", tmp_path)
    monkeypatch.setattr(report, "SOURCE", tmp_path / "docs" / "bao-cao")
    words = " ".join(node["c"] for node in report.nodes(report.read_source(), "Str"))
    assert bool(re.findall(r"chưa gán|Chưa xong:|còn thiếu là nhãn", words)) is not labelled
    for said in (
        "An và Bình gán cùng 314 tài liệu, kappa bằng 0,61; Chi và Dũng gán cùng 337 tài liệu, kappa bằng 0,55.",
        "57 truy vấn có nhãn của hai người (kappa 0,61 và 0,55), nDCG@10",
        "57 truy vấn có nhãn của hai người, kappa 0,61 và 0,55;",
    ):
        assert (said in words) is labelled
