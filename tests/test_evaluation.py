"""Quy trình gộp, đồng thuận và độ đo trên truy vấn có nhãn."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from visearch.core.engine import SearchEngine
from visearch.service import evaluation


@pytest.fixture
def engine() -> SearchEngine:
    engine = SearchEngine()
    engine.index.add_many([(1, "mượn sách"), (2, "trả sách"), (3, "phòng đọc")])
    return engine


def rows(*items: tuple[int, int, str, int]) -> list[evaluation.Judgment]:
    return [{"topic_id": t, "doc_id": d, "annotator": a, "grade": g} for t, d, a, g in items]


def test_systems_include_external_runs(engine: SearchEngine, tmp_path: Path) -> None:
    (tmp_path / "lucene.json").write_text(
        json.dumps({"system": "Lucene", "results": {"sách": [3, 2]}}), encoding="utf-8"
    )
    (tmp_path / "hỏng.json").write_text("[]", encoding="utf-8")
    found = evaluation.systems(engine, tmp_path)
    ours = ["ViSearch BM25", "ViSearch BM25, không cộng điểm tên bài", "ViSearch TF-IDF"]
    assert list(found) == [*ours, "Lucene"]
    assert found["Lucene"]("sách") == [3, 2]
    assert found["Lucene"](" SÁCH  ") == [3, 2], "viết hoa hay thừa dấu cách vẫn là truy vấn đó"
    assert found["Lucene"]("chưa chạy") is None
    assert sorted(found["ViSearch BM25"]("sách") or []) == [1, 2]
    assert found["ViSearch BM25"]("...") == []


def test_external_runs_forget_deleted_documents(engine: SearchEngine, tmp_path: Path) -> None:
    run = {"system": "Lucene", "results": {"sách": [3, 2, 900], "phòng": [3]}}
    (tmp_path / "lucene.json").write_text(json.dumps(run), encoding="utf-8")
    engine.index.delete(3, "phòng đọc")
    lucene = evaluation.systems(engine, tmp_path)["Lucene"]
    assert (lucene("sách"), lucene("phòng"), lucene("chưa chạy")) == ([2], [], None)


@pytest.mark.parametrize("docs", [None, 5, [[5, 1.0], [6, 0.5]], ["năm"], {"5": 1.0}])
def test_runs_of_the_wrong_shape_are_skipped(
    engine: SearchEngine, tmp_path: Path, caplog: pytest.LogCaptureFixture, docs: Any
) -> None:
    (tmp_path / "sai.json").write_text(json.dumps({"system": "Sai", "results": {"sách": docs}}), encoding="utf-8")
    assert "Sai" not in evaluation.systems(engine, tmp_path)
    assert "sai.json" in caplog.text


def test_pool_is_the_shuffled_union_of_the_top_results() -> None:
    first, second = (lambda _: list(range(30))), (lambda _: list(range(5, 40)))
    pooled = evaluation.pool("q", [first, second])
    assert sorted(pooled) == list(range(15))
    assert pooled != sorted(pooled)
    assert evaluation.pool("q", [second, first]) == pooled, "không phụ thuộc thứ tự hệ thống"
    assert evaluation.pool("khác", [first, second]) != pooled


def test_grades_of_several_people_are_averaged() -> None:
    judgments = rows((1, 1, "An", 2), (1, 1, "Bình", 0), (1, 2, "An", 1), (2, 1, "An", 2))
    assert evaluation.merged_grades(judgments) == {1: {1: 1.0, 2: 1.0}, 2: {1: 2.0}}


def test_agreement_uses_only_shared_items() -> None:
    judgments = rows((1, 1, "An", 2), (1, 2, "An", 0), (1, 1, "Bình", 2), (1, 2, "Bình", 0), (1, 3, "Bình", 1),
                     (2, 9, "Chi", 1))  # fmt: skip
    assert evaluation.agreement(judgments) == [{"a": "An", "b": "Bình", "count": 2, "kappa": 1.0}]


def test_evaluation_report() -> None:
    topics = [{"id": 1, "query": "x"}, {"id": 2, "query": "chưa có tài liệu liên quan"}]
    judgments = rows((1, 1, "An", 2), (1, 1, "Bình", 1), (1, 2, "An", 0), (2, 5, "An", 0))
    runs = {"tốt": lambda _: [1, 2], "kém": lambda _: [2, 7, 1]}
    report = evaluation.evaluate_systems(topics, judgments, runs, k=2)
    good, bad = report["systems"]
    assert (report["n_topics"], report["n_judgments"]) == (1, 4)
    assert (good["precision"], good["map"], good["ndcg"], good["judged_ratio"]) == (0.5, 1, 1, 1)
    assert (bad["precision"], bad["map"], bad["ndcg"], bad["judged_ratio"]) == (0, pytest.approx(1 / 3), 0, 0.5)


def test_report_counts_queries_a_system_has_not_run() -> None:
    topics = [{"id": 1, "query": "x"}, {"id": 2, "query": "y"}, {"id": 3, "query": "chưa có nhãn"}]
    judgments = rows((1, 1, "An", 2), (2, 1, "An", 2))
    runs: dict[str, evaluation.System] = {
        "đủ": lambda _: [1],
        "thiếu": {"x": [1]}.get,
        "không ra gì": lambda _: [],
    }
    report = evaluation.evaluate_systems(topics, judgments, runs, k=10)
    assert [(row["system"], row["missing"], row["ndcg"]) for row in report["systems"]] == [
        ("đủ", 0, 1.0),
        ("thiếu", 1, 0.5),
        ("không ra gì", 0, 0.0),
    ]


def test_half_judged_topics_are_listed() -> None:
    topics = [{"id": 1, "query": "x"}, {"id": 2, "query": "y"}, {"id": 3, "query": "chưa ai động tới"}]
    runs = {"một": lambda _: [1, 2], "hai": lambda _: [2, 3]}
    judgments = rows((1, 1, "An", 0), (1, 1, "Bình", 2), (1, 2, "Bình", 0), (1, 3, "Bình", 0), (2, 1, "Bình", 0),
                     (2, 8, "Bình", 0))  # fmt: skip
    report = evaluation.evaluate_systems(topics, judgments, runs, k=10)
    assert report["unfinished"] == [
        {"topic_id": 1, "annotator": "An", "left": 2},
        {"topic_id": 2, "annotator": "Bình", "left": 2},  # nhãn của tài liệu ngoài danh sách không bù vào chỗ thiếu
    ]


def test_each_query_is_run_once_per_report() -> None:
    asked = []

    def run(query: str) -> list[int]:
        asked.append(query)
        return [1, 2]

    topics = [{"id": 1, "query": "x"}, {"id": 2, "query": "y"}]
    evaluation.evaluate_systems(topics, rows((1, 1, "An", 2), (1, 1, "Bình", 1), (2, 1, "An", 0)), {"a": run}, k=10)
    assert sorted(asked) == ["x", "y"]


def test_report_without_judgments() -> None:
    report = evaluation.evaluate_systems([], [], {"a": lambda _: []}, k=10)
    assert report["n_topics"] == 0
    assert report["systems"][0]["ndcg"] == 0


@pytest.mark.parametrize("text", ["=1+1", "+84", "-5 độ C", "@an", "\t=1", "\r=1", "\n=1"])
def test_cells_are_never_formulas(text: str) -> None:
    assert evaluation.to_cell(text) == f"'{text}"


@given(st.text())
def test_cells_keep_the_exact_text(text: str) -> None:
    assert evaluation.from_cell(evaluation.to_cell(text)) == text


def test_ordinary_cells_are_unchanged() -> None:
    assert evaluation.to_cell("mượn sách = đọc") == "mượn sách = đọc"
