"""Vẽ các hình của báo cáo từ experiments/results/*.json ra docs/hinh/*.svg.

    python experiments/plots.py

Chữ được đổi thành nét vẽ nên hình trông giống nhau trên mọi máy.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
from common import RESULTS, ROOT, load

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter, NullLocator

FOLDER = ROOT / "docs" / "hinh"
BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"
INK, QUIET, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
WIDTH = 6.3  # inch, bằng bề ngang phần chữ của báo cáo

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9, "svg.fonttype": "path", "svg.hashsalt": "visearch",
    "text.color": INK, "axes.labelcolor": QUIET, "axes.edgecolor": AXIS, "xtick.color": QUIET, "ytick.color": QUIET,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "lines.linewidth": 2, "lines.markersize": 5, "legend.frameon": False,
    "legend.labelcolor": INK,
})  # fmt: skip


def number(value: float, _: object = None) -> str:
    """1500 -> 1 500; 0.05 -> 0,05."""
    text = f"{value:,.0f}" if value >= 1000 else f"{value:g}"
    return text.replace(",", "\u202f").replace(".", ",")


def log_axis(axis: Any, ticks: Sequence[float] | None = None, base: float = 10) -> None:
    axis.set_major_locator(LogLocator(base=base, numticks=12))
    if ticks is not None:
        axis.set_ticks(ticks)
    axis.set_major_formatter(FuncFormatter(number))
    axis.set_minor_locator(NullLocator())
    axis.set_minor_formatter(NullFormatter())


def label_ends(ax: Axes, lines: Sequence[tuple[str, Sequence[float], Sequence[float], str]]) -> None:
    """Vẽ các đường và ghi tên ngay cạnh điểm cuối của mỗi đường."""
    for name, x, y, color in lines:
        ax.plot(x, y, color=color, marker="o", markeredgecolor="white", markeredgewidth=1, clip_on=False, zorder=3)
        ax.annotate(name, (x[-1], y[-1]), xytext=(8, 0), textcoords="offset points", va="center", color=INK)


def figure(height: float, columns: int = 1) -> tuple[Any, Any]:
    return plt.subplots(1, columns, figsize=(WIDTH, height), layout="constrained")


def intersections() -> None:
    rows = load("lists")["intersection"]
    fig, (left, right) = figure(2.7, 2)
    ratio = [row["ratio"] for row in rows["synthetic"]]
    left.set(xscale="log", yscale="log", xlabel="|B| / |A|", title="Dãy ngẫu nhiên: thời gian (ms)")
    for name, key, color in (("trộn", "merge_ms", BLUE), ("nhảy", "gallop_ms", ORANGE)):
        label_ends(left, [(name, ratio, [row[key]["median"] for row in rows["synthetic"]], color)])
    right.set(xscale="log", yscale="log", xlabel="df(b) / df(a)", title="Cặp từ thật: trộn chậm hơn nhảy (lần)")
    ratio = [row["ratio"] for row in rows["real"]]
    low, middle, high = ([row["speedup"][name] for row in rows["real"]] for name in ("q1", "median", "q3"))
    right.fill_between(ratio, low, high, color=BLUE, alpha=0.18, linewidth=0)
    right.plot(ratio, middle, color=BLUE, marker="o", markeredgecolor="white", markeredgewidth=1)
    right.axhline(1, color=QUIET, linewidth=1)
    right.axvline(16, color=QUIET, linewidth=1, linestyle=(0, (3, 3)))
    right.annotate(
        "ngưỡng 16 đang dùng", (16, right.get_ylim()[1]), xytext=(4, -8), textcoords="offset points", color=QUIET
    )
    for ax in (left, right):
        log_axis(ax.xaxis, [1, 4, 16, 64, 256, 1024, 4096])
        log_axis(ax.yaxis)
        ax.margins(x=0.12)
    write(fig, "giao-danh-sach")


def densities() -> None:
    rows = load("lists")["bitset"]["rows"]
    fig, ax = figure(2.8)
    density = [row["density"] for row in rows]
    ax.set(xscale="log", yscale="log", xlabel="mật độ |A| / |D|", ylabel="thời gian giao hai tập (µs)")
    label_ends(ax, [
        (name, density, [1000 * row["giao"][key]["median"] for row in rows], color)
        for name, key, color in (
            ("danh sách", "list_ms", BLUE),
            ("xâu bit rồi đổi\nvề danh sách", "bitset_to_list_ms", GREEN),
            ("xâu bit", "bitset_ms", ORANGE),
        )
    ])  # fmt: skip
    ax.xaxis.set_major_locator(LogLocator(base=2, numticks=20))
    ax.set_xticks(density[::2] if len(density) % 2 else density[1::2])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"1/{round(1 / value)}"))
    ax.xaxis.set_minor_locator(NullLocator())
    log_axis(ax.yaxis)
    ax.margins(x=0.03)
    write(fig, "mat-do")


def compression() -> None:
    # Danh sách dưới 10 phần tử chỉ có trong bảng của báo cáo: phần đầu tệp của Roaring lấn át mọi cột khác.
    rows = [row for row in load("lists")["compression"]["groups"] if row["from"] >= 10]
    fig, ax = figure(2.7)
    places = np.arange(len(rows))
    for shift, (name, key, color) in enumerate(
        (("Elias–Fano", "elias_fano", BLUE), ("VByte", "vbyte", ORANGE), ("Roaring", "roaring", GREEN))
    ):
        values = [row["bits_per_posting"][key] for row in rows]
        bars = ax.bar(places + (shift - 1) * 0.27, values, 0.25, color=color, label=name)
        ax.bar_label(bars, [f"{value:.1f}".replace(".", ",") for value in values], padding=2, color=INK, fontsize=8)
    for place, row in zip(places, rows, strict=True):
        floor = row["bits_per_posting"]["entropy"]
        ax.plot([place - 0.41, place + 0.41], [floor, floor], color=INK, linewidth=1.2,
                label="cận dưới ⌈log₂ C(u, n)⌉ / n" if place == 0 else None)  # fmt: skip
    ax.set(ylabel="bit mỗi phần tử", xlabel="số tài liệu chứa từ (df)")
    names = [f"{number(row['from'])} đến {number(row['to'])}" for row in rows[:-1]]
    ax.set_xticks(places, [*names, f"từ {number(rows[-1]['from'])} trở lên"])
    ax.grid(axis="x", visible=False)
    ax.legend(ncols=4, loc="lower center", bbox_to_anchor=(0.5, 1), handlelength=1.2, columnspacing=1.4)
    write(fig, "nen")


def latencies() -> None:
    rows = load("latency")["library"]
    fig, ax = figure(2.8)
    ax.set(xscale="log", xlabel="thời gian một truy vấn (ms), 100 000 văn bản", ylabel="tỷ lệ truy vấn xong trước đó")
    for name, key, color, at in (
        ("Boole", "Boole, 10 kết quả đầu", BLUE, 0.35),
        ("xếp hạng BM25", "xếp hạng BM25", ORANGE, 0.72),
    ):
        times = np.sort(rows[key]["times"])
        share = np.arange(1, times.size + 1) / times.size
        ax.step(times, share, where="post", color=color, label=name)
        here = int(at * times.size)
        ax.annotate(name, (times[here], share[here]), xytext=(9, -3), textcoords="offset points", color=INK)
    for limit, name in ((10, "mức cho phép của Boole"), (30, "của xếp hạng")):
        ax.axvline(limit, color=QUIET, linewidth=1, linestyle=(0, (3, 3)))
        ax.annotate(
            name, (limit, 0.02), xytext=(-4, 0), textcoords="offset points", rotation=90, ha="right", color=QUIET
        )
    log_axis(ax.xaxis, [0.01, 0.1, 1, 10, 30, 100])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{100 * value:.0f}%"))
    ax.set_ylim(0, 1.02)
    write(fig, "do-tre")


def versus_lucene() -> None:
    rows = load("lucene")["systems"]
    fig, ax = figure(2.8)
    ax.set(xlabel="số âm tiết của truy vấn", ylabel="thời gian trung vị (ms)")
    label_ends(ax, [
        (name, [int(n) for n in rows[name]["by_words"]], list(rows[name]["by_words"].values()), color)
        for name, color in (("ViSearch", BLUE), ("Lucene qua Pyserini", ORANGE), ("Lucene trong JVM", GREEN))
    ])  # fmt: skip
    ax.yaxis.set_major_formatter(FuncFormatter(number))
    ax.set_ylim(0)
    ax.margins(x=0.03)
    write(fig, "lucene")


def growth() -> None:
    steps = load("updates")["build"]["steps"]
    fig, ax = figure(2.6)
    ax.set(xlabel="triệu âm tiết đã nạp", ylabel="tổng thời gian (giây)")
    tokens = [0, *(row["tokens"] / 1e6 for row in steps)]
    seconds = [0, *(row["seconds"] for row in steps)]
    ax.plot(
        tokens, seconds, color=BLUE, marker="o", markeredgecolor="white", markeredgewidth=1, clip_on=False, zorder=3
    )
    for row in (steps[0], steps[4], steps[-1]):
        ax.annotate(f"{number(row['documents'])} văn bản", (row["tokens"] / 1e6, row["seconds"]), xytext=(-8, 6),
                    textcoords="offset points", ha="right", color=INK)  # fmt: skip
    ax.set(xlim=0, ylim=0)
    write(fig, "lap-chi-muc")


def write(fig: Any, name: str) -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    fig.savefig(FOLDER / f"{name}.svg", metadata={"Date": None})
    plt.close(fig)
    print(f"Đã vẽ docs/hinh/{name}.svg")


FIGURES: tuple[tuple[str, Callable[[], None]], ...] = (
    ("lists", intersections),
    ("lists", densities),
    ("lists", compression),
    ("latency", latencies),
    ("lucene", versus_lucene),
    ("updates", growth),
)


def main() -> None:
    for source, draw in FIGURES:
        if Path(RESULTS / f"{source}.json").exists():
            draw()
        else:
            print(f"Bỏ qua {draw.__name__}: chưa có results/{source}.json")


if __name__ == "__main__":
    main()
