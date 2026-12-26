"""Bản trực tuyến (thư mục pages): chạy trong trình duyệt nhưng phải trả lời giống hệt bản cài trên máy."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from zipfile import ZipFile

import build
import numpy as np
import pytest
import server
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from visearch.core import bits
from visearch.service.app import HEADERS, create_app

from .files import docx_bytes, locked_pdf, text_pdf
from .test_browser import REASON, driving

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "docs" / "giai-thich-ma.md").read_text(encoding="utf-8").split("\n## ")
BASE = "/DeTaiToanRoiRac"  # GitHub Pages đặt trang trong thư mục con mang tên kho mã

FORM = {"content-type": "multipart/form-data; boundary=ranh-gioi"}
JSON = {"content-type": "application/json"}
Request = tuple[str, str, dict[str, str], bytes]


def get(path: str, **parameters: Any) -> Request:
    return "GET", f"{path}?{urlencode(parameters)}", {}, b""


def upload(**files: bytes) -> Request:
    head = '--ranh-gioi\r\nContent-Disposition: form-data; name="files"; filename="{}"\r\n\r\n'
    parts = [head.format(name.replace("_", ".")).encode() + data + b"\r\n" for name, data in files.items()]
    return "POST", "/api/documents", FORM, b"".join(parts) + b"--ranh-gioi--\r\n"


REQUESTS: list[Request] = [
    *(get("/api/search", q=q) for q in ("toan roi rac", '"thư viện"', "sách AND (mượn OR trả)", "NOT sách", "a AND (")),
    *(get("/api/search", q="chi muc nguoc", delta=delta) for delta in (1, 2)),
    get("/api/search", q="chỉ mục ngược", model="tfidf", fold=False),
    get("/api/search", q="kiễm~1 OR thư"),
    get("/api/suggest", q="thuw viện"),
    get("/api/documents", title="muon", page=1),
    get("/api/documents/3", q="và"),
    get("/api/documents/9999"),
    upload(a_txt="Sổ gieo mạ".encode(), b_docx=docx_bytes("Sổ gặt lúa"), c_pdf=text_pdf(b"So tay"), d_pdf=b"%PDF"),
    get("/api/search", q="so gieo ma"),
    ("DELETE", "/api/documents/2", {}, b""),
    get("/api/search", q="gieo~1 mạ"),
    ("POST", "/api/documents/samples", {}, b""),
    ("POST", "/api/topics", JSON, json.dumps([{"query": "mượn sách"}]).encode()),
    get("/api/topics/1/pool", annotator="An"),
    ("PUT", "/api/topics/1/judgments", JSON, json.dumps({"doc_id": 3, "annotator": "An", "grade": 2}).encode()),
    ("PUT", "/api/topics/1/judgments", JSON, b"{}"),
    get("/api/judgments.csv"),
    get("/api/evaluation"),
    ("DELETE", "/api/topics/1", {}, b""),
]
CLOCK = re.compile(r'"(total_)?(millis|micros)":[\d.e-]+|T\d\d:\d\d:\d\d')  # số đo thời gian thì mỗi lần một khác
# Chạy pages/server.py trong một tiến trình riêng, vì nó thay ruột của vài mô-đun.
ONLINE = """
import asyncio, json, sys
sys.modules["cryptography"] = None  # gói này không có trong bản trực tuyến
import server

async def main():
    answer = server.start(sys.argv[1])
    for method, target, headers, body in json.load(sys.stdin):
        status, headers, body = await answer((method, target, list(headers.items()), body.encode("latin-1")))
        print(json.dumps([status, dict(headers).get("content-type", ""), body.decode()]))

asyncio.run(main())
"""


@pytest.fixture(scope="module")
def library(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Kho do chính pages/build.py đóng gói, chỉ thay các bài Wikipedia bằng từng mục của một tài liệu có sẵn."""
    packed = tmp_path_factory.mktemp("goi") / "library.zip"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("prepare_corpus.download", lambda: None)
        patch.setattr("prepare_corpus.articles", lambda _: ((text[:40], text, "wiki") for text in GUIDE))
        build.pack_library(packed)
    return packed


