"""N4: chất lượng xếp hạng trên truy vấn có nhãn, đặt cạnh Lucene.

    python experiments/quality.py prepare    --lucene-python ... --lucene-index ...
    python experiments/quality.py report
    python experiments/quality.py known-item --lucene-python ... --lucene-index ...

prepare     nạp 60 truy vấn trong queries/topics.txt vào kho, ghi kết quả của Lucene ra queries/lucene_run.json
            và chép vào thư mục runs của kho, để danh sách gán nhãn gộp cả tài liệu do Lucene tìm được. Kết quả của
            ViSearch được ghi ra queries/visearch_runs.json, số nhãn cần gán ra results/pool.json. Sau đó hai người
            mở trang Đánh giá, mỗi người tự gán nhãn mà không xem nhãn của nhau, rồi tải bảng nhãn về thư mục
            queries. Đề tài cần ít nhất 50 truy vấn; được bỏ những truy vấn thấy không rõ nghĩa.
report      tính lại kappa, Precision@10, MAP, nDCG@10 từ mọi tệp queries/*judgments*.csv, và hiệu nDCG@10 so với
            Lucene kèm khoảng tin cậy 95% (lấy mẫu lại theo truy vấn). Truy vấn mới có một người gán thì chưa tính.
            Hai cặp chia nhau danh sách thì kappa được tính cho từng cặp. Mọi thứ cần dùng nằm trong queries, nên
            không cần kho và không cần Lucene.
known-item  phép thử không cần người gán nhãn: truy vấn được tạo từ một bài, đáp án là chính bài đó. Đây là số
            liệu bổ trợ, không thay cho nhãn của người.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import shutil
from collections import defaultdict
from collections.abc import Callable

import numpy as np
from common import CORPUS, QUERIES, SEED, add_lucene_options, ask_lucene, open_engine, save, summary
from title_bonus import KINDS, make_cases

from visearch.core.engine import Options
from visearch.core.textproc import tokenize
from visearch.service import evaluation
from visearch.service.store import Store

LUCENE = "Lucene BM25"
OURS = "ViSearch BM25"
JUDGMENTS = "*judgments*.csv"
LUCENE_RUN = QUERIES / "lucene_run.json"
OUR_RUNS = QUERIES / "visearch_runs.json"
RESAMPLES = 10_000


def read_topics() -> list[tuple[str, str]]:
    lines = (QUERIES / "topics.txt").read_text(encoding="utf-8").splitlines()
    return [(query.strip(), description.strip()) for query, description in (line.split("|", 1) for line in lines)]


def words_of(query: str) -> list[str]:
    return list(dict.fromkeys(tokenize(query)))


def prepare(args: argparse.Namespace) -> None:
    topics = read_topics()
    store = Store(CORPUS / "documents.db")
    for query, description in topics:
        store.add_topic(query, description)
    store.close()

    found = ask_lucene(args, [words_of(query) for query, _ in topics], k=evaluation.RUN_DEPTH, repeat=1)
    results = {query: row["docs"] for (query, _), row in zip(topics, found["queries"], strict=True)}
    LUCENE_RUN.write_text(json.dumps({"system": LUCENE, "results": results}, ensure_ascii=False), encoding="utf-8")

    folder = CORPUS / "runs"
    folder.mkdir(exist_ok=True)
    shutil.copyfile(LUCENE_RUN, folder / "lucene.json")

    runs = evaluation.systems(open_engine(), folder)
    ours = [
        {"system": name, "results": {query: run(query) for query, _ in topics}}
        for name, run in runs.items()
        if name != LUCENE
    ]
    OUR_RUNS.write_text(json.dumps(ours, ensure_ascii=False), encoding="utf-8")
    sizes = [len(evaluation.pool(query, runs.values())) for query, _ in topics]
    print(f"Đã nạp {len(topics)} truy vấn. Mỗi người cần gán {sum(sizes)} nhãn, "
          f"trung bình {np.mean(sizes):.1f} tài liệu mỗi truy vấn (nhiều nhất {max(sizes)}).")  # fmt: skip
    save("pool", {"topics": len(topics), "judgments_per_person": sum(sizes), "docs_per_topic": summary(sizes)})


def saved_runs() -> dict[str, evaluation.System]:
    """Tên hệ thống -> cách lấy kết quả mà nó cho lúc lập danh sách gán nhãn."""
    runs = [*json.loads(OUR_RUNS.read_text(encoding="utf-8")), json.loads(LUCENE_RUN.read_text(encoding="utf-8"))]
    return {run["system"]: run["results"].get for run in runs}


def report(_: argparse.Namespace) -> None:
    files = sorted(QUERIES.glob(JUDGMENTS))
    if not files:
        raise SystemExit(
            f"Chưa có tệp {QUERIES / JUDGMENTS}. Hãy gán nhãn trên trang Đánh giá rồi tải bảng nhãn về đó."
        )
    number = {query: i for i, (query, _) in enumerate(read_topics())}
    grades: dict[tuple[int, int, str], int] = {}  # hai tệp có thể cùng chứa một nhãn, nhưng không được trái nhau
    spelling: dict[tuple[str, ...], str] = {}  # hôm nay ghi "An", hôm sau ghi "an" thì vẫn là một người
    for path in files:
        with path.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        for row in rows:
            query, annotator = evaluation.from_cell(row["query"]), evaluation.from_cell(row["annotator"])
            annotator = spelling.setdefault(tuple(tokenize(annotator)), annotator)
            if query not in number:
                continue
            key, grade = (number[query], int(row["doc_id"]), annotator), int(row["grade"])
            if grades.setdefault(key, grade) != grade:
                raise SystemExit(f"{path.name}: nhãn của {annotator} cho “{query}” trái với tệp đọc trước.")
    people: dict[int, set[str]] = defaultdict(set)
    for topic, _doc, annotator in grades:
        people[topic].add(annotator)
    shared = {topic for topic, names in people.items() if len(names) > 1}
    if not shared:
        raise SystemExit("Chưa truy vấn nào có nhãn của hai người, nên chưa tính được kappa.")
    print(f"  {len(shared)} truy vấn có nhãn của hai người, {len(people) - len(shared)} truy vấn mới có một người gán.")
    topics = [{"id": i, "query": query} for query, i in number.items() if i in shared]
    judgments = [
        {"topic_id": topic, "doc_id": doc, "annotator": annotator, "grade": grade}
        for (topic, doc, annotator), grade in grades.items()
        if topic in shared
    ]
    result = evaluation.evaluate_systems(topics, judgments, saved_runs(), 10)
    queries = {i: query for query, i in number.items()}
    for row in result["unfinished"]:
        print(f"  {row['annotator']} còn {row['left']} tài liệu chưa gán ở “{queries[row['topic_id']]}”.")
    for row in result["systems"]:
        print(f"  {row['system']:40} P@10 {row['precision']:.3f}  MAP {row['map']:.3f}  nDCG@10 {row['ndcg']:.3f}  "
              f"top 10 đã có nhãn {row['judged_ratio']:.0%}  truy vấn chưa chạy {row['missing']}")  # fmt: skip
    for pair in result["agreement"]:
        print(f"  kappa của {pair['a']} và {pair['b']}: {pair['kappa']:.3f} trên {pair['count']} tài liệu")
    by_name = {row["system"]: np.array([t["ndcg"] for t in row["topics"]]) for row in result["systems"]}
    if LUCENE in by_name and result["n_topics"]:
        result["ndcg_minus_lucene"] = difference(by_name[OURS], by_name[LUCENE])
        print(f"  nDCG@10 của ViSearch trừ Lucene: {result['ndcg_minus_lucene']}")
    save("quality", result)


def difference(ours: np.ndarray, theirs: np.ndarray) -> dict[str, float]:
    """Hiệu trung bình và khoảng tin cậy 95%, lấy mẫu lại các truy vấn có hoàn lại."""
    gaps = ours - theirs
    picks = np.random.default_rng(SEED).integers(0, gaps.size, size=(RESAMPLES, gaps.size))
    low, high = np.percentile(gaps[picks].mean(axis=1), [2.5, 97.5])
    return {"mean": round(float(gaps.mean()), 4), "low": round(float(low), 4), "high": round(float(high), 4)}


def known_item(args: argparse.Namespace) -> None:
    store = Store(CORPUS / "documents.db")
    engine = open_engine()
    cases = make_cases(store, engine.index, random.Random(SEED))["kiểm"]  # nửa không dùng để chọn công thức
    store.close()
    held_out = [(kind, doc, words) for kind, rows in cases.items() for doc, words in rows]

    def ours(options: Options) -> Callable[[], list[list[int]]]:
        return lambda: [engine.ranked(" ".join(words), 10, options=options).docs for _, _, words in held_out]

    found = ask_lucene(args, [words for _, _, words in held_out], k=10, repeat=1)
    systems: dict[str, Callable[[], list[list[int]]]] = {
        OURS: ours(Options()),
        "ViSearch BM25, không cộng điểm tên bài": ours(Options(titles=False)),
        LUCENE: lambda: [row["docs"] for row in found["queries"]],
    }
    gains, table = {}, {}
    for name, run in systems.items():
        places = [docs.index(doc) + 1 if doc in docs else 0 for docs, (_, doc, _) in zip(run(), held_out, strict=True)]
        gains[name] = np.array([1 / math.log2(1 + place) if place else 0.0 for place in places])
        reciprocal = np.array([1 / place if place else 0.0 for place in places])
        kinds = np.array([kind for kind, _, _ in held_out])
        table[name] = row = {
            "ndcg10": round(float(gains[name].mean()), 4),
            "mrr10": round(float(reciprocal.mean()), 4),
            "ndcg10_by_kind": {kind: round(float(gains[name][kinds == kind].mean()), 4) for kind in KINDS},
        }
        print(f"  {name:40} nDCG@10 {row['ndcg10']}  MRR@10 {row['mrr10']}  {row['ndcg10_by_kind']}")
    gaps = {name: difference(gains[name], gains[LUCENE]) for name in systems if name != LUCENE}
    print(f"  hiệu nDCG@10 so với Lucene: {gaps}")
    save("known_item", {"queries": len(held_out), "systems": table, "ndcg_minus_lucene": gaps})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    commands = parser.add_subparsers(required=True)
    for name, run in (("prepare", prepare), ("report", report), ("known-item", known_item)):
        command = commands.add_parser(name)
        command.set_defaults(run=run)
        if run is not report:
            add_lucene_options(command)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
