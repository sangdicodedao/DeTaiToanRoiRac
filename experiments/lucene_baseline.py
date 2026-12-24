"""Mốc đối chứng Lucene, gọi qua Pyserini: cùng bộ tách âm tiết, cùng tham số BM25 với ViSearch.

Dựng môi trường riêng (không dùng chung với môi trường của dự án):

    1. Giải nén JDK 21 bản portable (https://adoptium.net) rồi đặt JAVA_HOME trỏ tới thư mục đó.
    2. python -m venv D:\\lucene-env
    3. D:\\lucene-env\\Scripts\\python -m pip install --no-deps pyserini==2.5.0 pyjnius==1.9.0

Môi trường phải nằm ở đường dẫn không dấu: pyjnius không nạp được tệp jar trong thư mục như "toán".
Kho tài liệu, chỉ mục và chính script này thì nằm ở đâu cũng được.

--no-deps là cố ý: Pyserini khai báo cả torch và transformers (hàng GB) cho phần tìm kiếm bằng
vectơ, và mô-đun pyserini.search.lucene nạp chúng ngay khi import. Script không import mô-đun đó mà
lấy thẳng lớp Java SimpleSearcher qua pyserini.pyclass; LuceneSearcher của Pyserini chỉ là lớp bọc
mỏng quanh chính lớp này. Không có gói đã cài nào bị sửa hay giả lập.

Chạy, với python là của môi trường vừa dựng:

    python -X utf8 experiments/lucene_baseline.py build  --data data/viwiki --index D:\\lucene-index
    python -X utf8 experiments/lucene_baseline.py check  --data data/viwiki --index D:\\lucene-index \\
        --queries queries.json
    python -X utf8 experiments/lucene_baseline.py search --index D:\\lucene-index \\
        --queries queries.json --out lucene.json -k 10 --repeat 5

queries.json là danh sách {"id": số, "terms": [âm tiết, ...]}, các âm tiết lấy từ tokenize(). Từ lặp
trong một truy vấn chỉ tính một lần, như ViSearch. Kho hoặc bộ tách âm tiết thay đổi thì phải build
lại; check so từng âm tiết ở từng vị trí với kho nên sẽ báo lỗi nếu chỉ mục đã cũ.

Tệp kết quả có hai thời gian cho mỗi truy vấn, đều dùng một luồng:

* jvm_ms:      chỉ IndexSearcher.search, bấm giờ trong JVM. Đây là mốc chặt nhất.
* pyserini_ms: từ danh sách từ trong Python tới danh sách (mã, điểm) trong Python, tức gồm cả phân
               tích truy vấn, đọc mã tài liệu và cầu nối Python-Java.

Khi đo chính thức:

* Đo lúc máy rảnh, xen kẽ vài lượt Lucene với ViSearch. Cùng chỉ mục và cùng 20 truy vấn, trung vị của
  Lucene là 0,15 ms lúc máy rảnh nhưng 0,4 ms khi có việc khác chạy. Trường cpu_load trong tệp kết quả
  là tải trung bình của cả máy trong lúc đo (từ 0 tới 1); một luồng trên 8 CPU lô-gic chỉ chiếm 0,125.
* Đừng giảm --warmup: nếu chỉ làm nóng một lượt thì trung vị đó là 1,07 ms, vì JVM chưa biên dịch xong.
* Chạy ViSearch với Options(fold=False, titles=False) và chỉ mục đã compact(), như run_lucene.py: Lucene
  không tìm không dấu, không cộng điểm tên bài, và ở đây chỉ có một đoạn.

Điểm của Lucene khác điểm của ViSearch ở ba chỗ:

* không có thừa số (k1 + 1): mọi điểm nhỏ hơn 2,2 lần, thứ hạng không đổi;
* |d| bị nén còn một byte: đúng tới 40, lớn hơn thì bị làm tròn xuống, lệch chưa tới 1/9;
* tính bằng số thực 32 bit. Khi hòa điểm, JVM xếp docID nhỏ trước như ViSearch, còn Anserini so mã
  tài liệu như chuỗi ("10" trước "9"), làm tròn điểm tới 0,0001 và trừ 0,000001 cho mỗi bậc hòa.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import math
import os
import platform
import sqlite3
import statistics
import subprocess
import sys
import threading
import time
import unicodedata
from collections import Counter
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path
from types import ModuleType
from typing import Any

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # script chỉ ghi vào các thư mục nhận qua tham số

# Dùng chính bộ tách âm tiết và hàm ghép văn bản của ViSearch, không phải bản sao. Hai mô-đun đó chỉ
# cần thư viện chuẩn, nhưng visearch/core/__init__.py lại cần Numba, thứ không có trong môi trường này.
# Vì vậy đặt sẵn các gói rỗng trỏ vào đúng thư mục thật: Python nạp được mô-đun mà bỏ qua __init__.py.
for _name in ("core", "service"):
    _package = ModuleType(f"visearch.{_name}")
    _package.__path__ = [str(HERE.parent / "visearch" / _name)]
    sys.modules[_package.__name__] = _package
sys.path.insert(0, str(HERE.parent))

from visearch.core.textproc import canonical, tokenize  # noqa: E402
from visearch.service.store import indexed_text  # noqa: E402

K1, B = 1.2, 0.75  # như visearch.core.segment

# Đúng các cờ mà pyserini._jvm bật, để hai phép đo dùng cùng bộ giải nén SIMD của Lucene.
JVM_FLAGS = ["--add-modules=jdk.incubator.vector", "--enable-native-access=ALL-UNNAMED"]

# Đuôi tệp của Lucene theo vai trò. Bốn nhóm đầu ứng với những gì ViSearch cũng phải lưu.
PARTS = {
    "docs_freqs": ("doc", "psm"),
    "positions": ("pos",),
    "dictionary": ("tim", "tip", "tmd"),
    "norms": ("nvd", "nvm"),
    "external_ids": ("fdt", "fdx", "fdm", "dvd", "dvm", "dvs"),
}


def open_corpus(folder: Path) -> sqlite3.Connection:
    """Mở kho chỉ để đọc. Không dùng lớp Store vì nó tự bổ sung bảng và chỉ mục, tức là ghi vào kho."""
    path = (folder / "documents.db").resolve()
    if not path.exists():
        sys.exit(f"Không thấy {path}")
    corpus = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    if corpus.execute("SELECT 1 FROM documents LIMIT 1").fetchone() is None:
        sys.exit(f"{path} không có tài liệu nào")
    return corpus


def iter_texts(corpus: sqlite3.Connection) -> Iterator[tuple[int, str]]:
    """Như Store.iter_texts: (mã, văn bản được lập chỉ mục) theo mã tăng dần."""
    for doc_id, title, text in corpus.execute("SELECT id, title, text FROM documents ORDER BY id"):
        yield doc_id, indexed_text(title, text)


def java(*flags: str) -> list[str]:
    """Dòng lệnh chạy LuceneBench.java với đúng tệp jar (Anserini kèm Lucene) của Pyserini."""
    program = Path(os.environ.get("JAVA_HOME", "")) / "bin" / ("java.exe" if os.name == "nt" else "java")
    if not program.is_file():
        sys.exit("Hãy đặt JAVA_HOME trỏ tới thư mục JDK 21, nơi có bin/java.")
    spec = importlib.util.find_spec("pyserini")
    if spec is None or spec.origin is None:
        sys.exit("Chưa cài Pyserini; xem phần đầu tệp này.")
    [jar] = Path(spec.origin).parent.glob("resources/jars/anserini-*-fatjar.jar")
    if not str(jar).isascii():
        sys.exit(f"Hãy dựng môi trường Lucene ở đường dẫn không dấu; hiện nó ở {jar.parent}")
    # Không đặt stderr.encoding thì trên Windows, thông báo lỗi tiếng Việt của Java mất dấu.
    encoding = "-Dstderr.encoding=UTF-8"
    return [str(program), *flags, *JVM_FLAGS, encoding, "-cp", str(jar), "LuceneBench.java"]


def request(command: str, index: Path, **options: Any) -> bytes:
    return json.dumps({"command": command, "index": str(index.resolve()), **options}).encode() + b"\n"


def bench(command: str, index: Path, **options: Any) -> bytes:
    """Gửi một yêu cầu tới LuceneBench.java, chạy trong tiến trình riêng, và trả về stdout."""
    if not any(index.glob("segments_*")):
        sys.exit(f"Không có chỉ mục Lucene trong {index}; hãy chạy build trước.")
    process = subprocess.run(java(), cwd=HERE, input=request(command, index, **options), capture_output=True)
    if process.returncode:
        sys.exit(process.stderr.decode("utf-8", errors="replace"))
    return process.stdout


def send_corpus(command: str, corpus: sqlite3.Connection, index: Path) -> Iterator[list[str]]:
    """Tách âm tiết cả kho rồi truyền thẳng cho Java, không có tệp trung gian.

    Trả về lần lượt danh sách âm tiết của từng tài liệu để bên gọi đếm.
    """
    pipe = subprocess.PIPE
    process = subprocess.Popen(java("-Xmx2g"), cwd=HERE, stdin=pipe, stdout=pipe, stderr=subprocess.STDOUT)
    assert process.stdin is not None
    # Luồng riêng đọc thông báo của Java. Không có nó thì một lỗi dài hơn bộ đệm của ống (4 KB trên
    # Windows) làm Java đứng chờ người đọc, còn Python đứng chờ Java nhận tiếp tài liệu.
    messages: list[bytes] = []
    reader = threading.Thread(target=messages.extend, args=[process.stdout], daemon=True)
    reader.start()
    with suppress(OSError), process.stdin as stdin:  # Java dừng vì lỗi thì ống đóng giữa chừng
        stdin.write(request(command, index))
        for doc_id, text in iter_texts(corpus):
            tokens = tokenize(text)
            stdin.write(f"{doc_id}\t{' '.join(tokens)}\n".encode())
            yield tokens
        stdin.write(b"\n")  # dòng trống báo đã đủ tài liệu
    reader.join()
    if process.wait():
        sys.exit(b"".join(messages).decode("utf-8", errors="replace"))


# --------------------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------------------


def index_bytes(files: dict[str, int]) -> dict[str, Any]:
    """Kích thước chỉ mục theo đuôi tệp và theo vai trò, tính bằng byte."""
    extensions: Counter[str] = Counter()
    for name, size in files.items():
        extensions[Path(name).suffix[1:] or name.split("_")[0]] += size
    parts = {name: sum(extensions[e] for e in group) for name, group in PARTS.items()}
    parts["metadata"] = extensions.total() - sum(parts.values())
    return {
        "total": extensions.total(),
        "comparable": sum(parts[name] for name in ("docs_freqs", "positions", "dictionary", "norms")),
        "parts": parts,
        "extensions": dict(extensions.most_common()),
    }


def build(args: argparse.Namespace) -> None:
    """Lập chỉ mục cả kho rồi kiểm tra nhanh số tài liệu, số âm tiết và những gì chỉ mục lưu."""
    n_docs = n_tokens = 0
    started = time.perf_counter()
    for tokens in send_corpus("index", open_corpus(args.data), args.index):
        n_docs += 1
        n_tokens += len(tokens)
    seconds = time.perf_counter() - started
    print(f"Đã tách từ và lập chỉ mục {n_docs} tài liệu, {n_tokens} âm tiết trong {seconds:.0f} giây")

    stats = json.loads(bench("stats", args.index))
    contents = stats["fields"]["contents"]
    if (stats["n_docs"], stats["n_tokens"]) != (n_docs, n_tokens):
        sys.exit(f"Lucene đếm khác: {stats}")
    if stats["stored_fields"] != ["id"] or contents["term_vectors"] or not contents["norms"]:
        sys.exit(f"Chỉ mục lưu sai thành phần: {stats}")
    sizes = index_bytes(stats.pop("files"))
    print(json.dumps({"stats": stats, "bytes": sizes}, indent=1))


# --------------------------------------------------------------------------------------
# search
# --------------------------------------------------------------------------------------


def is_token(term: str) -> bool:
    """Từ này có thể do tokenize() sinh ra hay không.

    Không thể đòi tokenize(term) == [term]: "İ" viết thường thành "i" kèm một dấu chấm tổ hợp, và
    tách lại lần nữa thì từ bị cắt ở dấu chấm đó.
    """
    letters = all(char.isalnum() or unicodedata.combining(char) for char in term)
    return term != "" and letters and canonical(term) == term


def load_queries(path: Path) -> list[dict[str, Any]]:
    """Đọc bộ truy vấn và bỏ từ lặp.

    SearchEngine.ranked coi truy vấn là tập từ, còn Lucene cộng dồn từ lặp; bỏ từ lặp ở đây để hai
    bên tính cùng một tổng.
    """
    queries = []
    for row in json.loads(path.read_text(encoding="utf-8")):
        if not all(map(is_token, row["terms"])):
            sys.exit(f"Truy vấn {row['id']} có từ chưa qua tokenize(): {row['terms']}")
        queries.append({"id": row["id"], "terms": list(dict.fromkeys(row["terms"]))})
    return queries


def search_pyserini(
    index: Path, queries: list[list[str]], k: int, repeat: int, warmup: float
) -> tuple[int, list[dict[str, Any]]]:
    """Đo qua Pyserini. Trả về (số lượt làm nóng, thời gian và kết quả của từng truy vấn)."""
    from pyserini.pyclass import autoclass  # type: ignore[import-not-found]  # khởi động JVM

    searcher = autoclass("io.anserini.search.SimpleSearcher")(str(index.resolve()))
    searcher.set_analyzer(autoclass("org.apache.lucene.analysis.core.WhitespaceAnalyzer")())
    searcher.set_bm25(K1, B)

    def run(terms: list[str]) -> list[tuple[int, float]]:
        return [(int(hit.docid), hit.score) for hit in searcher.search(" ".join(terms), k)]

    passes = 0
    started = time.perf_counter()
    while passes == 0 or time.perf_counter() - started < warmup:
        for terms in queries:
            run(terms)
        passes += 1

    nanos: list[list[int]] = [[] for _ in queries]
    results: list[list[tuple[int, float]]] = [[] for _ in queries]
    for _ in range(repeat):
        for i, terms in enumerate(queries):
            start = time.perf_counter_ns()
            results[i] = run(terms)
            nanos[i].append(time.perf_counter_ns() - start)
    return passes, [
        {"nanos": times, "docs": [doc for doc, _ in hits], "scores": [score for _, score in hits]}
        for times, hits in zip(nanos, results, strict=True)
    ]


def summarize(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "median": statistics.median(ordered),
        "mean": statistics.fmean(ordered),
        "p95": ordered[math.ceil(0.95 * len(ordered)) - 1],
        "max": ordered[-1],
    }


def cpu_name() -> str:
    if sys.platform == "win32":
        import winreg

        path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            return str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
    return platform.processor() or platform.machine()


def search(args: argparse.Namespace) -> None:
    args.out.parent.mkdir(parents=True, exist_ok=True)
    queries = load_queries(args.queries)
    terms = [query["terms"] for query in queries]
    stats = json.loads(bench("stats", args.index))
    passes, bridged = search_pyserini(args.index, terms, args.k, args.repeat, args.warmup)
    settings = {"k1": K1, "b": B, "k": args.k, "repeat": args.repeat, "warmup_seconds": args.warmup}
    native = json.loads(bench("search", args.index, queries=terms, **settings))

    rows = [
        {
            **query,
            "docs": b["docs"],
            "scores": b["scores"],
            "total_hits": b["total_hits"],
            "total_hits_exact": b["total_hits_exact"],
            "jvm_ms": statistics.median(b["nanos"]) / 1e6,
            "pyserini_docs": a["docs"],
            "pyserini_scores": a["scores"],
            "pyserini_ms": statistics.median(a["nanos"]) / 1e6,
        }
        for query, a, b in zip(queries, bridged, native["queries"], strict=True)
    ]
    summary = {
        "n_queries": len(rows),
        "cpu_load": native["cpu_load"],
        "jvm_ms": summarize([row["jvm_ms"] for row in rows]),
        "pyserini_ms": summarize([row["pyserini_ms"] for row in rows]),
        "same_ranking": sum(row["docs"] == row["pyserini_docs"] for row in rows),
    }
    result = {
        "machine": {
            "cpu": cpu_name(),
            "logical_cpus": os.cpu_count(),
            "ram_bytes": native["ram_bytes"],
            "os": platform.platform(),
        },
        "versions": {
            "lucene": stats["lucene"],
            "codec": stats["codec"],
            "java": native["java"],
            "jvm": native["jvm"],
            "pyserini": importlib.metadata.version("pyserini"),
            "pyjnius": importlib.metadata.version("pyjnius"),
            "python": platform.python_version(),
        },
        "similarity": native["similarity"],
        "settings": {
            **settings,
            "threads": 1,
            "query_cache": False,
            "total_hits_threshold": native["total_hits_threshold"],
            "warmup_passes": {"jvm": native["warmup_passes"], "pyserini": passes},
        },
        "collection": {key: stats[key] for key in ("n_docs", "avgdl", "n_terms", "n_postings", "n_tokens")},
        "bytes": index_bytes(stats["files"]),
        "summary": summary,
        "queries": rows,
    }
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


# --------------------------------------------------------------------------------------
# check
# --------------------------------------------------------------------------------------


def lucene_length(length: int) -> int:
    """|d| sau khi Lucene nén còn một byte (SmallFloat.intToByte4 rồi byte4ToInt).

    Phần vượt quá 24 chỉ còn 4 bit có nghĩa, các bit sau bị bỏ.
    """
    rest = max(length - 24, 0)
    shift = max(rest.bit_length() - 4, 0)
    return length - rest + (rest >> shift << shift)


def check(args: argparse.Namespace) -> None:
    """Đối chiếu chỉ mục Lucene với kho: từng âm tiết ở từng vị trí, df và cf của mọi từ, điểm BM25."""
    queries = load_queries(args.queries)
    corpus = open_corpus(args.data)
    stats = json.loads(bench("stats", args.index))
    doc_freq: Counter[str] = Counter()
    total_freq: Counter[str] = Counter()
    n_docs = n_empty = 0
    for tokens in send_corpus("compare", corpus, args.index):
        counts = Counter(tokens)
        doc_freq.update(counts.keys())
        total_freq.update(counts)
        n_docs += 1
        n_empty += not tokens
    n = n_docs - n_empty  # Lucene không tính tài liệu rỗng vào N và avgdl
    avgdl = total_freq.total() / n

    lucene: dict[str, tuple[int, int]] = {}
    for line in bench("terms", args.index).decode().split("\n")[:-1]:
        term, df, cf = line.split("\t")
        lucene[term] = int(df), int(cf)
    wrong = [term for term in doc_freq.keys() | lucene.keys() if lucene.get(term) != (doc_freq[term], total_freq[term])]
    print(f"Trùng từng âm tiết ở từng vị trí: {n_docs} tài liệu, {total_freq.total()} âm tiết")
    if n_empty:
        print(f"{n_empty} tài liệu không có âm tiết nào: ViSearch tính vào N và avgdl, Lucene thì không")
    print(f"Số tài liệu: đếm lại {n_docs}, Lucene {stats['n_docs']}")
    print(f"Thứ tự nội bộ trùng thứ tự docID: {stats['ids_ascending']}")
    print(f"Số từ: đếm lại {len(doc_freq)}, Lucene {len(lucene)}; số từ lệch df hoặc cf: {len(wrong)}")
    print("20 từ có hạng cách đều theo thang logarit (df, cf đếm lại | df, cf của Lucene):")
    ranked = sorted(doc_freq, key=lambda t: (-doc_freq[t], t))
    for i in range(20):
        term = ranked[round(len(ranked) ** (i / 19)) - 1]
        print(f"  {term}: {doc_freq[term]}, {total_freq[term]} | {lucene.get(term)}")

    def bm25(terms: list[str], counts: Counter[str], length: int) -> float:
        norm = K1 * (1 - B + B * length / avgdl)
        return sum(
            math.log(1 + (n - doc_freq[t] + 0.5) / (doc_freq[t] + 0.5)) * counts[t] / (counts[t] + norm) for t in terms
        )

    settings = {"k1": K1, "b": B, "k": 10, "repeat": 1, "warmup_seconds": 0}
    found = json.loads(bench("search", args.index, queries=[q["terms"] for q in queries], **settings))
    error = exact_error = 0.0
    n_scores = 0
    print("Điểm của kết quả đầu ở 20 truy vấn đầu (Lucene | công thức, |d| nén | công thức, |d| thật):")
    for number, (query, row) in enumerate(zip(queries, found["queries"], strict=True)):
        for rank, (doc, score) in enumerate(zip(row["docs"], row["scores"], strict=True)):
            found_row = corpus.execute("SELECT title, text FROM documents WHERE id = ?", (doc,)).fetchone()
            counts = Counter(tokenize(indexed_text(*found_row)))
            length = counts.total()
            expected = bm25(query["terms"], counts, lucene_length(length))
            exact = bm25(query["terms"], counts, length)
            error = max(error, abs(expected / score - 1))
            exact_error = max(exact_error, abs(exact / score - 1))
            n_scores += 1
            if rank == 0 and number < 20:
                print(
                    f"  truy vấn {query['id']}, tài liệu {doc}, |d| = {length} nén thành"
                    f" {lucene_length(length)}: {score:.6f} | {expected:.6f} | {exact:.6f}"
                )
    print(f"Sai số tương đối lớn nhất trên {n_scores} điểm:")
    print(f"  {error:.1e} khi công thức dùng |d| nén, {exact_error:.1e} khi dùng |d| thật")
    # Điểm của Lucene là số thực 32 bit: từ xuất hiện một lần trong bài dài nhất kho bị lệch tới 3,4e-6.
    if wrong or stats["n_docs"] != n_docs or not stats["ids_ascending"] or error > 1e-5:
        sys.exit(f"KHÔNG KHỚP. Các từ lệch df hoặc cf: {wrong[:10]}")
    print("Khớp hoàn toàn.")


def positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("phải là số nguyên dương")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("build", help="lập chỉ mục Lucene từ kho tài liệu")
    command.add_argument("--data", type=Path, required=True, help="thư mục chứa documents.db")
    command.add_argument("--index", type=Path, required=True, help="thư mục chỉ mục Lucene")
    command.set_defaults(run=build)

    command = commands.add_parser("check", help="đối chiếu chỉ mục với kho tài liệu")
    command.add_argument("--data", type=Path, required=True, help="thư mục chứa documents.db")
    command.add_argument("--index", type=Path, required=True, help="thư mục chỉ mục Lucene")
    command.add_argument("--queries", type=Path, required=True, help="tệp JSON các truy vấn")
    command.set_defaults(run=check)

    command = commands.add_parser("search", help="chạy bộ truy vấn và đo thời gian")
    command.add_argument("--index", type=Path, required=True, help="thư mục chỉ mục Lucene")
    command.add_argument("--queries", type=Path, required=True, help="tệp JSON các truy vấn")
    command.add_argument("--out", type=Path, required=True, help="tệp JSON kết quả")
    command.add_argument("-k", type=positive, default=10, help="số kết quả mỗi truy vấn")
    command.add_argument("--repeat", type=positive, default=5, help="số lượt đo; mỗi truy vấn lấy trung vị")
    command.add_argument("--warmup", type=float, default=5.0, help="số giây làm nóng, ít nhất một lượt")
    command.set_defaults(run=search)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
