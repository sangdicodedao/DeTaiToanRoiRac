"""Dựng báo cáo docs/bao-cao.pdf từ các tệp Typst trong docs/bao-cao/ (không cần Internet).

    python docs/build.py

Số liệu trong báo cáo được đọc từ experiments/results/, mã trích được đọc từ visearch/, hình lấy từ docs/hinh/.
Vì vậy đo lại hoặc sửa mã xong chỉ cần dựng lại, không phải chép tay con số nào.
"""

import sys
from pathlib import Path

import typst

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "bao-cao" / "chinh.typ"
TARGET = ROOT / "docs" / "bao-cao.pdf"


def main() -> None:
    try:
        typst.compile(str(SOURCE), output=str(TARGET), root=str(ROOT))
    except typst.TypstError as error:
        sys.exit(f"Không dựng được báo cáo:\n{error.diagnostic}")
    print(f"Đã dựng {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
