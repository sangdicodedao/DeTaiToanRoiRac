// Biên dịch sẵn mã Python bằng chính Pyodide, để trình duyệt không phải làm lại việc này mỗi lần mở trang.
//
//     node compile.mjs <thư mục của Pyodide> <thư mục mã>
//
// Mỗi tệp .py được thay bằng tệp .pyc cùng tên.

import path from "node:path";
import { pathToFileURL } from "node:url";

const [runtime, code] = process.argv.slice(2).map((name) => path.resolve(name));
const { loadPyodide } = await import(pathToFileURL(path.join(runtime, "pyodide.mjs")));
const python = await loadPyodide();
python.mountNodeFS("/code", code);
python.runPython(`
import compileall, re
from pathlib import Path

kept = re.compile("anyio/__init__.py$")  # tệp này dò chính các biến của nó, dịch sẵn thì hỏng
assert compileall.compile_dir("/code", maxlevels=20, quiet=1, legacy=True, optimize=2, rx=kept)
for path in Path("/code").rglob("*.pyc"):
    path.with_suffix(".py").unlink()
`);