def ask_online(library: Path, folder: Path, requests: list[Request]) -> list[list[Any]]:
    with ZipFile(library) as packed:
        packed.extractall(folder)
    sent = json.dumps([(*rest, body.decode("latin-1")) for *rest, body in requests])
    command = [sys.executable, "-X", "utf8", "-c", ONLINE, str(folder)]
    paths = os.pathsep.join([str(ROOT), str(ROOT / "pages")])
    environment = os.environ | {"PYTHONPATH": paths}
    done = subprocess.run(command, input=sent, capture_output=True, encoding="utf-8", env=environment)
    assert done.returncode == 0, done.stderr
    return [json.loads(line) for line in done.stdout.splitlines()]


def test_both_versions_give_the_same_answers(library: Path, tmp_path: Path) -> None:
    online = ask_online(library, tmp_path / "online", REQUESTS)
    with ZipFile(library) as packed:
        packed.extractall(tmp_path / "local")
    with TestClient(create_app(tmp_path / "local"), base_url="http://127.0.0.1") as client:
        client.app.state.library.ready.wait(60)  # type: ignore[attr-defined]
        for (method, target, headers, body), (status, kind, content) in zip(REQUESTS, online, strict=True):
            reply = client.request(method, target, headers=headers, content=body)
            assert CLOCK.sub("", content) == CLOCK.sub("", reply.text), target
            assert (status, kind) == (reply.status_code, reply.headers.get("content-type", "")), target


def test_what_a_browser_cannot_do_is_explained(library: Path, tmp_path: Path) -> None:
    locked = locked_pdf(text_pdf(b"So tay"), "", "AES-256")
    pdf, compact = ask_online(library, tmp_path, [upload(a_pdf=locked), ("POST", "/api/compact", {}, b"")])
    assert json.loads(pdf[2])[0]["message"].startswith("Bản trực tuyến không mở được PDF mã hóa AES.")
    assert compact[0] == 501
    assert json.loads(compact[2])["message"].startswith("Gộp cả kho cần mã máy")


@given(st.lists(st.integers(0, 2**64 - 1), min_size=2, max_size=4), st.data())
def test_bit_operations_match_the_core(values: list[int], data: st.DataObject) -> None:
    words = np.array(values, dtype=np.uint64)
    position, width = data.draw(st.integers(0, 64 * len(words) - 65)), data.draw(st.integers(0, 63))
    assert server.read_bits(words, position, width) == bits.read_bits(words, position, width)
    ones = server.popcount64(words[0])
    assert ones == bits.popcount64(words[0])
    if ones:
        rank = data.draw(st.integers(0, ones - 1))
        assert server.ctz64(words[0]) == bits.ctz64(words[0])
        assert server.select64(words[0], rank) == bits.select64(words[0], rank)


def test_an_article_is_cut_between_paragraphs() -> None:
    text = "\n\n".join(f"{letter}{'.' * 999}" for letter in "abcdef")
    assert build.beginning(text) == text[: 3 * 1002 - 2]
    assert build.beginning("ngắn") == "ngắn"


def test_the_page_keeps_the_security_policy() -> None:
    """GitHub Pages không cho đặt tiêu đề HTTP nên chính sách nằm trong trang, nơi frame-ancestors không có tác dụng."""
    policy = HEADERS["Content-Security-Policy"].removesuffix("; frame-ancestors 'none'")
    assert f'content="{policy}"' in (build.HERE / "index.html").read_text(encoding="utf-8")


class GitHubPages(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        """Chỉ có tệp dưới ``BASE``, để đường dẫn nào lỡ viết từ gốc tên miền thì hỏng ngay ở đây."""
        found = super().translate_path(path.removeprefix(BASE))
        return found if path.startswith(f"{BASE}/") else f"{found}/không-có"

    def log_message(self, *_: object) -> None:
        pass


@pytest.fixture
def address() -> Iterator[str]:
    handler = lambda *args: GitHubPages(*args, directory=str(build.SITE))  # noqa: E731
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as web:
        threading.Thread(target=web.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{web.server_port}{BASE}"
        web.shutdown()


@pytest.mark.skipif(REASON is not None, reason=REASON or "")
@pytest.mark.skipif(not (build.SITE / "library.zip").exists(), reason="chưa dựng, hãy chạy python pages/build.py")
def test_the_site_works_in_a_browser(address: str, tmp_path: Path) -> None:
    with driving(tmp_path, address, "online.mjs") as play:
        if error := play("everythingWorksWithoutAServer"):
            pytest.fail(error, pytrace=False)
