"""R2, R6: giao diện REST trên kho tạm, từ tải tệp tới đánh giá."""

from __future__ import annotations

import csv
import io
import json
import math
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from visearch.core.index import Index
from visearch.core.segment import K1, B
from visearch.service import evaluation, loaders
from visearch.service.app import MAX_FILES, SAMPLES, STATIC, create_app

from .files import blank_pdf, docx_bytes

BASE = "http://127.0.0.1"


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(tmp_path), base_url=BASE, raise_server_exceptions=False) as client:
        client.app.state.library.ready.wait(60)  # type: ignore[attr-defined]
        yield client


def upload(client: TestClient, **files: str | bytes) -> list[dict[str, Any]]:
    parts = [
        ("files", (name.replace("_", "."), text.encode() if isinstance(text, str) else text))
        for name, text in files.items()
    ]
    response = client.post("/api/documents", files=parts)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def filled(client: TestClient) -> TestClient:
    upload(
        client,
        quyche_txt="Quy chế mượn sách. Sinh viên được mượn tối đa năm cuốn sách.",
        thongbao_txt="Thông báo nghỉ lễ. Phòng đọc đóng cửa hai ngày.",
        huongdan_txt="Hướng dẫn tra cứu. Sinh viên tra cứu sách trên máy tính ở phòng đọc.",
    )
    return client


def text_of(pieces: list[dict[str, Any]]) -> str:
    return "".join(piece["text"] for piece in pieces)


def hits_of(pieces: list[dict[str, Any]]) -> list[str]:
    return [piece["text"] for piece in pieces if piece["hit"]]


def search(client: TestClient, q: str, **parameters: Any) -> dict[str, Any]:
    response = client.get("/api/search", params={"q": q, **parameters})
    assert response.status_code == 200, response.text
    return response.json()


def test_upload_reports_every_file_separately(client: TestClient) -> None:
    long_name = "..\\..\\bí mật.txt"
    answer = client.post(
        "/api/documents",
        files=[
            ("files", ("a.docx", docx_bytes("Nội dung tệp Word"))),
            ("files", ("quét.pdf", blank_pdf())),
            ("files", ("a.txt", "Nội dung".encode())),
            ("files", ("a.txt", "Nội dung".encode())),
            ("files", (long_name, "Đường dẫn lạ".encode())),
        ],
    ).json()
    assert [item["ok"] for item in answer] == [True, False, True, False, True]
    assert "ảnh quét" in answer[1]["message"]
    assert answer[3]["id"] == answer[2]["id"], "tệp trùng chỉ tới tài liệu đã có"
    assert answer[4]["name"] == "bí mật.txt"
    listing = client.get("/api/documents").json()
    assert listing["total"] == 3
    assert [row["title"] for row in listing["documents"]] == ["bí mật", "a", "a"]


