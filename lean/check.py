"""Kiểm phần Lean (M6): dựng mọi chứng minh, rồi xem từng định lý chính dựa trên những tiên đề nào.

    python lean/check.py        (cần lake trong PATH; cài bằng elan, xem README)

Một chỗ ``sorry`` hiện ra thành tiên đề ``sorryAx``, nên không thể lọt qua phép kiểm này.
"""

import re
import subprocess
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
AUDIT = FOLDER / "ViSearch" / "Audit.lean"
ALLOWED = {"propext", "Quot.sound", "Classical.choice"}  # ba tiên đề chuẩn của Lean 4
REPORT = re.compile(r"'([^']+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)")


def run(*command: str) -> str:
    done = subprocess.run(command, cwd=FOLDER, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
    if done.returncode:
        sys.exit(f"{' '.join(command)} báo lỗi:\n{done.stdout}")
    return done.stdout


def main() -> None:
    run("lake", "build", "--wfail")
    found = REPORT.findall(run("lake", "env", "lean", str(AUDIT.relative_to(FOLDER))))
    asked = AUDIT.read_text(encoding="utf-8").count("\n#print axioms ")
    if len(found) != asked:
        sys.exit(f"Audit.lean hỏi {asked} định lý nhưng chỉ đọc được {len(found)} câu trả lời.")
    for name, axioms in found:
        used = {axiom.strip() for axiom in axioms.split(",") if axiom.strip()}
        print(f"{name}: {', '.join(sorted(used)) or 'không cần tiên đề nào'}")
        if used - ALLOWED:
            sys.exit(f"{name} dựa vào tiên đề không được phép: {', '.join(sorted(used - ALLOWED))}")
    print(f"Cả {asked} định lý đều được chứng minh trọn vẹn.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
