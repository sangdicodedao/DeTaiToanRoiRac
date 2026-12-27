"""N4 từ đầu tới cuối: mỗi người gán trên máy của mình, tải bảng nhãn về, rồi tập lệnh ghép lại và tính ra số."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from fastapi.testclient import TestClient

from visearch.core.engine import SearchEngine
from visearch.service import evaluation
from visearch.service.app import create_app

EXPERIMENTS = Path(__file__).parents[1] / "experiments"
QUERIES = ("sen", "mía", "ngô")
FOUND = {query: [3 * q + 1, 3 * q + 2, 3 * q + 3] for q, query in enumerate(QUERIES)}  # mỗi truy vấn ra ba bài


def labels(folder: Path, person: str, grades: dict[int, int]) -> bytes:
    """Bảng nhãn mà một người tải về từ trang Đánh giá trên máy của mình. ``grades``: số hiệu tài liệu -> mức."""
    with TestClient(create_app(folder), base_url="http://127.0.0.1") as client:
        client.post("/api/documents", files=[("files", (f"{doc}.txt", f"Bài số {doc}")) for doc in range(1, 10)])
        client.post("/api/topics", json=[{"query": query} for query in QUERIES])
        for doc, grade in grades.items():
            body = {"doc_id": doc, "annotator": person, "grade": grade}
            assert client.put(f"/api/topics/{(doc + 2) // 3}/judgments", json=body).status_code == 204
        return client.get("/api/judgments.csv").content


@pytest.fixture
def quality(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(EXPERIMENTS)
    return importlib.import_module("quality")


def test_saved_runs_are_the_ones_people_grade(quality: ModuleType, tmp_path: Path) -> None:
    """Đổi công thức xếp hạng thì phải chạy lại ``quality.py prepare``, để danh sách cần gán và kết quả đi cùng nhau."""
    runs = quality.saved_runs()
    topics = [query for query, _ in quality.read_topics()]
    pool = json.loads((EXPERIMENTS / "results" / "pool.json").read_text(encoding="utf-8"))
    assert list(runs) == [*evaluation.systems(SearchEngine(), tmp_path), quality.LUCENE], "đúng những gì ứng dụng gộp"
    assert len(topics) == pool["topics"] >= 50
    assert sum(len(evaluation.pool(query, runs.values())) for query in topics) == pool["judgments_per_person"]


def test_labels_of_two_people_become_the_numbers_of_the_report(
    quality: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    common = importlib.import_module("common")
    monkeypatch.setattr(common, "ROOT", tmp_path)
    monkeypatch.setattr(common, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(common, "machine", dict)
    monkeypatch.setattr(quality, "QUERIES", tmp_path)
    (tmp_path / "topics.txt").write_text("".join(f"{query} | mô tả\n" for query in QUERIES), encoding="utf-8")
    ours = [{"system": quality.OURS, "results": FOUND}]
    theirs = {"system": quality.LUCENE, "results": {query: docs[::-1] for query, docs in FOUND.items()}}
    for setting, content in (("OUR_RUNS", ours), ("LUCENE_RUN", theirs)):
        monkeypatch.setattr(quality, setting, tmp_path / f"{setting}.json")
        (tmp_path / f"{setting}.json").write_text(json.dumps(content), encoding="utf-8")

    def give(name: str, person: str, grades: dict[int, int]) -> None:
        (tmp_path / f"judgments-{name}.csv").write_bytes(labels(tmp_path / name, person, grades))

    def result() -> Any:
        quality.report(None)
        return json.loads((tmp_path / "results" / "quality.json").read_text(encoding="utf-8"))

    with pytest.raises(SystemExit, match="Chưa có tệp"):
        result()

    # Trình duyệt của An mất dữ liệu sau hai nhãn đầu. An gán tiếp từ trắng và gõ tên bằng chữ thường, nên có hai tệp
    # chung nhau một nhãn. Hai truy vấn đầu là phần của An và Bình, truy vấn cuối là phần của Chi và Dũng.
    give("an-1", "An", {1: 2, 2: 0})
    give("an-2", "an", {2: 0, 3: 0, 4: 2, 5: 0, 6: 0})
    give("chi", "Chi", {7: 2, 8: 0, 9: 0})
    with pytest.raises(SystemExit, match="Chưa truy vấn nào có nhãn của hai người"):
        result()

    give("Bình", "Bình", {1: 2, 2: 0, 3: 0, 4: 2, 5: 0})
    first = result()
    printed = capsys.readouterr().out
    assert "2 truy vấn có nhãn của hai người, 1 truy vấn mới có một người gán." in printed
    assert "Bình còn 1 tài liệu chưa gán ở “mía”." in printed
    assert first["n_topics"] == 2
    assert first["agreement"] == [{"a": "An", "b": "Bình", "count": 5, "kappa": 1.0}]
    # Bài đúng duy nhất đứng đầu ở ViSearch và đứng thứ ba ở hệ thống kia: nDCG là 1 và 1 / log2(1 + 3) = 0,5.
    assert first["ndcg_minus_lucene"] == {"mean": 0.5, "low": 0.5, "high": 0.5}

    give("dũng", "Dũng", {7: 0, 8: 2, 9: 0})
    second = result()
    assert second["n_topics"] == 3
    assert second["agreement"][0] == first["agreement"][0]
    assert (pair := second["agreement"][1]) == {"a": "Chi", "b": "Dũng", "count": 3, "kappa": pair["kappa"]}
    assert pair["kappa"] == pytest.approx(-0.5)  # trùng 1 trên 3, trong khi ngẫu nhiên cũng trùng được 5 trên 9

    give("bình-cũ", "Bình", {1: 1})
    with pytest.raises(SystemExit, match="nhãn của Bình cho “sen” trái với tệp đọc trước"):
        result()