def test_one_failing_file_does_not_stop_the_others(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    read = loaders.load

    def load(name: str, data: bytes) -> loaders.Loaded:
        if name == "hỏng.txt":
            raise RuntimeError("đường dẫn nội bộ C:\\bí mật")
        return read(name, data)

    monkeypatch.setattr(loaders, "load", load)
    answer = upload(client, trước_txt="Đứng trước", hỏng_txt="Gây lỗi lạ", sau_txt="Đứng sau")
    assert [item["ok"] for item in answer] == [True, False, True]
    assert "Hãy thử nạp lại" in answer[1]["message"]
    assert "bí mật" not in answer[1]["message"]
    assert "bí mật" in caplog.text, "nhật ký của máy chủ phải có nguyên nhân"
    assert [row["title"] for row in client.get("/api/documents").json()["documents"]] == ["sau", "trước"]


def test_text_in_old_fonts_is_converted_and_noted(client: TestClient) -> None:
    old, new = upload(client, cũ_txt="Quy chÕ m\u00adîn s¸ch".encode("cp1252"), mới_txt="Quy chế")
    assert ".VnTime" in old["note"]
    assert "note" not in new
    assert hits_of(search(client, "mượn sách")["results"][0]["snippet"]) == ["mượn sách"]


@pytest.mark.parametrize(("count", "status"), [(MAX_FILES + 1, 413), (1001, 400)])
def test_too_many_files(client: TestClient, count: int, status: int) -> None:
    """Từ tệp thứ 1001, thư viện đọc biểu mẫu từ chối trước cả ứng dụng."""
    answer = client.post("/api/documents", files=[("files", (f"{i}.txt", b"x")) for i in range(count)])
    assert answer.status_code == status
    assert answer.json() == {"message": "Mỗi lần chỉ tải lên tối đa 50 tệp."}


def test_boolean_search_returns_trees_and_highlights(filled: TestClient) -> None:
    answer = search(filled, '"sinh viên" AND NOT "phòng đọc"')
    assert (answer["mode"], answer["total"], answer["has_more"]) == ("boolean", 1, False)
    assert answer["query_text"] == '"sinh viên" AND NOT "phòng đọc"'
    assert answer["plan_text"] == '"sinh viên" ∖ "phòng đọc"'
    assert answer["query_tree"]["op"] == "AND"
    assert [child["op"] for child in answer["query_tree"]["children"]] == ["CỤM TỪ", "NOT"]
    assert answer["plan_tree"]["op"] == "HIỆU"
    assert answer["plan_tree"]["size"] == 1
    (result,) = answer["results"]
    assert text_of(result["title"]) == "quyche"
    assert hits_of(result["snippet"]) == ["Sinh viên"]
    assert sum(reason["score"] for reason in result["reasons"]) == pytest.approx(result["score"])


@pytest.mark.parametrize(
    ("query", "plan"),
    [
        ("NOT sách", "D ∖ sách"),
        ("NOT (sách AND phòng)", "D ∖ (sách ∩ phòng)"),
        ("sách AND (phòng OR lễ)", "sách ∩ (lễ ∪ phòng)"),
        ("(sách AND NOT lễ) OR phòng", "(sách ∖ lễ) ∪ phòng"),
    ],
)
def test_plans_are_written_with_set_notation(filled: TestClient, query: str, plan: str) -> None:
    def parts(text: str) -> list[str]:
        return sorted(re.findall(r"\w+|[∩∪∖()]", text))

    assert parts(search(filled, query)["plan_text"]) == parts(plan)


def test_ranked_search_and_paging(filled: TestClient) -> None:
    whole = search(filled, "sinh vien phong doc")
    assert whole["mode"] == "ranked"
    assert whole["query_tree"] is None
    assert whole["scored"] <= whole["postings"]
    assert {row["term"] for row in whole["expansions"]} == {"vien", "phong", "doc"}, "sinh không có dạng khác"
    first, second = (search(filled, "sinh vien phong doc", size=2, page=page) for page in (1, 2))
    assert (first["has_more"], second["has_more"]) == (True, False)
    pages = first["results"] + second["results"]
    assert [r["id"] for r in pages] == [r["id"] for r in whole["results"]]


def test_every_variant_used_is_counted(client: TestClient) -> None:
    """Trang kết quả chỉ kể tên vài dạng gần giống, nhưng con số đi kèm là số dạng đã dùng."""
    forms = {f"b{vowel}" for vowel in "àáảãạăằắẳẵặâầấẩẫậ"}
    upload(client, a_txt=" ".join(forms))
    (row,) = search(client, "ba")["expansions"]
    assert row["count"] == len(forms) == 17
    assert {variant["text"] for variant in row["variants"]} <= forms


def test_scores_can_be_checked_by_hand(filled: TestClient) -> None:
    """Bảng “vì sao” của từ “sách”: hai lần trong bài 1 dài 14 từ, một lần trong bài 3 dài 16 từ."""
    answer = search(filled, "sách")
    reasons = {row["id"]: row["reasons"][0] for row in answer["results"]}
    counted = {doc: (why["tf"], why["df"], why["length"]) for doc, why in reasons.items()}
    assert counted == {1: (2, 2, 14), 3: (1, 2, 16)}
    assert (answer["postings"], answer["matched"], answer["scored"]) == (2, 2, 2)
    assert answer["avgdl"] == pytest.approx((14 + 11 + 16) / 3)
    for row in answer["results"]:
        why = reasons[row["id"]]
        assert why["idf"] == pytest.approx(math.log(1 + (3 - 2 + 0.5) / (2 + 0.5)))
        saturation = why["tf"] * (K1 + 1) / (why["tf"] + K1 * (1 - B + B * why["length"] / answer["avgdl"]))
        assert row["score"] == pytest.approx(why["idf"] * saturation)
    for row in search(filled, "sách", model="tfidf")["results"]:
        assert row["reasons"][0]["idf"] == pytest.approx(math.log(3 / 2))
        assert row["score"] == pytest.approx(reasons[row["id"]]["tf"] * math.log(3 / 2))


def test_a_title_equal_to_the_query_is_marked(client: TestClient) -> None:
    upload(client, **{"Kỳ Hoa.txt": "Một xã", "Hoa Kỳ.txt": "Một nước", "Tin.txt": "Hoa Kỳ"})
    for query in ("hoa ky", '"Hoa Kỳ"'):
        rows = {text_of(row["title"]): row for row in search(client, query)["results"]}
        assert next(iter(rows)) == "Hoa Kỳ"
        assert [title for title, row in rows.items() if row["same_title"]] == ["Hoa Kỳ"]


def test_search_options(filled: TestClient) -> None:
    assert search(filled, "sach", fold=False)["results"] == []
    assert len(search(filled, "sach")["results"]) == 2
    assert search(filled, "sácch")["results"] == []
    assert len(search(filled, "sácch", delta=1)["results"]) == 2


def test_errors_are_json_with_a_message(filled: TestClient) -> None:
    broken = filled.get("/api/search", params={"q": "(sách OR"})
    assert broken.status_code == 400
    assert broken.json() == {
        "message": "Sau “OR” còn thiếu một từ.",
        "position": 8,
    }
    for path, status in {
        "/api/search": 422,
        "/api/search?q=a&delta=3": 422,
        "/api/search?q=a&size=1000": 422,
        "/api/khong-co": 404,
        "/api/documents/99": 404,
        "/api/topics/99/pool?annotator=An": 404,
    }.items():
        answer = filled.get(path)
        assert answer.status_code == status, path
        assert answer.json()["message"]
    assert filled.delete("/api/documents/99").status_code == 404
    assert filled.delete("/api/topics/99").status_code == 404


@pytest.mark.parametrize(
    ("method", "path", "body", "message"),
    [
        ("GET", "/api/search", None, "Thiếu truy vấn."),
        ("GET", "/api/search?q=a&delta=3", None, "Số lỗi gõ cho phép không được lớn hơn 2."),
        ("GET", "/api/search?q=a&page=0", None, "Số trang không được nhỏ hơn 1."),
        ("GET", "/api/search?q=a&mode=khac", None, "Cách tìm không hợp lệ."),
        ("GET", "/api/documents/abc", None, "Số hiệu tài liệu không hợp lệ."),
        ("POST", "/api/documents", None, "Thiếu tệp cần nạp."),
        ("POST", "/api/topics", [{"query": "a"}, {"query": "a" * 501}], "Dòng 2: truy vấn dài quá 500 ký tự."),
        ("POST", "/api/topics", [{"query": "a"}, {"query": " \t"}], "Dòng 2: truy vấn còn để trống."),
        ("POST", "/api/topics", [{"query": "a"}] * 501, "Danh sách dài quá 500 dòng, hãy chia ra gửi nhiều lần."),
        ("POST", "/api/topics", "a", "Dữ liệu gửi lên không hợp lệ."),
        ("GET", "/api/topics/1/pool?annotator=%20", None, "Tên người gán nhãn còn để trống."),
        (
            "PUT",
            "/api/topics/1/judgments",
            {"doc_id": 1, "annotator": "  ", "grade": 3},
            "Tên người gán nhãn còn để trống. Mức liên quan không được lớn hơn 2.",
        ),
    ],
)
def test_invalid_values_are_explained(client: TestClient, method: str, path: str, body: Any, message: str) -> None:
    answer = client.request(method, path, json=body)
    assert (answer.status_code, answer.json()) == (422, {"message": message})
    assert client.get("/api/topics").json() == []


@pytest.mark.parametrize(
    ("method", "path", "status", "message"),
    [
        ("GET", "/api/khong-co", 404, "Không có địa chỉ này trên máy chủ."),
        ("GET", "/khong-co.html", 404, "Không có địa chỉ này trên máy chủ."),
        ("PUT", "/api/compact", 405, "Địa chỉ này không nhận kiểu yêu cầu vừa gửi."),
    ],
)
def test_wrong_addresses_are_explained(client: TestClient, method: str, path: str, status: int, message: str) -> None:
    answer = client.request(method, path)
    assert (answer.status_code, answer.json()) == (status, {"message": message})


@pytest.mark.parametrize("number", [2**63, 10**30])
def test_numbers_too_large_for_the_store(filled: TestClient, number: int) -> None:
    filled.post("/api/topics", json=[{"query": "sách"}])
    body = {"doc_id": number, "annotator": "An", "grade": 1}
    for answer in (
        filled.get(f"/api/documents/{number}"),
        filled.delete(f"/api/documents/{number}"),
        filled.delete(f"/api/topics/{number}"),
        filled.get(f"/api/topics/{number}/pool?annotator=An"),
        filled.put("/api/topics/1/judgments", json=body),
    ):
        assert answer.status_code == 404
        assert "message" in answer.json()
    listing = filled.get("/api/documents", params={"page": number})
    assert (listing.status_code, listing.json()) == (422, {"message": "Số trang không được lớn hơn 1000000."})


def test_unexpected_errors_do_not_leak_details(filled: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: object, **__: object) -> None:
        raise RuntimeError("đường dẫn nội bộ C:\\bí mật")

    monkeypatch.setattr(filled.app.state.library.engine, "search", fail)  # type: ignore[attr-defined]
    answer = filled.get("/api/search?q=a")
    assert answer.status_code == 500
    assert answer.json() == {"message": "Máy chủ gặp lỗi khi xử lý yêu cầu này."}


def test_suggestions(filled: TestClient) -> None:
    assert filled.get("/api/suggest?q=sinh viênn").json() == {"suggestion": "sinh viên"}
    assert filled.get("/api/suggest?q=sinh viên").json() == {"suggestion": None}
    filled.app.state.library.ready.clear()  # type: ignore[attr-defined]
    assert filled.get("/api/suggest?q=sinh viênn").json() == {"suggestion": None}


def test_titles_are_offered_while_typing(filled: TestClient) -> None:
    answer = filled.get("/api/titles", params={"q": "quy"}).json()
    assert [row["title"] for row in answer] == ["quyche"]
    assert text_of(filled.get(f"/api/documents/{answer[0]['id']}").json()["text"]).startswith("Quy chế")
    assert filled.get("/api/titles?q=không+có").json() == []
    assert filled.get("/api/titles?q=quy&size=21").status_code == 422


def test_a_known_word_is_questioned_only_on_strong_evidence(client: TestClient) -> None:
    """“chiến” có trong nhiều bài hơn “chiên” 25 lần, chưa đủ để coi “chiên” là gõ sai dấu."""
    upload(client, chiên_txt="chiên", **{f"{i}_txt": "chiến" for i in range(25)})
    assert client.get("/api/suggest?q=chiên").json() == {"suggestion": None}


def test_reading_and_deleting_a_document(filled: TestClient) -> None:
    listing = filled.get("/api/documents", params={"title": "quy"}).json()
    assert listing["total"] == 1
    doc = listing["documents"][0]["id"]
    row = filled.get(f"/api/documents/{doc}", params={"q": "muon"}).json()
    assert text_of(row["text"]).startswith("Quy chế")
    assert hits_of(row["text"]) == ["mượn", "mượn"]
    for options, hits in {
        "": [],
        "q=muon&fold=false": [],
        "q=mượnn": [],
        "q=mượnn&delta=1": ["mượn", "mượn"],
    }.items():
        assert hits_of(filled.get(f"/api/documents/{doc}?{options}").json()["text"]) == hits, options
    assert filled.delete(f"/api/documents/{doc}").status_code == 204
    assert filled.get(f"/api/documents/{doc}").status_code == 404
    assert search(filled, "mượn")["results"] == []


def test_statistics_and_compaction(filled: TestClient) -> None:
    search(filled, "sách")
    stats = filled.get("/api/stats").json()
    assert stats["ready"] is True
    assert stats["index"]["n_docs"] == 3
    assert stats["timing"]["count"] == 1
    assert filled.post("/api/compact").status_code == 204
    assert len(filled.get("/api/stats").json()["index"]["segments"]) == 1


def test_timing_summary(client: TestClient) -> None:
    for millis in range(1, 102):
        client.app.state.library.record(millis, millis / 2)  # type: ignore[attr-defined]
    timing = client.get("/api/stats").json()["timing"]
    expected = {"count": 101, "q1": 26, "median": 51, "q3": 76, "p95": 96, "max": 101, "index_median": 25.5}
    assert {name: timing[name] for name in expected} == expected


def test_samples_can_be_loaded_once(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    saved, save = [], Index.save

    def recorded(index: Index, folder: Path, owner: str = "") -> None:
        saved.append(folder.name)
        save(index, folder, owner)

    monkeypatch.setattr(Index, "save", recorded)
    first = client.post("/api/documents/samples").json()
    assert len(first) == len(list(SAMPLES.iterdir())) == 9
    assert all(item["ok"] for item in first)
    again = client.post("/api/documents/samples").json()
    assert not any(item["ok"] for item in again)
    assert [item["id"] for item in again] == [item["id"] for item in first]
    assert saved == ["index", "titles"], "chín tệp chỉ lưu chỉ mục một lần, nạp lại toàn tệp trùng thì không lưu"


def test_judging_and_evaluation(filled: TestClient, tmp_path: Path) -> None:
    queries = [{"query": "mượn sách", "description": "Quy định mượn"}, {"query": "phòng đọc"}]
    assert filled.post("/api/topics", json=queries).json() == {"added": len(queries), "existing": 0}
    topics = filled.get("/api/topics").json()
    assert [t["query"] for t in topics] == ["mượn sách", "phòng đọc"]
    topic = topics[0]["id"]

    (tmp_path / "runs").mkdir()
    others = {"Hệ khác": {"Mượn  sách": [2]}, "Hệ thiếu": {"phòng đọc": [1]}, "Hệ hỏng": {"mượn sách": [None]}}
    for name, results in others.items():
        run = {"system": name, "results": results}
        (tmp_path / "runs" / f"{name}.json").write_text(json.dumps(run), encoding="utf-8")

    def pool(annotator: str) -> dict[int, dict[str, Any]]:
        answer = filled.get(f"/api/topics/{topic}/pool", params={"annotator": annotator})
        return {item["id"]: item for item in answer.json()}

    assert pool("An").keys() == {1, 2, 3}
    assert "mượn sách" in hits_of(pool("An")[1]["snippet"])

    left = []
    for annotator, grades in {"An": {1: 2, 2: 0, 3: 1}, "Bình": {1: 2, 2: 0, 3: 0}}.items():
        for doc, grade in grades.items():
            body = {"doc_id": doc, "annotator": annotator, "grade": grade}
            assert filled.put(f"/api/topics/{topic}/judgments", json=body).status_code == 204
            left.append([row["left"] for row in filled.get("/api/evaluation").json()["unfinished"]])
    assert left == [[2], [1], [], [2], [1], []]
    assert {doc: item["grade"] for doc, item in pool("Bình").items()} == {1: 2, 2: 0, 3: 0}
    assert {item["grade"] for item in pool("Chi").values()} == {None}, "không lộ nhãn của người khác"

    report = filled.get("/api/evaluation?k=1").json()
    assert (report["n_topics"], report["n_judgments"]) == (1, 6)
    assert report["agreement"][0]["count"] == 3
    scores = {s["system"]: (s["ndcg"], s["missing"]) for s in report["systems"]}
    ours = ["ViSearch BM25", "ViSearch BM25, không cộng điểm tên bài", "ViSearch TF-IDF"]
    assert scores == dict.fromkeys(ours, (1, 0)) | {"Hệ khác": (0, 0), "Hệ thiếu": (0, 1)}

    exported = filled.get("/api/judgments.csv")
    assert exported.headers["content-type"] == "text/csv; charset=utf-8"
    rows = list(csv.DictReader(io.StringIO(exported.content.decode("utf-8-sig"))))
    assert len(rows) == 6
    assert (rows[0]["query"], rows[0]["doc_id"], rows[0]["annotator"], rows[0]["grade"]) == (
        "mượn sách",
        "1",
        "An",
        "2",
    )

    missing = {"doc_id": 99, "annotator": "An", "grade": 1}
    assert filled.put(f"/api/topics/{topic}/judgments", json=missing).status_code == 404
    assert filled.put(f"/api/topics/{topic}/judgments", json=missing | {"grade": 5}).status_code == 422
    assert filled.delete(f"/api/topics/{topic}").status_code == 204
    assert filled.get("/api/evaluation").json()["n_judgments"] == 0


def test_exported_labels_are_never_formulas(filled: TestClient) -> None:
    query, annotator = '=HYPERLINK("http://x","bấm")', "@An"
    filled.post("/api/topics", json=[{"query": query}])
    filled.put("/api/topics/1/judgments", json={"doc_id": 1, "annotator": annotator, "grade": 2})
    exported = filled.get("/api/judgments.csv").content.decode("utf-8-sig")
    (row,) = csv.DictReader(io.StringIO(exported))
    assert (row["query"], row["annotator"]) == (f"'{query}", f"'{annotator}")
    assert evaluation.from_cell(row["query"]) == query


def test_other_websites_cannot_write(filled: TestClient) -> None:
    for origin in ("http://evil.example", "http://127.0.0.1:9999", "null"):
        assert filled.post("/api/compact", headers={"Origin": origin}).status_code == 403
        assert filled.delete("/api/documents/1", headers={"Origin": origin}).status_code == 403
    assert filled.post("/api/compact", headers={"Origin": BASE}).status_code == 204
    assert filled.get("/api/documents").json()["total"] == 3


def test_other_host_names_are_refused(client: TestClient) -> None:
    assert client.get("/api/topics", headers={"Host": "LocalHost:8000"}).status_code == 200
    answer = client.get("/api/topics", headers={"Host": "evil.example:8000"})
    assert answer.status_code == 400
    assert "chạy lại với --allow-host evil.example." in answer.json()["message"]
    assert answer.headers["x-content-type-options"] == "nosniff"


def test_pages_are_served_with_protective_headers(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "ViSearch" in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-content-type-options"] == "nosniff"


def test_only_the_machine_readable_description_is_served(client: TestClient) -> None:
    """Trang /docs và /redoc của FastAPI tải mã từ Internet nên sẽ trắng dưới chính sách của ứng dụng."""
    assert client.get("/openapi.json").json()["info"]["title"] == "ViSearch"
    assert [client.get(path).status_code for path in ("/docs", "/redoc")] == [404, 404]


def test_the_web_page_needs_no_other_server() -> None:
    """Dùng được khi không có Internet: mọi tệp mà trang cần đều đi kèm."""
    for path in [STATIC / "index.html", *STATIC.glob("*.css"), *(STATIC / "js").glob("*.js")]:
        content = path.read_text(encoding="utf-8")
        outside = r"""(?:src|<link[^>]* href)=["']https?:|url\(["']?https?:|from ["']https?:"""
        assert not re.search(outside, content), path
        for name in re.findall(r"""(?:from|import) ["'](\.{1,2}/[^"']+)["']|url\(["']?([^"')]+)""", content):
            target = path.parent / (name[0] or name[1])
            assert target.exists(), f"{path.name} cần {target}"
