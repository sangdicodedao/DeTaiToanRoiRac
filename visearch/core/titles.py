"""Điểm thưởng cho bài có tên thỏa truy vấn (F3).

Chỉ tính trên toàn văn thì bài chính, vốn dài, hay thua một mẩu tin ngắn nhắc tới cùng tên. Vì vậy
điểm của tài liệu d là

    F(d) = S(d) + 2 T(d)  nếu tên bài trùng khít truy vấn: đúng các từ ấy, đúng thứ tự, không thừa từ nào,
    F(d) = S(d) + T(d)    nếu riêng tên bài đã thỏa truy vấn (tìm xếp hạng: có đủ mọi từ),
    F(d) = S(d)           nếu không,

với S là điểm trên toàn văn, T là điểm theo cùng công thức trên một chỉ mục riêng chỉ gồm các tên bài.
Phải đủ từ mới cộng: nếu trùng một từ cũng cộng thì "thiên đà huế" đẩy bài "Huế" lên đầu. Tên trùng khít thì
cộng hai lần, vì T không phân biệt thứ tự: "Hoa Kỳ" và "Kỳ Hoa" có cùng T, mà người gõ "hoa kỳ" tìm bài thứ
nhất. Số liệu so sánh các cách cộng nằm ở ``experiments/title_bonus.py``.

Mệnh đề 5.4. Gọi A là k tài liệu đầu theo S, C là các tài liệu có điểm thưởng. Khi đó k tài liệu đầu
theo F nằm trong A hợp C, nên chỉ cần chấm F trên tập nhỏ này.

Chứng minh. Lấy d khớp truy vấn, ngoài A hợp C; khi đó A có đủ k tài liệu và F(d) = S(d). Mỗi d' trong A
có F(d') >= S(d') >= S(d) = F(d); khi hai đầu bằng nhau thì S(d') = S(d) nên số hiệu của d' nhỏ hơn. Vậy cả
k tài liệu của A đều đứng trước d.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np

from .index import Snapshot
from .query import Phrase
from .ranking import Model, TopK, Unit, best_first, doc_lengths, score_all, top_k
from .resolver import Resolver


@dataclass(frozen=True)
class TitleBonus:
    docs: np.ndarray  # các tài liệu có tên thỏa truy vấn, tăng ngặt
    parts: np.ndarray  # parts[r, i] là phần đơn vị r góp cho docs[i], đã nhân đôi nếu tên trùng khít
    exact: frozenset[int] = frozenset()  # các tài liệu có tên trùng khít truy vấn

    @cached_property
    def total(self) -> np.ndarray:
        """Điểm thưởng của từng tài liệu trong ``docs``."""
        return np.asarray(self.parts.sum(axis=0))

    def add_to(self, scores: np.ndarray, docs: np.ndarray) -> None:
        """Cộng điểm thưởng vào ``scores``, điểm của các tài liệu ``docs`` (tăng ngặt)."""
        here, there = _common(docs, self.docs)
        scores[here] += self.total[there]

    def of(self, docs: np.ndarray) -> np.ndarray:
        """Phần góp của từng đơn vị (hàng) cho từng tài liệu trong ``docs`` (cột, tăng ngặt)."""
        out = np.zeros((self.parts.shape[0], docs.size))
        here, there = _common(docs, self.docs)
        out[:, here] = self.parts[:, there]
        return out


def same_name(resolver: Resolver, words: list[str], docs: np.ndarray) -> np.ndarray:
    """Tài liệu nào trong ``docs`` có tên gồm đúng các từ ``words``, đúng thứ tự, không thừa từ nào.

    ``docs`` là các bài có tên thỏa truy vấn, tăng ngặt; ``resolver`` tra trên chỉ mục tên bài. Tên dài m từ mà chứa
    cụm gồm m từ thì tên chính là cụm ấy.
    """
    same = doc_lengths(resolver.snapshot, docs) == len(words)
    if same.any():
        held = [found for found, _ in resolver.places(Phrase(tuple(words)), docs[same])]
        same[:] = False
        same[np.searchsorted(docs, np.concatenate(held))] = True
    return same


def _common(docs: np.ndarray, few: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Vị trí trong ``docs`` và trong ``few`` của các phần tử chung, bằng tìm kiếm nhị phân."""
    where = np.searchsorted(docs, few)
    there = np.flatnonzero(where < docs.size)
    there = there[docs[where[there]] == few[there]]
    return where[there], there


def top_k_with_bonus(snapshot: Snapshot, units: list[Unit], k: int, model: Model, bonus: TitleBonus) -> TopK:
    """k tài liệu đầu theo F (Mệnh đề 5.4)."""
    best = top_k(snapshot, units, k, model)
    if not bonus.docs.size:
        return best
    candidates = np.union1d(best.docs, bonus.docs).astype(np.int32)
    scores = score_all(snapshot, units, candidates, model)
    bonus.add_to(scores, candidates)
    ranked = best_first(candidates, scores, k)
    extra = np.setdiff1d(bonus.docs, best.docs).size  # các bài WAND chưa chấm trọn điểm hoặc đã loại
    return TopK(candidates[ranked], scores[ranked], best.scored + int(extra))
