"""Độ đo chất lượng xếp hạng (F6) và độ đồng thuận giữa hai người gán nhãn (N4).

``grades`` là ánh xạ docID -> mức liên quan (0, 1, 2, ... hoặc trung bình của nhiều người gán); tài
liệu không có trong ánh xạ được coi là không liên quan. Các độ đo nhị phân (Precision, AP) coi mức
từ 1 trở lên là liên quan; nDCG dùng độ lợi tuyến tính như trec_eval.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

RELEVANT = 1.0  # mức thấp nhất được coi là liên quan

Grades = Mapping[int, float]


def precision_at_k(ranking: Sequence[int], grades: Grades, k: int) -> float:
    """Tỷ lệ tài liệu liên quan trong k kết quả đầu (mẫu số luôn là k)."""
    if k <= 0:
        raise ValueError("k phải dương")
    return sum(1 for d in ranking[:k] if grades.get(d, 0) >= RELEVANT) / k


def average_precision(ranking: Sequence[int], grades: Grades) -> float:
    """Trung bình của Precision@i tại mọi vị trí i có tài liệu liên quan, chia cho tổng số liên quan."""
    relevant = sum(1 for g in grades.values() if g >= RELEVANT)
    if relevant == 0:
        return 0.0
    hits = 0
    total = 0.0
    for i, d in enumerate(ranking, start=1):
        if grades.get(d, 0) >= RELEVANT:
            hits += 1
            total += hits / i
    return total / relevant


def mean_average_precision(runs: Sequence[tuple[Sequence[int], Grades]]) -> float:
    return sum(average_precision(r, g) for r, g in runs) / len(runs) if runs else 0.0


def dcg_at_k(gains: Sequence[float], k: int) -> float:
    return sum(gain / math.log2(i + 1) for i, gain in enumerate(gains[:k], start=1))


def ndcg_at_k(ranking: Sequence[int], grades: Grades, k: int) -> float:
    """DCG@k chia cho DCG@k của thứ tự lý tưởng; bằng 0 nếu không có tài liệu liên quan."""
    if k <= 0:
        raise ValueError("k phải dương")
    ideal = dcg_at_k(sorted(grades.values(), reverse=True), k)
    if ideal == 0:
        return 0.0
    return dcg_at_k([grades.get(d, 0) for d in ranking], k) / ideal


def cohen_kappa(first: Sequence[int], second: Sequence[int]) -> float:
    """Hệ số kappa của Cohen: (p_o - p_e) / (1 - p_e) trên các cặp nhãn cùng đối tượng."""
    if len(first) != len(second):
        raise ValueError("hai dãy nhãn phải cùng độ dài")
    n = len(first)
    if n == 0:
        raise ValueError("chưa có đối tượng nào được cả hai người gán nhãn")
    observed = sum(a == b for a, b in zip(first, second, strict=True)) / n
    expected = sum(first.count(c) * second.count(c) for c in set(first)) / (n * n)
    return 1.0 if expected == 1.0 else (observed - expected) / (1.0 - expected)
