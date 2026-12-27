"""Đánh giá chất lượng trên truy vấn có nhãn (F6, N4).

Quy trình gộp (pooling) như ở TREC: với mỗi truy vấn, lấy hợp các kết quả đầu của mọi hệ thống, xáo
trộn rồi đưa cho từng người gán nhãn độc lập, để họ không biết tài liệu do hệ thống nào trả về và
đứng thứ mấy. Kết quả của hệ thống ngoài (Lucene) được đọc từ các tệp JSON trong thư mục ``runs``.

TF-IDF không có mặt ở đây: mười kết quả đầu của nó hầu như không trùng với hệ thống nào khác, nên gộp nó vào thì số
nhãn phải gán gần gấp đôi, trong khi nó đã được so với BM25 bằng những truy vấn có sẵn đáp án (E13, E16).
"""

from __future__ import annotations

import hashlib
import logging
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping
from functools import cache
from itertools import combinations
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from ..core.engine import Options, SearchEngine
from ..core.metrics import average_precision, cohen_kappa, ndcg_at_k, precision_at_k
from ..core.query import QueryError
from ..core.textproc import normalize_text

RUN_DEPTH = 100  # số kết quả mỗi hệ thống dùng để tính MAP
POOL_DEPTH = 10  # số kết quả đầu của mỗi hệ thống được đưa vào danh sách gán nhãn

log = logging.getLogger("visearch")

Judgment = dict[str, Any]
System = Callable[[str], list[int] | None]  # truy vấn -> docID theo thứ hạng; None nếu chưa chạy truy vấn đó


class Run(BaseModel):
    """Tệp kết quả của một hệ thống ngoài."""

    system: str
    results: dict[str, list[int]]


def systems(engine: SearchEngine, runs_folder: Path) -> dict[str, System]:
    """Tên hệ thống -> cách lấy kết quả của nó cho một truy vấn."""
    live = engine.index.snapshot.live

    def ours(options: Options) -> System:
        def run(query: str) -> list[int]:
            try:
                return engine.ranked(query, RUN_DEPTH, options=options).docs
            except QueryError:
                return []

        return run

    def theirs(results: dict[str, list[int]]) -> System:
        by_key = {_key(query): docs for query, docs in results.items()}

        def run(query: str) -> list[int] | None:
            docs = by_key.get(_key(query))
            return docs and [doc for doc in docs if doc in live]  # hệ thống ngoài không biết bài nào đã bị xóa

        return run

    found: dict[str, System] = {
        "ViSearch BM25": ours(Options()),
        "ViSearch BM25, không cộng điểm tên bài": ours(Options(titles=False)),
    }
    for path in sorted(runs_folder.glob("*.json")):
        try:
            run = Run.model_validate_json(path.read_bytes())
        except (OSError, ValueError):
            expected = '{"system": tên, "results": {truy vấn: [số hiệu tài liệu, …]}}'
            log.warning("Bỏ qua tệp kết quả %s: nội dung phải có dạng %s", path.name, expected)
            continue
        found[run.system] = theirs(run.results)
    return found


def _key(query: str) -> str:
    """Viết hoa khác đi hay thừa dấu cách vẫn là cùng một truy vấn."""
    return " ".join(normalize_text(query).lower().split())


def pool(query: str, runs: Iterable[System]) -> list[int]:
    """Các tài liệu cần gán nhãn, theo thứ tự xáo trộn cố định (không phụ thuộc hệ thống)."""
    docs = {doc for run in runs for doc in (run(query) or [])[:POOL_DEPTH]}
    return sorted(docs, key=lambda doc: hashlib.sha256(f"{query}\n{doc}".encode()).digest())


def unfinished(
    topics: Iterable[dict[str, Any]], judgments: Iterable[Judgment], runs: Collection[System]
) -> list[dict[str, Any]]:
    """Những truy vấn có người đã bắt đầu gán mà chưa gán hết, kèm số tài liệu người đó còn thiếu."""
    queries = {topic["id"]: topic["query"] for topic in topics}
    graded: dict[tuple[int, str], set[int]] = defaultdict(set)
    for row in judgments:
        graded[row["topic_id"], row["annotator"]].add(row["doc_id"])
    rows = []
    for (topic, annotator), docs in graded.items():
        if left := set(pool(queries[topic], runs)) - docs:
            rows.append({"topic_id": topic, "annotator": annotator, "left": len(left)})
    return rows


