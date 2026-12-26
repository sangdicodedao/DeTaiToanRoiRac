"""F2: phân tích truy vấn thành cây biểu thức."""

from __future__ import annotations

import unicodedata

import pytest
from hypothesis import given

from visearch.core.query import (
    MAX_DEPTH,
    MAX_QUERY_LENGTH,
    And,
    Diff,
    Node,
    Not,
    Or,
    Phrase,
    QueryError,
    Term,
    has_operators,
    has_phrase,
    parse,
    positive_leaves,
    to_text,
)

from .strategies import queries

A, B, C = Term("a"), Term("b"), Term("c")


@pytest.mark.parametrize(
    ("text", "tree"),
    [
        ("a", A),
        ("a AND b OR c", Or((And((A, B)), C))),
        ("a OR b AND c", Or((A, And((B, C))))),
        ("a AND (b OR c)", And((A, Or((B, C))))),
        ("a b c", And((A, B, C))),
        ("a NOT b", And((A, Not(B)))),
        ("NOT a AND b", And((Not(A), B))),
        ("NOT NOT a", Not(Not(A))),
        ("NOT (a OR b)", Not(Or((A, B)))),
        ('"Đại  Học" c', And((Phrase(("đại", "học")), C))),
        ('"a"', Term("a", 0)),
        ("“Đại học” OR „a“", Or((Phrase(("đại", "học")), Term("a", 0)))),
        ("a - b & c ...", And((A, B, C))),
        ("a, (b); c.", And((A, B, C))),
        ("Hoà~1", Term("hòa", 1)),
        ("a~2 OR b", Or((Term("a", 2), B))),
        ("việt-nhật", Phrase(("việt", "nhật"))),
        ("and or not", And((Term("and"), Term("or"), Term("not")))),
        ("((a))", A),
        ("Th*NG", Term("th*ng")),
        ("NOT *a** b", And((Not(Term("*a*")), B))),
        ('"Đại h* quốc gia" OR "a*"', Or((Phrase(("đại", "h*", "quốc", "gia")), Term("a*", 0)))),
        ("a * b", And((A, B))),
        ("c*-a", Phrase(("c*", "a"))),
    ],
)
def test_parse(text: str, tree: Node) -> None:
    assert parse(text) == tree


@pytest.mark.parametrize(
    ("text", "position", "message"),
    [
        ("", 0, "ít nhất một từ"),
        ("   ", 0, "ít nhất một từ"),
        ("a AND", 5, "Sau “AND” còn thiếu"),
        ("AND a", 0, "Trước “AND” còn thiếu"),
        ("a OR OR b", 5, "Trước “OR” còn thiếu"),
        ("a AND NOT", 9, "Sau “NOT” còn thiếu"),
        ("a (", 3, "Sau “\\(” còn thiếu"),
        ("a ()", 3, "Trước “\\)” còn thiếu"),
        ("(a OR b", 0, "ngoặc đóng"),
        ("a)", 1, "Thừa"),
        ('a "b c', 2, "ngoặc kép"),
        ("...", 0, "ít nhất một từ"),
        ('a ""', 2, "không chứa âm tiết"),
        ("việt-nhật~1", 0, "từng âm tiết"),
        ('"a b"~1', 5, "từng âm tiết"),
        ("(a OR b)~1", 8, "từng âm tiết"),
        ("b a~3", 2, "1 hoặc 2, ví dụ a~1"),
        ("b a*~1", 2, "dấu \\* hoặc dấu ~"),
        ('b "đại * học"', 7, "dính với chữ"),
        ("a\u200b AND", 6, "còn thiếu một từ"),
        ("😀 a AND", 7, "còn thiếu một từ"),
        (unicodedata.normalize("NFD", "ế AND"), 7, "còn thiếu một từ"),
        ("a " * MAX_QUERY_LENGTH, MAX_QUERY_LENGTH, "dài quá"),
        ("NOT " * (MAX_DEPTH + 1) + "a", 4 * MAX_DEPTH, "quá sâu"),
    ],
)
def test_errors_say_what_and_where(text: str, position: int, message: str) -> None:
    with pytest.raises(QueryError, match=message) as caught:
        parse(text)
    assert caught.value.position == position


@pytest.mark.parametrize(
    ("text", "operators", "phrase"),
    [
        ("a AND b", True, False),
        ("NOT a", True, False),
        ("a OR(b)", True, False),
        ("“a”AND“b”", True, True),
        ("a~1 b", True, False),
        ("2~1", True, False),
        ("a~3", True, False),
        ('"a b"~2', True, True),
        ('có cụm "a b"', False, True),
        ("có cụm “a”", False, True),
        ("ANDROID and not", False, False),
        ("khoảng ~5 người", False, False),
        ("từ 3~5 người", False, False),
        ("(a) b", False, False),
        ('màn hình 24" và 27"', False, False),
        ('a "..." b', False, False),
        ("a~b", False, False),
        ("a* b", True, False),
        ("(*a)", True, False),
        ('"a *b"', True, True),
        ("a * b", False, False),
        ("* a", False, False),
    ],
)
def test_query_language_is_recognised(text: str, operators: bool, phrase: bool) -> None:
    """Chỉ những dấu hiệu chắc chắn mới biến câu người dùng gõ thành truy vấn Boole."""
    assert has_operators(text) == operators
    assert has_phrase(text) == phrase


def test_long_flat_queries_do_not_hit_the_depth_limit() -> None:
    assert parse(" OR ".join("a" * (MAX_DEPTH + 5))) == Or((A,) * (MAX_DEPTH + 5))


@given(queries)
def test_writing_and_parsing_are_inverse(tree: Node) -> None:
    assert parse(to_text(tree)) == tree


def test_difference_is_written_for_display_only() -> None:
    assert to_text(Diff(And((A, B)), C)) == "(a AND b) TRỪ c"


def test_positive_leaves_follow_the_parity_of_not() -> None:
    query = parse('a AND NOT (b OR NOT "c d") AND NOT NOT a~1 AND a')
    assert positive_leaves(query) == [A, Phrase(("c", "d")), Term("a", 1)]
    assert positive_leaves(Diff(A, Not(B))) == [A, B]
