"""Chạy lại toàn bộ thực nghiệm của báo cáo, từ tải dữ liệu tới vẽ hình (R4).

    python experiments/run_all.py                       mọi bước, trừ phần so với Lucene
    python experiments/run_all.py --lucene-python ... --lucene-index ...    thêm phần so với Lucene
    python experiments/run_all.py --only lists fuzzy    chỉ vài bước

Hạt giống ngẫu nhiên cố định nên các con số đếm được (độ đúng, dung lượng, số tài liệu phải chấm, chất lượng) phải
trùng với báo cáo; thời gian thì tùy máy. Hãy đóng các chương trình khác trước khi đo thời gian.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Sequence
from time import perf_counter

from common import ROOT, add_lucene_options

# tên -> (lệnh, nội dung). Thứ tự có ý nghĩa: hai bước đầu tạo dữ liệu cho các bước sau.
STEPS: dict[str, tuple[Sequence[str], str]] = {
    "corpus": (["prepare_corpus.py"], "tải 100 000 bài Wikipedia và lập chỉ mục"),
    "queries": (["make_queries.py"], "sinh ba bộ truy vấn cố định"),
    "tests": (["run_tests.py"], "R3: kiểm thử và độ phủ nhánh"),
    "correctness": (["run_correctness.py"], "N2: đối chứng với vét cạn"),
    "case": (["run_case.py"], "N2: một ca kiểm chứng làm trọn, so từng bài"),
    "lists": (["run_lists.py"], "E1 đến E3: giao danh sách, xâu bit, nén"),
    "order": (["run_order.py"], "E14, M4: thứ tự giao so với thứ tự tốt nhất"),
    "fuzzy": (["run_fuzzy.py"], "E4: cây BK"),
    "latency": (["run_latency.py"], "E5, E6: bộ tối ưu và thời gian truy vấn"),
    "speedup": (["run_speedup.py"], "E7: trước và sau các vòng tối ưu"),
    "updates": (["run_updates.py"], "E9: lập và cập nhật chỉ mục"),
    "title_bonus": (["title_bonus.py"], "E10: điểm cộng của tên bài"),
    "suggest": (["run_suggest.py"], "E12: câu gợi ý chính tả"),
    "features": (["run_features.py"], "E13: mỗi tính năng giúp được bao nhiêu"),
    "wildcard": (["run_wildcard.py"], "E15: mẫu có dấu * bằng chỉ mục FM"),
    "mutation": (["mutation.py", "--out", "experiments/results/mutation.json"], "R3: kiểm thử đột biến"),
    "lucene": (["run_lucene.py"], "E8: tốc độ và dung lượng so với Lucene"),
    "known_item": (["quality.py", "known-item"], "E11: tìm lại bài đã biết, so với Lucene"),
    "questions": (["run_questions.py"], "E16: câu hỏi do người viết, so với Lucene"),
    "semantic": (["run_semantic.py"], "E17: trộn BM25 với vectơ ngữ nghĩa"),
    "quality": (["quality.py", "report"], "N4: kappa và nDCG@10 trên truy vấn có nhãn"),
    "plots": (["plots.py"], "vẽ hình cho báo cáo"),
}
NEED_LUCENE = {"lucene", "known_item", "questions"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--only", nargs="+", choices=STEPS, metavar="BƯỚC", help=", ".join(STEPS))
    add_lucene_options(parser, required=False)
    args = parser.parse_args()
    lucene = ["--lucene-python", str(args.lucene_python), "--lucene-index", str(args.lucene_index)]

    outcomes = []
    for name in args.only or STEPS:
        (script, *options), content = STEPS[name]
        if name in NEED_LUCENE and not (args.lucene_python and args.lucene_index):
            outcomes.append((name, "bỏ qua, chưa chỉ ra môi trường Lucene"))
            continue
        if name == "quality" and not any((ROOT / "experiments" / "queries").glob("*judgments*.csv")):
            outcomes.append((name, "bỏ qua, chưa có nhãn của người (xem đầu tệp quality.py)"))
            continue
        print(f"\n=== {name}: {content}", flush=True)
        started = perf_counter()
        command = [sys.executable, "-X", "utf8", str(ROOT / "experiments" / script), *options]
        done = subprocess.run([*command, *(lucene if name in NEED_LUCENE else [])], cwd=ROOT)
        minutes = (perf_counter() - started) / 60
        outcomes.append((name, f"{'xong' if done.returncode == 0 else 'LỖI'} sau {minutes:.1f} phút"))

    print("\nTóm tắt")
    for name, outcome in outcomes:
        print(f"  {name:12} {outcome}")
    return int(any("LỖI" in outcome for _, outcome in outcomes))


if __name__ == "__main__":
    sys.exit(main())
