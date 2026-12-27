"""Bản trực tuyến (thư mục pages): chạy trong trình duyệt nhưng phải trả lời giống hệt bản cài trên máy.

Cùng một dãy yêu cầu được hỏi ba lần trên cùng một kho nhỏ: bản cài, mã của bản trực tuyến chạy bằng Python thường, và
bản đã dựng chạy trong trình duyệt với các hạt nhân WebAssembly. Hai lần sau phải cho đúng câu trả lời của lần đầu.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import sys
import threading
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from itertools import pairwise
from pathlib import Path
from time import perf_counter, sleep
from typing import Any, ClassVar
from urllib.parse import urlencode

import anyio.to_thread
import build
import corpus
import numpy as np
import pytest
import remote
import server
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from visearch.core.elias_fano import ef_bits
from visearch.core.engine import compile_kernels
from visearch.core.fuzzy import BKTree
from visearch.service import library as library_module
from visearch.service.app import HEADERS, create_app

from .files import docx_bytes, locked_pdf, text_pdf
from .test_browser import REASON, driving, needs_axe

GUIDE = (build.ROOT / "docs" / "giai-thich-ma.md").read_text(encoding="utf-8")
TEXTS = list(dict.fromkeys(text for part in GUIDE.split("\n\n") if (text := part.strip())))
COUNT = len(TEXTS) + 9  # mỗi đoạn văn của tài liệu ấy là một bài, thêm chín tài liệu mẫu
BASE = "/DeTaiToanRoiRac"  # GitHub Pages đặt trang trong thư mục con mang tên kho mã
DELAY = 0.02  # số giây mà máy chủ thử giữ lại mỗi khoảng byte, như khi đi qua mạng
SILENT, HALTED, STUCK_SECONDS = "/texts/050.bin", "/texts/051.bin", 20
"""Hỏi hai tệp này bằng địa chỉ thường thì phải chờ từng ấy giây: tệp đầu trước khi có tiêu đề, tệp sau khi đã có."""

FORM = {"content-type": "multipart/form-data; boundary=ranh-gioi"}
JSON = {"content-type": "application/json"}
Request = tuple[str, str, dict[str, str], bytes]
Reply = tuple[int, str, str]  # mã trạng thái, kiểu nội dung, nội dung
Ask = Callable[[Request], Awaitable[Reply]]


def get(path: str, **parameters: Any) -> Request:
    return "GET", f"{path}?{urlencode(parameters)}", {}, b""


def upload(**files: bytes) -> Request:
    head = '--ranh-gioi\r\nContent-Disposition: form-data; name="files"; filename="{}"\r\n\r\n'
    parts = [head.format(name.replace("_", ".")).encode() + data + b"\r\n" for name, data in files.items()]
    return "POST", "/api/documents", FORM, b"".join(parts) + b"--ranh-gioi--\r\n"


def label(topic: int, doc_id: int, annotator: str, grade: int) -> Request:
    content = json.dumps({"doc_id": doc_id, "annotator": annotator, "grade": grade})
    return "PUT", f"/api/topics/{topic}/judgments", JSON, content.encode()


def delete(path: str) -> Request:
    return "DELETE", path, {}, b""


SEARCHES: list[Request] = [
    *(get("/api/search", q=q) for q in ("toan roi rac", '"thư viện"', "sách AND (mượn OR trả)", "NOT sách", "a AND (")),
    *(get("/api/search", q=q) for q in ("kiễm~1 OR thư", '"danh sach" AND NOT cây~1', '"của các"', "zirconitoba", " ")),
    *(
        get("/api/search", q=q)
        for q in ("tr*", "*ách AND NOT *an*", '"th* viện" OR m*n', "*x*y*z*", '"chỉ m*"', "s* * a*~1")
    ),
    get("/api/search", q="c*y *uon*", mode="ranked"),
    *(get("/api/search", q="chi muc nguoc", delta=delta, page=2, size=5) for delta in (0, 1, 2)),
    get("/api/search", q="chỉ mục ngược", model="tfidf", fold=False),
    get("/api/search", q="so gieo ma"),
    get("/api/search", q="gieo~1 mạ", size=50),
    get("/api/suggest", q="thuw viện"),
    get("/api/suggest", q="cayy"),
    get("/api/titles", q="ham"),
    get("/api/documents", title="cay", page=2, size=5),
    get("/api/documents", page=2, size=50),
    get("/api/documents/3", q="và"),
    get(f"/api/documents/{COUNT + 1}", q="gieo"),
    get("/api/documents/99999"),
]
REQUESTS: list[Request] = [
    *SEARCHES,
    upload(
        a_txt="Sổ gieo mạ zirconitoba".encode(),
        b_docx=docx_bytes("Sổ gặt lúa zirconitoba"),
        c_pdf=text_pdf(b"So tay"),
        d_pdf=locked_pdf(text_pdf(b"So tay khoa AES"), "", "AES-256"),
        e_pdf=locked_pdf(text_pdf(b"So tay khoa RC4"), "", "RC4-128"),
        f_pdf=locked_pdf(text_pdf(b"So tay co mat khau"), "mat-khau", "AES-128"),
        g_pdf=b"%PDF",
        h_txt=TEXTS[4].encode(),
    ),
    *SEARCHES,
    delete("/api/documents/3"),
    delete("/api/documents/3"),
    delete(f"/api/documents/{COUNT + 2}"),
    *SEARCHES,
    ("POST", "/api/documents/samples", {}, b""),
    ("POST", "/api/topics", JSON, json.dumps([{"query": "mượn sách"}, {"query": "gieo mạ"}]).encode()),
    get("/api/topics/1/pool", annotator="An"),
    get("/api/topics/61/pool", annotator="An"),
    label(61, COUNT - 1, "An", 2),
    label(61, COUNT, "An", 1),
    label(61, COUNT, "Bình", 2),
    label(62, COUNT + 1, "An", 2),
    label(62, 3, "An", 2),
    ("PUT", "/api/topics/61/judgments", JSON, b"{}"),
    delete(f"/api/documents/{COUNT}"),
    get("/api/topics"),
    get("/api/judgments.csv"),
    get("/api/evaluation"),
    ("POST", "/api/compact", {}, b""),
    *SEARCHES,
    delete("/api/topics/61"),
    get("/api/topics"),
]
# Thời gian thì mỗi lần một khác. Số mục đã đọc và số bài đã tính điểm khác nhau sau khi gộp, vì bản trực tuyến không
# gộp lại đoạn chỉ mục có sẵn.
MEASURED = r'"(total_)?(millis|micros|scored|postings)":[\d.e-]+|T\d\d:\d\d:\d\d'


def settled(reply: Reply) -> Reply:
    """Câu trả lời, bỏ những số đo thay đổi theo lượt chạy."""
    status, kind, content = reply
    return status, kind, re.sub(MEASURED, "", content)


# ---- một kho, hai cách cất ----


@pytest.fixture(scope="module")
def library(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Cùng một kho: thư mục của bản cài, tệp tĩnh của bản trực tuyến, và tệp tĩnh cắt thành những mảnh rất nhỏ."""
    folders = {name: tmp_path_factory.mktemp(name) for name in ("installed", "static", "shredded")}
    articles = [(" ".join(text.split())[:40], text, "wiki") for text in TEXTS]
    library = build.build_library(articles, folders["installed"])
    corpus.write(library, folders["static"])
    with pytest.MonkeyPatch.context() as patch:
        shred(patch)
        corpus.write(library, folders["shredded"])
    library.close()
    return folders


