"""Giao, hợp, hiệu trên danh sách tăng ngặt (T1).

Quy ước: A = a[0..m), B = b[0..n) là các dãy tăng ngặt, kiểu int32. Chứng minh đầy đủ nằm ở
mục T1 của báo cáo; bản hình thức hóa nằm ở lean/ViSearch/SetOps.lean.
"""

from __future__ import annotations

import numpy as np
from numba import njit

# Dùng tìm kiếm nhảy khi |B| lớn hơn |A| ít nhất ngần này lần (chọn theo thực nghiệm E1).
GALLOP_RATIO = 16


@njit(cache=True)
def intersect_merge(a, b):
    """A giao B trong O(|A| + |B|).

    Bất biến đầu mỗi vòng lặp: out[0..k) tăng ngặt và bằng A[0..i) giao B[0..j);
    mọi phần tử của A[0..i) nhỏ hơn mọi phần tử của B[j..), và ngược lại.
    """
    out = np.empty(min(a.size, b.size), dtype=np.int32)
    i = j = k = 0
    while i < a.size and j < b.size:
        if a[i] == b[j]:
            out[k] = a[i]
            i += 1
            j += 1
            k += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return out[:k].copy()


@njit(cache=True)
def union_merge(a, b):
    """A hợp B trong O(|A| + |B|).

    Bất biến: out[0..k) tăng ngặt và bằng A[0..i) hợp B[0..j); mọi phần tử của out[0..k)
    nhỏ hơn mọi phần tử chưa đọc của cả hai dãy.
    """
    out = np.empty(a.size + b.size, dtype=np.int32)
    i = j = k = 0
    while i < a.size and j < b.size:
        if a[i] == b[j]:
            out[k] = a[i]
            i += 1
            j += 1
        elif a[i] < b[j]:
            out[k] = a[i]
            i += 1
        else:
            out[k] = b[j]
            j += 1
        k += 1
    while i < a.size:
        out[k] = a[i]
        i += 1
        k += 1
    while j < b.size:
        out[k] = b[j]
        j += 1
        k += 1
    return out[:k].copy()


@njit(cache=True)
def difference_merge(a, b):
    """A trừ B trong O(|A| + |B|).

    Bất biến: out[0..k) tăng ngặt và bằng A[0..i) trừ B; mọi phần tử của B[0..j) nhỏ hơn
    mọi phần tử của A[i..).
    """
    out = np.empty(a.size, dtype=np.int32)
    j = k = 0
    for i in range(a.size):
        while j < b.size and b[j] < a[i]:
            j += 1
        if j == b.size or b[j] != a[i]:
            out[k] = a[i]
            k += 1
    return out[:k].copy()


@njit(cache=True)
def gallop_geq(b, start, x):
    """Chỉ số nhỏ nhất j >= start có b[j] >= x (bằng b.size nếu không có).

    Bước nhảy tăng gấp đôi 1, 2, 4, ... rồi tìm nhị phân trong đoạn cuối, nên tốn
    O(1 + log g) phép so sánh với g = j - start.
    """
    low = start
    high = start
    step = 1
    while high < b.size and b[high] < x:
        low = high + 1
        high += step
        step *= 2
    high = min(high, b.size)
    # Bất biến: b[start..low) < x và (high == b.size hoặc b[high] >= x).
    while low < high:
        mid = (low + high) >> 1
        if b[mid] < x:
            low = mid + 1
        else:
            high = mid
    return low


@njit(cache=True)
def intersect_gallop(a, b):
    """A giao B bằng tìm kiếm nhảy, O(|A| log(1 + |B|/|A|)); nên gọi với |A| <= |B|."""
    out = np.empty(min(a.size, b.size), dtype=np.int32)
    j = k = 0
    for i in range(a.size):
        j = gallop_geq(b, j, a[i])
        if j == b.size:
            break
        if b[j] == a[i]:
            out[k] = a[i]
            k += 1
            j += 1
    return out[:k].copy()


def intersect(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, str]:
    """Giao hai danh sách, tự chọn thuật toán; trả về (kết quả, tên thuật toán)."""
    if a.size > b.size:
        a, b = b, a
    if a.size * GALLOP_RATIO <= b.size:
        return intersect_gallop(a, b), "nhảy"
    return intersect_merge(a, b), "trộn"