def merged_grades(judgments: Iterable[Judgment]) -> dict[int, dict[int, float]]:
    """topic -> docID -> trung bình các mức do những người gán khác nhau cho."""
    grades: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
    for row in judgments:
        grades[row["topic_id"]][row["doc_id"]].append(row["grade"])
    return {t: {d: sum(g) / len(g) for d, g in docs.items()} for t, docs in grades.items()}


def agreement(judgments: Iterable[Judgment]) -> list[dict[str, Any]]:
    """Kappa của Cohen cho từng cặp người gán, trên các tài liệu cả hai cùng gán."""
    by_person: dict[str, dict[tuple[int, int], int]] = defaultdict(dict)
    for row in judgments:
        by_person[row["annotator"]][row["topic_id"], row["doc_id"]] = row["grade"]
    rows = []
    for a, b in combinations(sorted(by_person), 2):
        shared = sorted(by_person[a].keys() & by_person[b].keys())
        if shared:
            first = [by_person[a][key] for key in shared]
            second = [by_person[b][key] for key in shared]
            rows.append({"a": a, "b": b, "count": len(shared), "kappa": cohen_kappa(first, second)})
    return rows


def evaluate_systems(
    topics: list[dict[str, Any]], judgments: list[Judgment], runs: Mapping[str, System], k: int
) -> dict[str, Any]:
    """Precision@k, MAP, nDCG@k của từng hệ thống trên các truy vấn đã có nhãn liên quan."""
    runs = {name: cache(run) for name, run in runs.items()}  # tìm một lần, dùng cho cả độ đo lẫn ``unfinished``
    grades = merged_grades(judgments)
    usable = [t for t in topics if any(g >= 1 for g in grades.get(t["id"], {}).values())]
    rows = []
    for name, run in runs.items():
        per_topic = []
        judged = shown = missing = 0
        for topic in usable:
            truth = grades[topic["id"]]
            ranking = run(topic["query"])
            if ranking is None:
                missing += 1
                ranking = []
            shown += len(ranking[:k])
            judged += sum(doc in truth for doc in ranking[:k])
            per_topic.append(
                {
                    "topic": topic["query"],
                    "precision": precision_at_k(ranking, truth, k),
                    "ap": average_precision(ranking, truth),
                    "ndcg": ndcg_at_k(ranking, truth, k),
                }
            )
        count = len(per_topic) or 1
        rows.append(
            {
                "system": name,
                "precision": sum(r["precision"] for r in per_topic) / count,
                "map": sum(r["ap"] for r in per_topic) / count,
                "ndcg": sum(r["ndcg"] for r in per_topic) / count,
                # Tài liệu chưa gán nhãn bị tính là không liên quan, nên phải báo tỷ lệ này.
                "judged_ratio": judged / shown if shown else 0.0,
                # Truy vấn chưa chạy bị tính 0 điểm, nên cũng phải báo có bao nhiêu.
                "missing": missing,
                "topics": per_topic,
            }
        )
    return {
        "k": k,
        "n_topics": len(usable),
        "n_judgments": len(judgments),
        "systems": rows,
        "agreement": agreement(judgments),
        "unfinished": unfinished(topics, judgments, runs.values()),
    }


def to_cell(text: str) -> str:
    """Chữ để ghi vào một ô CSV: thêm dấu nháy đơn ở trước nếu bảng tính sẽ hiểu ô đó là công thức.

    Công thức bắt đầu bằng = + - @, có thể sau tab hoặc xuống dòng. Chữ vốn đã bắt đầu bằng dấu nháy đơn cũng
    được thêm một dấu, nhờ vậy ``from_cell`` luôn trả lại đúng chữ ban đầu.
    """
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n", "'")) else text


def from_cell(cell: str) -> str:
    """Chữ ban đầu của một ô do ``to_cell`` ghi."""
    return cell.removeprefix("'")
