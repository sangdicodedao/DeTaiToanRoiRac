"""Vẽ các hình của báo cáo ra docs/hinh/*.png: biểu đồ đọc từ experiments/results/*.json và ba hình minh họa.

python experiments/plots.py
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
from matplotlib.font_manager import get_font_names
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter, NullLocator

FOLDER = ROOT / "docs" / "hinh"
BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"
INK, QUIET, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
WIDTH = 6.3  # inch, bằng bề ngang phần chữ của báo cáo
HALF = 0.48 * WIDTH  # hai hình đứng cạnh nhau

FONTS = [name for name in ("Segoe UI", "Inter", "DejaVu Sans") if name in get_font_names()]

plt.rcParams.update({
    "font.family": FONTS, "font.size": 9, "savefig.dpi": 300,
    "text.color": INK, "axes.labelcolor": QUIET, "axes.edgecolor": AXIS, "xtick.color": QUIET, "ytick.color": QUIET,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "lines.linewidth": 2, "lines.markersize": 5, "legend.frameon": False,
    "legend.labelcolor": INK,
})  # fmt: skip


def number(value: float, _: object = None) -> str:
    """1500 -> 1.500; 0.05 -> 0,05."""
    return f"{value:,.0f}".replace(",", ".") if value >= 1000 else f"{value:g}".replace(".", ",")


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


def figure(height: float, columns: int = 1, width: float = WIDTH) -> tuple[Any, Any]:
    return plt.subplots(1, columns, figsize=(width, height), layout="constrained")


def name_above(fig: Any, columns: int) -> None:
    """Tên các đường ở phía trên hình: hình nửa bề ngang không đủ chỗ ghi cạnh từng đường."""
    fig.legend(loc="outside upper left", ncols=columns, handlelength=1.2, columnspacing=1.2, borderaxespad=0.2)


def intersections() -> None:
    rows = load("lists")["intersection"]
    fig, (left, right) = figure(2.3, 2)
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
    fig, ax = figure(2.1)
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


def latencies() -> None:
    rows = load("latency")["library"]
    fig, ax = figure(2.5, width=HALF)
    ax.set(xscale="log", xlabel="thời gian một truy vấn (ms)", ylabel="tỷ lệ truy vấn đã xong")
    for name, key, color in (
        ("BM25", "xếp hạng BM25", ORANGE),
        ("BM25, gõ không dấu", "xếp hạng BM25, gõ không dấu", GREEN),
        ("Boole", "Boole, 10 kết quả đầu", BLUE),
    ):
        times = np.sort(rows[key]["times"])
        ax.step(times, np.arange(1, times.size + 1) / times.size, where="post", color=color, label=name)
    for limit in (10, 30):
        ax.axvline(limit, color=QUIET, linewidth=1, linestyle=(0, (3, 3)))
    log_axis(ax.xaxis, [0.1, 1, 10, 30, 100])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{100 * value:.0f}%"))
    ax.set_ylim(0, 1.02)
    name_above(fig, 2)
    write(fig, "do-tre")


def versus_lucene() -> None:
    rows = load("lucene")["systems"]
    fig, ax = figure(2.5, width=HALF)
    ax.set(xlabel="số âm tiết của truy vấn", ylabel="thời gian trung vị (ms)")
    for name, color in (("ViSearch", BLUE), ("Lucene qua Pyserini", ORANGE), ("Lucene trong JVM", GREEN)):
        words = rows[name]["by_words"]
        ax.plot([int(n) for n in words], list(words.values()), color=color, marker="o", markeredgecolor="white",
                markeredgewidth=1, clip_on=False, zorder=3, label=name)  # fmt: skip
    ax.yaxis.set_major_formatter(FuncFormatter(number))
    ax.set_ylim(0)
    name_above(fig, 2)
    write(fig, "lucene")


def canvas(height: float) -> tuple[Any, Any]:
    """Khung vẽ trống; tọa độ tính bằng point, gốc ở góc trên bên trái."""
    fig = plt.figure(figsize=(WIDTH, height / 72))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, 72 * WIDTH), ylim=(height, 0))
    ax.axis("off")
    return fig, ax


def arrow(ax: Axes, start: tuple[float, float], end: tuple[float, float]) -> None:
    line = {"arrowstyle": "-|>", "color": INK, "linewidth": 0.9, "shrinkA": 0, "shrinkB": 0}
    ax.annotate("", end, start, arrowprops=line)


LAYERS: tuple[tuple[str, tuple[tuple[str, str, int], ...], tuple[str, str]], ...] = (
    # (tên lớp, các thành phần kèm bề ngang, nơi chứa dữ liệu mà lớp ấy đọc ghi)
    ("Giao diện (static/): Vue 3, không cần bước dựng", (
        ("Tìm kiếm", "hỏi, xem cây,\nxem cách tính", 68), ("Đọc", "mở đúng\nchỗ khớp", 62),
        ("Tài liệu", "nạp, lọc,\nxóa", 62), ("Đánh giá", "gán nhãn,\nso hệ thống", 68),
        ("Quản trị", "dung lượng,\nthời gian", 64)), ("", "")),
    ("Dịch vụ (service/): FastAPI", (
        ("app", "REST, kiểm\nđầu vào", 62), ("loaders", "đọc PDF,\nDOCX, TXT", 64),
        ("library", "giữ kho khớp\nvới chỉ mục", 70), ("store", "các bảng\nSQLite", 58),
        ("evaluation", "chấm điểm\ntheo nhãn", 70)), ("documents.db", "văn bản,\ntruy vấn, nhãn")),
    ("Lõi (core/): chỉ dùng NumPy và Numba", (
        ("textproc", "chuẩn hóa,\ntách từ", 60), ("query, optimizer,\nevaluator", "truy vấn Boole", 80),
        ("ranking,\ntitles", "xếp hạng", 54), ("resolver,\nfuzzy", "biến thể", 54),
        ("segment, index,\nelias_fano", "chỉ mục nén", 76)), ("index/, titles/", "toàn văn\nvà tên bài")),
)  # fmt: skip


def block(ax: Axes, x: float, y: float, width: float, name: str, detail: str) -> None:
    """Một ô có tên và vài chữ nói việc của nó, căn giữa theo cả hai chiều."""
    ax.add_patch(Rectangle((x, y), width, 40, facecolor="white", edgecolor=AXIS))
    names = name.split("\n")
    lines = [*names, *detail.split("\n")]
    for k, line in enumerate(lines):
        at = y + 20 - 5 * len(lines) + 7.8 + 10 * k
        ax.text(x + width / 2, at, line, ha="center", fontsize=8, color=INK if k < len(names) else QUIET)


def layers() -> None:
    """Các thành phần của ba lớp và hai nơi chứa dữ liệu."""
    fig, ax = canvas(222)
    for k, (name, parts, (store, content)) in enumerate(LAYERS):
        top = 1 + 78 * k
        ax.add_patch(Rectangle((1, top), 352, 62, facecolor="#eef3f0", edgecolor=AXIS))
        ax.text(7, top + 11.5, name, weight="bold")
        x = 7.0
        for part, job, width in parts:
            block(ax, x, top + 17, width, part, job)
            x += width + 4
        if store:
            block(ax, 377, top + 17, 75, store, content)
            arrow(ax, (353, top + 37), (377, top + 37))
    for bottom, name in ((63, "HTTP, JSON"), (141, "lời gọi hàm")):
        arrow(ax, (177, bottom), (177, bottom + 16))
        ax.text(183, bottom + 11, name, color=QUIET, fontsize=8)
    write(fig, "kien-truc")


def elias_fano() -> None:
    """Dãy tám số trong [0; 44) tách thành phần thấp 2 bit và phần cao ghi trong xâu bit H."""
    values, low = (3, 4, 7, 13, 14, 15, 21, 43), 2
    places = [(value >> low) + i for i, value in enumerate(values)]
    rows = (
        ("$x_i$", [str(value) for value in values]),
        (r"phần cao $h_i=\lfloor x_i/4\rfloor$", [str(value >> low) for value in values]),
        ("phần thấp, 2 bit", [f"{value % 4:02b}" for value in values]),
        ("$p_i=h_i+i$", [str(place) for place in places]),
    )
    fig, ax = canvas(134)
    for k, (name, cells) in enumerate(rows):
        y = 10 + 18 * k
        ax.text(8, y, name, va="center")
        for i, cell in enumerate(cells):
            ax.text(148 + 40 * i, y, cell, ha="center", va="center", color=INK)
        ax.plot((8, 446), (y + 9, y + 9), color=GRID, linewidth=0.8)
    length, side = len(values) + (43 >> low), 20
    ax.text(8, 105, "$H$, 18 bit", va="center")
    for i in range(length):
        x, on = 86 + side * i, i in places
        ax.add_patch(Rectangle((x, 95), side, side, facecolor="#bcd6ea" if on else "white", edgecolor=AXIS))
        ax.text(x + side / 2, 105, str(int(on)), ha="center", va="center", weight="bold" if on else "normal")
        ax.text(x + side / 2, 123, str(i), ha="center", va="center", color=QUIET, fontsize=7.5)
    write(fig, "elias-fano")


def bk_tree() -> None:
    """Tìm "tưởng" với độ lệch 1/2; nhánh bị bỏ vẽ nét đứt."""
    fig, ax = canvas(124)
    nodes = {
        "trường": (230, 13, True), "trương": (100, 62, False), "tường": (230, 62, True), "tượng": (360, 62, True),
        "trưởng": (100, 111, False),
    }  # fmt: skip
    edges = (("trường", "trương", "½"), ("trường", "tường", "1"), ("trường", "tượng", "1,5"), ("trương", "trưởng", "½"))
    for start, end, name in edges:
        (x, y, _), (u, v, visited) = nodes[start], nodes[end]
        ax.plot((x, u), (y, v), zorder=1, color=INK if visited else AXIS, linewidth=1.1,
                linestyle="solid" if visited else (0, (4, 3)))  # fmt: skip
        ax.text((x + u) / 2, (y + v) / 2, name, ha="center", va="center", color=INK if visited else QUIET, zorder=2,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 2})  # fmt: skip
    for name, (x, y, visited) in nodes.items():
        found = name in ("tường", "tượng")
        ax.add_patch(Rectangle((x - 29, y - 11), 58, 22, facecolor="#bcd6ea" if found else "white",
                               edgecolor=QUIET if visited else AXIS, zorder=3))  # fmt: skip
        ax.text(x, y, name, ha="center", va="center", color=INK if visited else QUIET, zorder=4,
                weight="bold" if found else "normal")  # fmt: skip
    write(fig, "cay-bk")


def write(fig: Any, name: str) -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    fig.savefig(FOLDER / f"{name}.png", metadata={"Software": None})
    plt.close(fig)
    print(f"Đã vẽ docs/hinh/{name}.png")


FIGURES: tuple[tuple[str, Callable[[], None]], ...] = (  # (tệp kết quả cần có, hàm vẽ)
    ("lists", intersections),
    ("lists", densities),
    ("latency", latencies),
    ("lucene", versus_lucene),
)


def main() -> None:
    for draw in (layers, elias_fano, bk_tree):
        draw()
    for source, draw in FIGURES:
        if Path(RESULTS / f"{source}.json").exists():
            draw()
        else:
            print(f"Bỏ qua {draw.__name__}: chưa có results/{source}.json")


if __name__ == "__main__":
    main()