def shred(patch: pytest.MonkeyPatch) -> None:
    """Cắt nhỏ để một kho nhỏ cũng có hàng trăm trang, khối và tệp như kho lớn."""
    for module in (corpus, remote):
        for name, size in {"PAGE": 4, "PAGES_PER_FILE": 32, "ARTICLES_PER_FILE": 7}.items():
            patch.setattr(module, name, size)
    patch.setattr(corpus, "BLOCK", 30)


@pytest.fixture(scope="module")
def expected(library: dict[str, Path]) -> list[Reply]:
    """Bản cài trả lời."""
    with TestClient(create_app(library["installed"]), base_url="http://127.0.0.1") as client:
        client.app.state.library.ready.wait(60)  # type: ignore[attr-defined]
        replies = []
        for method, target, headers, body in REQUESTS:
            reply = client.request(method, target, headers=headers, content=body)
            replies.append(settled((reply.status_code, reply.headers.get("content-type", ""), reply.text)))
    return replies


# ---- chạy bằng Python thường ----


class Disk:
    """Đứng thay trình duyệt: lấy tệp từ đĩa, ghi lại những lần mà cả chương trình phải đứng chờ."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.waited: list[str] = []
        self.connected = True

    def read(self, name: str, start: int, stop: int | None) -> bytes:
        self.waited.append(name)
        if not self.connected:
            raise remote.Unreachable("mất mạng")
        return (self.folder / name).read_bytes()[start:stop]

    async def fetch(self, name: str, start: int, stop: int | None) -> bytes:
        await asyncio.sleep(0)
        data = self.read(name, start, stop)
        self.waited.pop()
        return data


@pytest.fixture
def online(library: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Callable[..., Any]:
    """Hàm mở bản trực tuyến trên các tệp cắt nhỏ rồi chạy một kịch bản với nó."""
    shred(monkeypatch)
    # ``server`` thay ruột ba chỗ này; kiểm thử xong thì trả chúng về như cũ.
    monkeypatch.setattr(anyio.to_thread, "run_sync", anyio.to_thread.run_sync)
    monkeypatch.setattr(library_module, "compile_kernels", compile_kernels)
    monkeypatch.setattr(sys, "meta_path", [*sys.meta_path])
    for name in ("GRACE_SECONDS", "RETRY_SECONDS"):
        monkeypatch.setattr(server, name, 0.01)

    def play[T](folder: Path, scenario: Callable[[Ask, Disk], Awaitable[T]]) -> T:
        async def main() -> T:
            disk = Disk(library["shredded"])
            answer = await server.start(disk, str(folder))

            async def ask(request: Request) -> Reply:
                method, target, headers, body = request
                status, given, content = await answer((method, target, [*headers.items()], body))
                return status, dict(given).get("content-type", ""), content.decode()

            return await scenario(ask, disk)

        folder.mkdir(exist_ok=True)
        return asyncio.run(main())

    return play


async def until_ready(ask: Ask) -> None:
    while not json.loads((await ask(get("/api/stats")))[2])["ready"]:
        await asyncio.sleep(0.01)


def test_both_versions_give_the_same_answers(online: Callable[..., Any], expected: list[Reply], tmp_path: Path) -> None:
    async def scenario(ask: Ask, disk: Disk) -> None:
        for request, answer in zip(REQUESTS, expected, strict=True):
            before = len(disk.waited)
            assert settled(await ask(request)) == answer, request[:2]
            assert request[0] != "GET" or len(disk.waited) == before, f"{request[1]} làm cả trang đứng chờ"
        await until_ready(ask)

    online(tmp_path, scenario)


def test_what_the_user_changed_survives_a_restart(online: Callable[..., Any], tmp_path: Path) -> None:
    async def look(ask: Ask, _: Disk) -> list[Reply]:
        return [settled(await ask(request)) for request in REQUESTS if request[0] == "GET"]

    async def change(ask: Ask, disk: Disk) -> list[Reply]:
        for request in REQUESTS:
            if request[0] != "GET":
                await ask(request)
        return await look(ask, disk)

    before = online(tmp_path / "first", change)
    # Trình duyệt chép cả thư mục đi rồi chép lại, đúng như ở đây.
    shutil.copytree(tmp_path / "first", tmp_path / "second", ignore=shutil.ignore_patterns("visearch.lock"))
    assert online(tmp_path / "second", look) == before


def test_a_lost_connection_is_explained_and_then_forgotten(
    online: Callable[..., Any], expected: list[Reply], tmp_path: Path
) -> None:
    async def scenario(ask: Ask, disk: Disk) -> None:
        disk.connected = False
        assert await ask(SEARCHES[0]) == (503, "application/json", '{"message":"mất mạng"}')
        assert '"ok":false,"message":"mất mạng"' in (await ask(upload(a_txt=b"zirconitoba")))[2]
        disk.connected = True
        assert settled(await ask(SEARCHES[0])) == expected[0]
        assert '"ok":true' in (await ask(upload(a_txt=b"zirconitoba")))[2]
        await until_ready(ask)

    online(tmp_path, scenario)


# ---- từng mảnh ----


@given(st.lists(st.tuples(st.integers(1, 10**6), st.integers(0, 10**9)), min_size=1))
def test_list_sizes_match_the_core(pairs: list[tuple[int, int]]) -> None:
    n = np.array([count for count, _ in pairs], dtype=np.int64)
    u = n + np.array([more for _, more in pairs], dtype=np.int64)
    assert remote.list_bits(n, u).tolist() == [ef_bits(*pair) for pair in zip(n.tolist(), u.tolist(), strict=True)]


@given(st.lists(st.text("aăâbcd", min_size=1, max_size=5), min_size=1, unique=True))
def test_a_replanted_tree_is_the_same_tree(words: list[str]) -> None:
    tree = BKTree(words).nodes
    replanted = remote.plant(corpus.seeds(tree, "tree"), "tree")
    assert list(replanted.words) == tree.words
    for name in ("codes", "starts", "child", "sibling", "edge", "longest"):
        assert np.array_equal(getattr(replanted, name), getattr(tree, name)), name


@given(st.sets(st.integers(0, 300)), st.integers(1, 9), st.integers(1, 40))
def test_runs_cover_what_is_wanted_without_crossing_files(places: set[int], gap: int, per_file: int) -> None:
    wanted = np.array(sorted(places), dtype=np.int64)
    found = list(remote.runs(wanted, gap, per_file))
    assert places <= {place for low, high in found for place in range(low, high)}
    assert all(low // per_file == (high - 1) // per_file for low, high in found)
    assert all({low, high - 1} <= places for low, high in found)


@given(st.sets(st.integers(0, 300)), st.integers(1, 60))
def test_scattered_places_do_not_take_too_many_downloads(places: set[int], most: int) -> None:
    wanted = np.array(sorted(places), dtype=np.int64)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(remote, "MOST", most)
        gap = remote.widest(wanted)
    assert gap >= remote.GAP
    assert len(list(remote.runs(wanted, gap, 301))) <= most
    assert gap == remote.GAP or len(list(remote.runs(wanted, gap - 1, 301))) > most  # không gộp quá mức cần


def test_the_page_keeps_the_security_policy() -> None:
    """GitHub Pages không cho đặt tiêu đề HTTP nên chính sách nằm trong trang, nơi frame-ancestors không có tác dụng."""
    policy = HEADERS["Content-Security-Policy"].removesuffix("; frame-ancestors 'none'")
    assert f'content="{policy}"' in (build.HERE / "index.html").read_text(encoding="utf-8")


# ---- bản đã dựng, trong trình duyệt thật ----


class GitHubPages(SimpleHTTPRequestHandler):
    parts: ClassVar[list[tuple[str, float, float]]] = []  # mỗi khoảng byte đã gửi: tệp, lúc nhận yêu cầu, lúc gửi

    def do_GET(self) -> None:
        """Chỉ có tệp dưới ``BASE``, để đường dẫn nào lỡ viết từ gốc tên miền thì hỏng ngay ở đây."""
        path = Path(self.translate_path(self.path.removeprefix(BASE)))
        path = path / "index.html" if path.is_dir() else path
        if not self.path.startswith(f"{BASE}/") or not path.is_file():
            return self.send_error(404)
        data = path.read_bytes()
        size = len(data)
        part = re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers.get("Range", ""))
        self.send_response(206 if part else 200)
        if part:
            low, high = int(part[1]), min(int(part[2]) + 1, size)
            data = data[low:high]
            began = perf_counter()
            sleep(STUCK_SECONDS if self.path.endswith(SILENT) else DELAY)
            self.parts.append((self.path, began, perf_counter()))
            self.send_header("Content-Range", f"bytes {low}-{high - 1}/{size}")
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "max-age=600")
        self.send_header("ETag", f'"{size}"')
        self.end_headers()
        if part and self.path.endswith(HALTED):
            self.wfile.flush()
            sleep(STUCK_SECONDS)
        self.wfile.write(data)

    def log_message(self, *_: object) -> None:
        pass


@contextmanager
def serving(folder: Path) -> Iterator[str]:
    handler = lambda *given: GitHubPages(*given, directory=str(folder))  # noqa: E731
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as web:
        threading.Thread(target=web.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{web.server_port}{BASE}"
        web.shutdown()


needs_the_built_site = pytest.mark.skipif(
    REASON is not None or not (build.SITE / "index.html").exists(),
    reason=REASON or "chưa dựng, hãy chạy python pages/build.py",
)


def built_code() -> Path:
    """Thư mục nằm cạnh trang mở đầu, chứa mã và kho."""
    (folder,) = (path for path in build.SITE.iterdir() if path.is_dir())
    return folder


@needs_the_built_site
def test_a_browser_gives_the_same_answers(library: dict[str, Path], expected: list[Reply], tmp_path: Path) -> None:
    site, corpus_files = tmp_path / "site", shutil.ignore_patterns("words", "texts", "*.npz", "*.bin", "*.idx")
    shutil.copytree(built_code(), site / "files", ignore=corpus_files)
    shutil.copytree(library["static"], site / "files", dirs_exist_ok=True)
    build.write_page(site / "files", COUNT)
    asked = [
        [method, target, headers, body.decode("latin-1"), answer]
        for (method, target, headers, body), answer in zip(REQUESTS, expected, strict=True)
    ]
    (site / "expected.json").write_text(json.dumps({"measured": MEASURED, "asked": asked}), encoding="utf-8")
    with serving(site) as address, driving(tmp_path / "profile", address, "online.mjs") as play:
        if error := play("everyAnswerMatchesTheInstalledVersion"):
            pytest.fail(error, pytrace=False)


ONLINE = (
    "theExamplesFindSomething",
    "patternsReachTheMiddleOfAWord",
    "whatTheUserAddsIsKept",
    "aStuckDownloadIsOvertaken",
    "aLostConnectionIsExplained",
)


@needs_the_built_site
def test_the_site_works_in_a_browser(tmp_path: Path) -> None:
    with serving(build.SITE) as address, driving(tmp_path, address, "online.mjs") as play:
        for scenario in ONLINE:
            if error := play(scenario):
                pytest.fail(f"{scenario}: {error}", pytrace=False)
    together = [one for one, other in pairwise(sorted(GitHubPages.parts)) if one[0] == other[0] and other[1] < one[2]]
    assert together, "trình duyệt tải lần lượt từng khoảng byte của cùng một tệp"


@needs_the_built_site
@needs_axe
def test_the_surrounding_page_is_accessible(tmp_path: Path) -> None:
    with serving(build.SITE) as address, driving(tmp_path, address, "accessibility.mjs") as play:
        for screen in ("onlineAndLoading", "onlineAndReady"):
            if error := play(screen):
                pytest.fail(f"{screen}: {error}", pytrace=False)
