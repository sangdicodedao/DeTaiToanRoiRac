"""Giao diện REST (R2): bọc thư viện lõi bằng FastAPI và phục vụ trang web tĩnh."""

from __future__ import annotations

import csv
import io
import logging
import re
import threading
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Sequence
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path, PurePath
from time import perf_counter
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.exceptions import HTTPException as StarletteHTTPException

from .. import __version__
from ..core.engine import Mode, Options
from ..core.query import And, Diff, Node, Not, Or, Phrase, QueryError, Term, to_text
from ..core.ranking import Model
from ..core.snippet import Piece, highlight, make_snippet
from ..core.textproc import count_tokens
from . import evaluation, loaders
from .library import Library
from .store import DuplicateDocument

PACKAGE = Path(__file__).resolve().parents[1]
STATIC = PACKAGE / "static"
SAMPLES = PACKAGE / "samples"
LOCAL_HOSTS = ("localhost", "127.0.0.1")
MAX_FILES = 50
MAX_PAGE = 100
TOO_MANY_FILES = f"Mỗi lần chỉ tải lên tối đa {MAX_FILES} tệp."

# Vue dịch khuôn mẫu ngay trong trình duyệt nên cần 'unsafe-eval'; mọi mã khác phải từ máy chủ này.
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline';"
        " object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",  # trình duyệt luôn hỏi lại, nên nâng cấp xong là thấy bản mới
}

log = logging.getLogger("visearch")

