"""Dựng báo cáo docs/bao-cao.pdf và slide docs/trinh-bay.pdf từ các tệp Typst (không cần Internet).

    python docs/build.py

Số liệu được đọc từ experiments/results/, mã trích được đọc từ visearch/, hình lấy từ docs/hinh/.
Vì vậy đo lại hoặc sửa mã xong chỉ cần dựng lại, không phải chép tay con số nào.
"""

import sys
from pathlib import Path

import typst

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUTPUTS = {"bao-cao/chinh.typ": "bao-cao.pdf", "trinh-bay.typ": "trinh-bay.pdf"}
LABELLED = ROOT / "experiments" / "results" / "quality.json"  # chỉ có sau khi hai người gán nhãn xong


def main() -> None:
    # Typst không hỏi được một tệp có tồn tại hay không, nên cho nó biết từ ngoài.
    labelled = {"co-nhan": "1"} if LABELLED.exists() else {}
    for source, target in OUTPUTS.items():
        try:
            typst.compile(str(DOCS / source), output=str(DOCS / target), root=str(ROOT), sys_inputs=labelled)
        except typst.TypstError as error:
            sys.exit(f"Không dựng được docs/{target}:\n{error.diagnostic}")
        except OSError as error:  # Windows không cho ghi đè một tệp đang mở
            sys.exit(f"Không ghi được docs/{target}. Hãy đóng tệp này ở trình đọc PDF rồi chạy lại.\n{error}")
        print(f"Đã dựng docs/{target}")


if __name__ == "__main__":
    main()
