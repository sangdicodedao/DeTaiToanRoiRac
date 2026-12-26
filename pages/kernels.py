"""Dịch các hàm ``@njit`` của lõi và của ``remote.py`` sang WebAssembly, để bản trực tuyến tính nhanh gần bằng bản cài.

    python pages/kernels.py dist/kernels.wasm

Trình duyệt không chạy được Numba, nhưng chạy được WebAssembly, một trong những đích của LLVM, bộ dịch mà Numba
dùng. Tệp này để Numba dịch mã Python sang mã trung gian của LLVM như thường lệ, rồi bảo chính LLVM ấy sinh mã
WebAssembly thay cho mã máy. Nhờ vậy hai bản chạy cùng một mã nguồn và không cần thêm trình biên dịch nào.

Hàm của Numba nhận từng mảng dưới dạng nhiều con trỏ và số, WebAssembly thì chỉ nhận số. Vì vậy mỗi hàm có một hàm
bọc nhận địa chỉ của một khối ô nhớ 8 byte: ô 0 dành cho Numba báo lỗi, rồi tới các đối số, rồi tới chỗ ghi kết quả.
``numba_stub.py`` đứng thay Numba trong trình duyệt và điền khối này. Tên hàm bọc ghi luôn kiểu của đối số và kết
quả, ví dụ ``setops.intersect_merge(i41,i41)i41``: nhận hai mảng int32 một chiều, trả về một mảng int32 một chiều.
"""

from __future__ import annotations

import os
import re
import sys
import warnings
from collections.abc import Iterator
from importlib import import_module
from itertools import pairwise
from pathlib import Path
from pkgutil import iter_modules
from tempfile import TemporaryDirectory
from typing import Any

# Lấy mã trung gian chưa tối ưu: bản đã tối ưu cho bộ xử lý của máy này có những lệnh mà WebAssembly không có.
_cache = TemporaryDirectory()  # bản đã dịch từ trước không kèm mã trung gian, nên phải dịch lại từ đầu
os.environ |= {name: "0" for name in ("NUMBA_OPT", "NUMBA_LOOP_VECTORIZE", "NUMBA_SLP_VECTORIZE")}
os.environ["NUMBA_CACHE_DIR"] = _cache.name
sys.path[:0] = [str(Path(__file__).resolve().parents[1])]

import llvmlite.binding as llvm  # noqa: E402
import numpy as np  # noqa: E402
import remote  # noqa: E402
from numba import types  # noqa: E402
from numba.core.errors import NumbaWarning  # noqa: E402
from numba.core.registry import CPUDispatcher  # noqa: E402

import visearch.core  # noqa: E402
from visearch.core.engine import compile_kernels  # noqa: E402

TARGET = "wasm32-unknown-unknown"
FEATURES = "+bulk-memory,+nontrapping-fptoint,+sign-ext"

# Phần của Numba mà mã đã dịch gọi tới: cấp và trả vùng nhớ cho mảng kết quả, qua malloc và free của trình duyệt.
RUNTIME = """
declare ptr @malloc(i32)
declare void @free(ptr)

define ptr @NRT_MemInfo_alloc_aligned(i64 %size, i32 %align) {
  %bytes = trunc i64 %size to i32
  %room = add i32 %bytes, 64
  %info = call ptr @malloc(i32 %room)
  %full = icmp eq ptr %info, null
  br i1 %full, label %stop, label %fill
stop:
  ret ptr null
fill:
  store i64 1, ptr %info
  %data = getelementptr i8, ptr %info, i32 64
  %place = getelementptr { i64, ptr, ptr, ptr, i64 }, ptr %info, i32 0, i32 3
  store ptr %data, ptr %place
  ret ptr %info
}

define void @NRT_MemInfo_call_dtor(ptr %info) {
  call void @free(ptr %info)
  ret void
}

define { i64, i1 } @multiply(i64 %a, i64 %b) {
  %product = mul i64 %a, %b
  %pair = insertvalue { i64, i1 } { i64 undef, i1 false }, i64 %product, 0
  ret { i64, i1 } %pair
}
"""

LETTERS = {"uint8": "u1", "int32": "i4", "int64": "i8", "uint64": "u8", "float64": "f8"}


def plain(kind: Any) -> Any:
    """Kiểu đối số mà hàm bọc nhận: mọi số nguyên là int64, mọi mảng liền khối. None nếu Python không gọi kiểu này."""
    if isinstance(kind, types.Array):
        return types.Array(kind.dtype, kind.ndim, "C")
    if isinstance(kind, types.Literal):
        kind = kind.literal_type
    if kind in types.signed_domain:
        return types.int64
    return kind if kind in (types.float64, types.boolean) else None


