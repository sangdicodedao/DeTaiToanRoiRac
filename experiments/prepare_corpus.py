"""Tải Wikipedia tiếng Việt, nạp vào kho SQLite rồi lập chỉ mục (N1, R4, R5).

Nguồn:     Wikipedia tiếng Việt, bản kết xuất 2023-11-01, do Wikimedia làm sạch và phát hành:
           https://huggingface.co/datasets/wikimedia/wikipedia (cấu hình 20231101.vi)
Giấy phép: CC BY-SA 3.0 và GFDL.

    python experiments/prepare_corpus.py --docs 100000

Lấy N bài đầu tiên của tệp có từ 300 ký tự trở lên, theo đúng thứ tự trong tệp, nên mọi lần
chạy cho cùng một kho. Cần thư viện pyarrow (requirements-dev.txt).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from visearch.service.library import Library  # noqa: E402
from visearch.service.store import Store  # noqa: E402

URL = "https://huggingface.co/datasets/wikimedia/wikipedia/resolve/main/20231101.vi/train-00000-of-00004.parquet"
SHA256 = "ec53cc9899be9287b10785c794745eeef94b2df52970ba2ebd1808bfa8d1599a"
PARQUET = ROOT / "data" / "raw" / "viwiki-20231101-00000.parquet"
MIN_CHARS = 300


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def download() -> None:
    """Tải tệp 278 MB nếu chưa có và đối chiếu mã băm do nguồn công bố."""
    if not PARQUET.exists():
        PARQUET.parent.mkdir(parents=True, exist_ok=True)
        partial = PARQUET.with_suffix(".part")
        print(f"Đang tải {URL}")
        urllib.request.urlretrieve(URL, partial)
        partial.replace(PARQUET)
    if file_sha256(PARQUET) != SHA256:
        sys.exit(f"Tệp {PARQUET} không khớp mã băm; hãy xóa và chạy lại.")


def articles(limit: int) -> Iterator[tuple[str, str, str]]:
    taken = 0
    for batch in pq.ParquetFile(PARQUET).iter_batches(batch_size=2000):
        columns = batch.to_pydict()
        for title, text, url in zip(columns["title"], columns["text"], columns["url"], strict=True):
            if len(text) >= MIN_CHARS:
                yield title, text, url
                taken += 1
                if taken == limit:
                    return


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--docs", type=int, default=100_000, help="số bài cần lấy")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "viwiki", help="thư mục dữ liệu")
    args = parser.parse_args()
    download()
    store = Store(args.out / "documents.db")
    if store.count():
        print(f"{args.out} đã có {store.count()} bài, không nạp lại.")
    else:
        print(f"Đã nạp {store.add_many(articles(args.docs))} bài vào {args.out}")
    store.close()

    print("Đang lập chỉ mục, mất vài phút…", flush=True)
    library = Library(args.out)  # tự lập chỉ mục cho những bài chưa có
    library.compact()
    print(f"Chỉ mục có {library.engine.index.snapshot.n_docs} bài, {library.index_sizes()['file_bytes'] / 1e6:.1f} MB")
    library.close()


if __name__ == "__main__":
    main()