Annotator = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class TopicIn(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class JudgmentIn(BaseModel):
    doc_id: int
    annotator: Annotator
    grade: int = Field(ge=0, le=2)


def create_app(kept: Path | Library, allowed_hosts: Sequence[str] = LOCAL_HOSTS) -> FastAPI:
    """Ứng dụng trên một kho đã mở hoặc thư mục của kho; chỉ trả lời các tên máy trong ``allowed_hosts``."""
    library = kept if isinstance(kept, Library) else Library(kept)
    engine, store = library.engine, library.store

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        threading.Thread(target=library.warm_up, name="warm-up", daemon=True).start()
        yield
        library.close()

    # Hai trang /docs và /redoc tải mã từ máy chủ ngoài nên bị CSP chặn; mô tả API vẫn có ở /openapi.json.
    app = FastAPI(title="ViSearch", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.library = library
    _protect(app, allowed_hosts)
    _explain_errors(app)

    # ---- tìm kiếm ----------------------------------------------------------------------

    @app.get("/api/search")
    def search(
        q: str,
        mode: Mode = "auto",
        model: Model = "bm25",
        fold: bool = True,
        delta: Annotated[int, Query(ge=0, le=2)] = 0,
        page: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 1,
        size: Annotated[int, Query(ge=1, le=50)] = 10,
    ) -> dict[str, Any]:
        started = perf_counter()
        options = Options(fold=fold, delta=delta, model=model)
        # Lấy dư một kết quả để biết còn trang sau hay không.
        result = engine.search(q, size + 1, (page - 1) * size, mode, options)
        has_more = len(result.docs) > size and page < MAX_PAGE
        result.docs, result.scores = result.docs[:size], result.scores[:size]
        rows = store.get_many(result.docs)
        hits = engine.hits(result, result.docs)
        found = zip(result.docs, result.scores, engine.explain(result), strict=True)
        matched = engine.matched(result)
        answer = {
            "mode": result.mode,
            "total": result.total,
            "millis": result.millis,
            "page": page,
            "has_more": has_more,
            "results": [
                {
                    "id": doc,
                    "title": _pieces(highlight(rows[doc]["title"], hits[doc])),
                    "source": rows[doc]["source"],
                    "score": score,
                    "snippet": _pieces(make_snippet(rows[doc]["text"], hits[doc], count_tokens(rows[doc]["title"]))),
                    "reasons": reasons,
                    "same_title": doc in result.bonus.exact,
                }
                for doc, score, reasons in found
                if doc in rows
            ],
            "expansions": engine.expansions(result),
            "n_docs": result.resolver.snapshot.n_docs,
            "avgdl": result.resolver.snapshot.avgdl,
            # Một bài có thể được chấm hai lượt: trong WAND, rồi khi cộng điểm tên bài.
            "scored": min(result.scored, matched),
            "matched": matched,
            "postings": result.postings,
            "query_text": to_text(result.query) if result.query else None,
            "plan_text": _plan_text(result.plan.node, result.plan.complemented) if result.plan else None,
            "query_tree": _tree(result.query) if result.query else None,
            "plan_tree": asdict(result.trace) if result.trace else None,
        }
        # Thời gian người dùng thật sự chờ máy chủ: gồm cả đọc kho, giải thích điểm và cắt đoạn trích.
        answer["total_millis"] = library.record((perf_counter() - started) * 1000, result.millis)
        return answer

    @app.get("/api/suggest")
    def suggest(q: str, fold: bool = True) -> dict[str, str | None]:
        """Gợi ý chính tả; trả ``null`` nếu truy vấn đã ổn hoặc từ điển chưa dựng xong."""
        ready = library.ready.is_set()
        return {"suggestion": engine.suggest(q, Options(fold=fold)) if ready else None}

    @app.get("/api/titles")
    def titles(q: str, size: Annotated[int, Query(ge=1, le=20)] = 6) -> list[dict[str, Any]]:
        """Gợi ý trong lúc gõ: các tài liệu có tên khớp với phần đã gõ, không phân biệt dấu."""
        return store.complete_title(q, size)

    # ---- tài liệu ----------------------------------------------------------------------

    @app.get("/api/documents")
    def documents(
        title: str = "",
        page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
        size: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> dict[str, Any]:
        total, rows = store.list_page((page - 1) * size, size, title)
        return {"total": total, "page": page, "has_more": page * size < total, "documents": rows}

    @app.get("/api/documents/{doc_id}")
    def document(
        doc_id: int,
        q: str = "",
        mode: Mode = "auto",
        fold: bool = True,
        delta: Annotated[int, Query(ge=0, le=2)] = 0,
    ) -> dict[str, Any]:
        """Toàn văn, tô sáng các từ của truy vấn nếu có."""
        row = store.get(doc_id)
        if row is None:
            raise HTTPException(404, "Tài liệu này không còn trong kho.")
        hits = []
        if q.strip():
            found = engine.search(q, 1, 0, mode, Options(fold=fold, delta=delta))
            hits = engine.hits(found, [doc_id])[doc_id]
        return {
            "id": doc_id,
            "title": row["title"],
            "source": row["source"],
            "added_at": row["added_at"],
            "text": _pieces(highlight(row["text"], hits, count_tokens(row["title"]))),
        }

    @app.post("/api/documents")
    def upload(files: list[UploadFile]) -> list[dict[str, Any]]:
        """Nạp nhiều tệp; tệp nào lỗi thì báo lỗi riêng tệp đó, các tệp khác vẫn được nạp."""
        if len(files) > MAX_FILES:
            raise HTTPException(413, TOO_MANY_FILES)
        return _ingest_all(library, ((f.filename or "", f.file.read(loaders.MAX_BYTES + 1)) for f in files))

    @app.post("/api/documents/samples")
    def add_samples() -> list[dict[str, Any]]:
        """Nạp bộ tài liệu mẫu đi kèm chương trình."""
        paths = sorted(p for p in SAMPLES.iterdir() if p.suffix in loaders.READERS)
        return _ingest_all(library, ((path.name, path.read_bytes()) for path in paths))

    @app.delete("/api/documents/{doc_id}", status_code=204)
    def delete(doc_id: int) -> None:
        if not library.delete(doc_id):
            raise HTTPException(404, "Tài liệu này không còn trong kho.")

    # ---- quản trị ----------------------------------------------------------------------

    @app.get("/api/stats")
    def stats() -> dict[str, Any]:
        return {
            "ready": library.ready.is_set(),
            "index": library.index_sizes(),
            "timing": library.timing_summary(),
        }

    @app.post("/api/compact", status_code=204)
    def compact() -> None:
        library.compact()

    # ---- đánh giá ----------------------------------------------------------------------

    def runs() -> dict[str, evaluation.System]:
        return evaluation.systems(engine, library.folder / "runs")

    def topic_query(topic_id: int) -> str:
        for topic in store.topics():
            if topic["id"] == topic_id:
                return str(topic["query"])
        raise HTTPException(404, "Truy vấn này không còn trong danh sách.")

    @app.get("/api/topics")
    def topics() -> list[dict[str, Any]]:
        return store.topics()

    @app.post("/api/topics")
    def add_topics(items: Annotated[list[TopicIn], Field(max_length=500)]) -> dict[str, int]:
        """Thêm truy vấn; trả về số truy vấn mới và số truy vấn đã có sẵn."""
        known = {topic["query"] for topic in store.topics()}
        for item in items:
            store.add_topic(item.query, item.description)
        added = len({item.query for item in items} - known)
        return {"added": added, "existing": len(items) - added}

    @app.delete("/api/topics/{topic_id}", status_code=204)
    def delete_topic(topic_id: int) -> None:
        if not store.delete_topic(topic_id):
            raise HTTPException(404, "Truy vấn này không còn trong danh sách.")

    @app.get("/api/topics/{topic_id}/pool")
    def topic_pool(topic_id: int, annotator: Annotator) -> list[dict[str, Any]]:
        """Tài liệu cần gán nhãn, kèm nhãn của chính người này (không lộ nhãn của người khác)."""
        query = topic_query(topic_id)
        doc_ids = evaluation.pool(query, runs().values())
        rows = store.get_many(doc_ids)
        mine = {
            j["doc_id"]: j["grade"]
            for j in store.judgments()
            if j["topic_id"] == topic_id and j["annotator"] == annotator
        }
        hits = engine.hits(engine.ranked(query, 1), rows)
        return [
            {
                "id": doc,
                "title": rows[doc]["title"],
                "source": rows[doc]["source"],
                "snippet": _pieces(
                    make_snippet(rows[doc]["text"], hits[doc], count_tokens(rows[doc]["title"]), width=90)
                ),
                "grade": mine.get(doc),
            }
            for doc in doc_ids
            if doc in rows
        ]

    @app.put("/api/topics/{topic_id}/judgments", status_code=204)
    def judge(topic_id: int, item: JudgmentIn) -> None:
        topic_query(topic_id)
        if store.get(item.doc_id) is None:
            raise HTTPException(404, "Tài liệu này không còn trong kho.")
        store.judge(topic_id, item.doc_id, item.annotator, item.grade)

    @app.get("/api/judgments.csv")
    def export_judgments() -> Response:
        """Mọi nhãn, để nộp kèm báo cáo và chạy lại phép đánh giá.

        Truy vấn và tên người gán có dấu nháy đơn thêm ở trước nếu bảng tính có thể hiểu nhầm là công thức
        (``evaluation.to_cell``); chương trình đọc lại tệp này bỏ dấu đó bằng ``evaluation.from_cell``.
        """
        queries = {t["id"]: t["query"] for t in store.topics()}
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["query", "doc_id", "annotator", "grade", "judged_at"])
        for j in store.judgments():
            query, annotator = evaluation.to_cell(queries[j["topic_id"]]), evaluation.to_cell(j["annotator"])
            writer.writerow([query, j["doc_id"], annotator, j["grade"], j["judged_at"]])
        return Response(
            buffer.getvalue().encode("utf-8-sig"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="visearch-judgments.csv"'},
        )

    @app.get("/api/evaluation")
    def evaluate(k: Annotated[int, Query(ge=1, le=100)] = 10) -> dict[str, Any]:
        return evaluation.evaluate_systems(store.topics(), store.judgments(), runs(), k)

    app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app


def _ingest_all(library: Library, files: Iterable[tuple[str, bytes]]) -> list[dict[str, Any]]:
    """Nạp từng tệp rồi mới lưu chỉ mục, một lần cho cả lượt: mỗi lần lưu phải chờ đĩa ghi xong."""
    answers = [_ingest(library, filename, data) for filename, data in files]
    if any(answer["ok"] for answer in answers):
        library.save()
    return answers


def _ingest(library: Library, filename: str, data: bytes) -> dict[str, Any]:
    name = PurePath(filename.replace("\\", "/")).name or "không tên"
    try:
        text, note = loaders.load(name, data)
        doc_id = library.add(PurePath(name).stem, text, name)
    except DuplicateDocument as error:
        return {"name": name, "ok": False, "id": error.doc_id, "message": "Nội dung này đã có trong kho."}
    except loaders.LoadError as error:
        return {"name": name, "ok": False, "message": str(error)}
    except Exception:  # một tệp gặp lỗi lạ không được làm mất kết quả của các tệp cùng lượt
        log.exception("Lỗi khi nạp %r", name)
        message = "Máy chủ gặp lỗi khi nạp tệp này. Hãy thử nạp lại riêng tệp này."
        return {"name": name, "ok": False, "message": message}
    return {"name": name, "ok": True, "id": doc_id} | ({"note": note} if note else {})


# ---- chuyển sang JSON ----------------------------------------------------------------------


def _pieces(pieces: Iterable[Piece]) -> list[dict[str, Any]]:
    return [{"text": piece.text, "hit": piece.hit} for piece in pieces]


def _tree(node: Node) -> dict[str, Any]:
    """Cây truy vấn đúng như người dùng viết."""
    match node:
        case Term() | Phrase():
            return {"op": "TỪ" if isinstance(node, Term) else "CỤM TỪ", "label": to_text(node), "children": []}
        case Not(child):
            return {"op": "NOT", "label": "", "children": [_tree(child)]}
        case And(children) | Or(children):
            op = "AND" if isinstance(node, And) else "OR"
            return {"op": op, "label": "", "children": [_tree(child) for child in children]}
    raise AssertionError(node)


def _plan_text(node: Node, complemented: bool = False) -> str:
    """Kế hoạch đã tối ưu viết bằng ký hiệu tập hợp."""

    def wrap(child: Node) -> str:
        text = _plan_text(child)
        return text if isinstance(child, (Term, Phrase)) else f"({text})"

    match node:
        case And(children):
            text = " ∩ ".join(map(wrap, children))
        case Or(children):
            text = " ∪ ".join(map(wrap, children))
        case Diff(left, right):
            text = f"{wrap(left)} ∖ {wrap(right)}"
        case _:
            text = to_text(node)
    if complemented:
        return f"D ∖ {text if isinstance(node, (Term, Phrase)) else f'({text})'}"
    return text


# ---- bảo vệ và báo lỗi ---------------------------------------------------------------------


def _protect(app: FastAPI, allowed_hosts: Sequence[str]) -> None:
    """Chặn trang web lạ mở trong cùng trình duyệt đọc hay ghi kho qua máy chủ cục bộ.

    Trang lạ có thể trỏ tên miền của chính nó về 127.0.0.1 để được coi là cùng nguồn (DNS rebinding), nên
    ngoài nguồn của lệnh ghi còn phải kiểm tên máy trong mọi yêu cầu.
    """
    allowed = {host.lower() for host in allowed_hosts}

    @app.middleware("http")
    async def check(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        host, origin = request.headers.get("host", ""), request.headers.get("origin")
        name = re.sub(r":\d+$", "", host.lower())
        writes = request.method not in ("GET", "HEAD", "OPTIONS")
        response: Response
        if name not in allowed:
            message = f"Tên máy “{name}” chưa được phép. Người mở máy chủ cần chạy lại với --allow-host {name}."
            response = JSONResponse({"message": message}, 400)
        elif writes and origin is not None and urlsplit(origin).netloc != host:
            response = JSONResponse({"message": "Yêu cầu đến từ một trang web khác nên bị từ chối."}, 403)
        else:
            response = await call_next(request)
        response.headers.update(HEADERS)
        return response


# Tên các giá trị gửi tới API, dùng khi báo cho người dùng giá trị nào sai.
NAMES = {
    "q": "truy vấn",
    "query": "truy vấn",
    "description": "mô tả",
    "mode": "cách tìm",
    "model": "cách tính điểm",
    "fold": "lựa chọn bỏ dấu",
    "delta": "số lỗi gõ cho phép",
    "page": "số trang",
    "size": "số kết quả mỗi trang",
    "k": "số kết quả được chấm",
    "files": "tệp cần nạp",
    "doc_id": "số hiệu tài liệu",
    "topic_id": "số hiệu truy vấn",
    "annotator": "tên người gán nhãn",
    "grade": "mức liên quan",
}
# Lời báo có sẵn của Starlette và FastAPI mà người dùng có thể gặp, nhận ra theo phần đầu.
TRANSLATIONS = {
    "Not Found": "Không có địa chỉ này trên máy chủ.",
    "Method Not Allowed": "Địa chỉ này không nhận kiểu yêu cầu vừa gửi.",
    "Too many files": TOO_MANY_FILES,
}


def _explain_errors(app: FastAPI) -> None:
    """Mọi lỗi đều trả về JSON có ``message`` để giao diện hiện cho người dùng."""

    @app.exception_handler(QueryError)
    async def query_error(_: Request, error: QueryError) -> JSONResponse:
        return JSONResponse({"message": error.message, "position": error.position}, 400)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, error: StarletteHTTPException) -> JSONResponse:
        message = str(error.detail)
        if message.isascii():  # lời báo của ứng dụng này luôn có dấu tiếng Việt
            known = (ours for theirs, ours in TRANSLATIONS.items() if message.startswith(theirs))
            message = next(known, "Máy chủ không đọc được yêu cầu này.")
        return JSONResponse({"message": message}, error.status_code, error.headers)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"message": " ".join(map(_invalid_value, error.errors()[:3]))}, 422)

    @app.exception_handler(OverflowError)
    async def number_too_large(_: Request, error: OverflowError) -> JSONResponse:
        # SQLite chỉ giữ số nguyên 64 bit, nên số lớn hơn không thể là số hiệu của thứ gì trong kho.
        return JSONResponse({"message": "Không có tài liệu hay truy vấn nào mang số hiệu này."}, 404)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, error: Exception) -> JSONResponse:
        log.error("Lỗi ngoài dự kiến", exc_info=error)
        return JSONResponse({"message": "Máy chủ gặp lỗi khi xử lý yêu cầu này."}, 500)


def _invalid_value(error: dict[str, Any]) -> str:
    """Viết một lỗi kiểm tra đầu vào thành câu cho người dùng, kèm số dòng nếu giá trị nằm trong danh sách."""
    name, limits = NAMES.get(error["loc"][-1], "dữ liệu gửi lên"), error.get("ctx", {})
    match error["type"]:
        case "missing":
            text = f"thiếu {name}"
        case "string_too_short":
            text = f"{name} còn để trống"
        case "string_too_long":
            text = f"{name} dài quá {limits['max_length']} ký tự"
        case "too_long":
            text = f"danh sách dài quá {limits['max_length']} dòng, hãy chia ra gửi nhiều lần"
        case "greater_than_equal":
            text = f"{name} không được nhỏ hơn {limits['ge']}"
        case "less_than_equal":
            text = f"{name} không được lớn hơn {limits['le']}"
        case _:
            text = f"{name} không hợp lệ"
    match error["loc"]:
        case ("body", int(row), str()):
            return f"Dòng {row + 1}: {text}."
    return f"{text[0].upper()}{text[1:]}."