def spell(kind: Any) -> str:
    """Tên kiểu trong tên hàm bọc."""
    if isinstance(kind, types.Array):
        return f"{LETTERS[kind.dtype.name]}{kind.ndim}"
    if isinstance(kind, types.UniTuple):
        return "+".join([spell(kind.dtype)] * kind.count)
    return {types.int64: "i", types.float64: "f", types.boolean: "b", types.none: "n"}[kind]


def compiled(modules: list[str]) -> Iterator[tuple[str, Any]]:
    """Mọi hàm đã được gọi, theo từng kiểu đối số, kèm tên hàm bọc của nó."""
    for name in modules:
        for attribute, function in vars(import_module(name)).items():
            if isinstance(function, CPUDispatcher) and function.py_func.__module__ == name:
                for given in dict.fromkeys(tuple(map(plain, signature)) for signature in function.signatures):
                    if None not in given:
                        function.compile(given)
                        result: Any = function.overloads[given]
                        arguments = ",".join(map(spell, given))
                        returned = spell(result.signature.return_type)
                        yield f"{name.rpartition('.')[2]}.{attribute}({arguments}){returned}", result


def wrap(name: str, result: Any) -> str:
    """Mã trung gian của hàm bọc: đọc đối số từ khối ô nhớ rồi gọi hàm do Numba dịch."""
    lines: list[str] = []
    slots = iter(range(1, 1 << 16))

    def load(kind: str) -> str:
        n = next(slots)
        lines.append(f"%p{n} = getelementptr i64, ptr %block, i32 {n}")
        lines.append(f"%v{n} = load {kind}, ptr %p{n}")
        return f"{kind} %v{n}"

    def define(kind: str, expression: str) -> str:
        lines.append(f"%x{len(lines)} = {expression}")
        return f"{kind} %x{len(lines) - 1}"

    given = []
    for argument in result.signature.args:
        if isinstance(argument, types.Array):
            data, shape = load("ptr"), [load("i64") for _ in range(argument.ndim)]
            step = f"i64 {argument.dtype.bitwidth // 8}"
            strides, count = [step], shape[-1]
            for outer, inner in pairwise(reversed(shape)):  # hai hàng kề nhau cách nhau trọn một hàng
                strides.insert(0, define("i64", f"mul {strides[0]}, {outer.split()[1]}"))
                count = define("i64", f"mul {count}, {inner.split()[1]}")
            given += ["ptr null", "ptr null", count, step, data, *shape, *strides]
        elif argument == types.boolean:
            given.append(define("i8", f"trunc {load('i64')} to i8"))
        else:
            given.append(load("double" if argument == types.float64 else "i64"))
    body = "\n  ".join(lines)
    kinds = ", ".join(argument.split()[0] for argument in given)
    inner = result.fndesc.mangled_name
    return f"""
declare i32 @{inner}(ptr, ptr, {kinds})

define i32 @"{name}"(ptr %block) {{
  {body}
  %out = getelementptr i64, ptr %block, i32 {next(slots)}
  %status = call i32 @{inner}(ptr %out, ptr %block, {", ".join(given)})
  ret i32 %status
}}
"""


def translate(functions: dict[str, Any]) -> bytes:
    """Nối mã trung gian của mọi hàm, tối ưu cả khối rồi sinh một tệp đối tượng WebAssembly."""
    llvm.initialize_all_targets()
    llvm.initialize_all_asmprinters()
    machine = llvm.Target.from_triple(TARGET).create_target_machine(cpu="mvp", features=FEATURES, opt=3, reloc="static")
    whole = llvm.parse_assembly(RUNTIME)
    whole.triple, whole.data_layout = TARGET, str(machine.target_data)
    for name, result in functions.items():
        code = re.sub(r"^target .*$", "", result.library.get_llvm_str(), flags=re.MULTILINE)
        # Lời báo lỗi được đóng gói cho Python của máy này, trình duyệt không đọc được: chỉ giữ lại mã trạng thái.
        code = re.sub(r"store ptr @\.const\.picklebuf\.[\w.]+", "store ptr null", code)
        # Phép nhân kiểm tràn cần số 128 bit, thứ WebAssembly không có. Numba dùng nó để tính cỡ mảng sắp tạo, mà
        # cỡ ấy không bao giờ vượt bộ nhớ 32 bit của trình duyệt.
        code = code.replace("@llvm.smul.with.overflow.i64", "@multiply")
        for text in (code, wrap(name, result)):
            part = llvm.parse_assembly(text)
            part.triple, part.data_layout = whole.triple, whole.data_layout
            whole.link_in(part)
    for thing in (*whole.functions, *whole.global_variables):
        if not thing.is_declaration and thing.name not in functions:
            thing.linkage = "internal"  # không ai bên ngoài gọi, nên thừa thì được bỏ
    options = llvm.create_pipeline_tuning_options(speed_level=3)
    options.loop_vectorization = options.slp_vectorization = False
    passes = llvm.create_pass_builder(machine, options)
    for _ in range(2):  # lượt đầu gỡ xong phần đếm tham chiếu thì lượt sau mới rút gọn được các vòng lặp
        passes.getModulePassManager().run(whole, passes)
    whole.verify()
    needed = {f.name for f in whole.functions if f.is_declaration and not f.name.startswith("llvm.")}
    needed |= {variable.name for variable in whole.global_variables}  # chỉ trình liên kết mới đặt được dữ liệu tĩnh
    if unknown := needed - {"malloc", "free"}:
        sys.exit(f"Mã đã dịch cần những thứ trình duyệt không có: {', '.join(sorted(unknown))}")
    return bytes(machine.emit_object(whole))


# ---- từ tệp đối tượng tới mô-đun ------------------------------------------------------------------------------
# Tệp đối tượng WebAssembly của LLVM đã là một mô-đun hợp lệ, chỉ thiếu mục kê những hàm cho bên ngoài gọi, vốn do
# trình liên kết viết. Bảng ký hiệu trong mục "linking" cho biết tên và số hiệu của từng hàm.

FUNCTION, SECTION = 0, 3  # loại ký hiệu
UNDEFINED, NAMED = 0x10, 0x40  # cờ của ký hiệu
SYMBOLS, EXPORTS = 8, 7  # số hiệu các mục


def number(data: bytes, at: int) -> tuple[int, int]:
    """Đọc một số nguyên LEB128: mỗi byte 7 bit, bit cao báo còn nữa. Trả về số đó và chỗ đọc tiếp."""
    value = shift = 0
    while True:
        byte = data[at]
        value |= (byte & 127) << shift
        at, shift = at + 1, shift + 7
        if byte < 128:
            return value, at


def leb(value: int) -> bytes:
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    return bytes([*out, value])


def sections(data: bytes, at: int) -> Iterator[tuple[int, bytes]]:
    """(số hiệu, nội dung) của các mục nằm nối tiếp từ vị trí ``at``."""
    while at < len(data):
        kind = data[at]
        size, start = number(data, at + 1)
        yield kind, data[start : start + size]
        at = start + size


def named_functions(table: bytes) -> Iterator[tuple[str, int]]:
    """(tên, số hiệu) của những hàm có thân trong bảng ký hiệu."""
    count, at = number(table, 0)
    for _ in range(count):
        kind = table[at]
        flags, at = number(table, at + 1)
        index, at = number(table, at)
        if kind == SECTION or (flags & UNDEFINED and not flags & NAMED):
            continue
        size, at = number(table, at)
        name, at = table[at : at + size].decode(), at + size
        if kind == FUNCTION and not flags & UNDEFINED:
            yield name, index


def link(data: bytes, wanted: set[str]) -> bytes:
    """Thêm mục kê các hàm ``wanted`` vào tệp đối tượng, bỏ những mục chỉ trình liên kết mới đọc."""
    parts = list(sections(data, 8))
    linking = next(content for kind, content in parts if kind == 0 and content[1:8] == b"linking")
    _, start = number(linking, 8)  # số phiên bản
    table = next(content for kind, content in sections(linking, start) if kind == SYMBOLS)
    found = [(name.encode(), index) for name, index in named_functions(table) if name in wanted]
    entries = b"".join(leb(len(name)) + name + b"\0" + leb(index) for name, index in found)
    place = next(i for i, (kind, _) in enumerate(parts) if kind > EXPORTS)  # các mục phải đúng thứ tự
    parts.insert(place, (EXPORTS, leb(len(found)) + entries))
    return data[:8] + b"".join(bytes([kind]) + leb(len(content)) + content for kind, content in parts if kind)


def main(target: Path) -> None:
    warnings.simplefilter("ignore", NumbaWarning)  # Numba nhắc rằng nó không cất được bản dịch, vốn chỉ dùng một lần
    compile_kernels()
    one, short = np.zeros(1, np.int64), np.zeros(1, np.int32)
    remote.prefix_sizes(np.zeros(1, np.uint64), one, short, one, 1, short, one[:0], 0)
    modules = [f"visearch.core.{module.name}" for module in iter_modules(visearch.core.__path__)]
    functions = dict(compiled([*modules, remote.__name__]))
    code = link(translate(functions), set(functions))
    target.write_bytes(code)
    print(f"Đã dịch {len(functions)} hàm sang WebAssembly, {len(code) / 1e3:.0f} KB.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
