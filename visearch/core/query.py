"""Ngôn ngữ truy vấn Boole (F2): phân tích từ vựng, cú pháp và cây biểu thức.

Văn phạm (chữ hoa là toán tử; hai toán hạng đứng cạnh nhau được hiểu là AND)::

    or   := and ("OR" and)*
    and  := not (["AND"] not)*
    not  := "NOT" not | atom
    atom := "(" or ")" | '"' cụm từ '"' | từ [ "~1" | "~2" ]

Dấu câu đứng riêng ("1955 - 1975", "vàng & bạc") được bỏ qua. Trong ngoặc kép là khớp chính xác, kể cả khi
chỉ có một âm tiết. Dấu * trong một từ, ở ngoài hay trong ngoặc kép, thay cho một dãy chữ bất kỳ: "th*ng", "đại h*".

Ngữ nghĩa trên tập tài liệu D: [[t]] = I(t); [[a AND b]] = [[a]] giao [[b]];
[[a OR b]] = [[a]] hợp [[b]]; [[NOT a]] = D trừ [[a]]. Từ có dấu * ứng với hợp của I(t) trên mọi t khớp nó.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .textproc import TOKEN_RE, normalize_text, query_words

MAX_QUERY_LENGTH = 1000
MAX_DEPTH = 40  # cây được đổi sang JSON, mà thư viện chuyển đổi chỉ nhận chừng 48 tầng


@dataclass(frozen=True)
class Term:
    """Một âm tiết, hoặc một mẫu nếu có dấu *. ``delta`` là bán kính lỗi chính tả người dùng ghi cho riêng từ này: 1
    hoặc 2 khi viết ``từ~1``, 0 khi đặt từ trong ngoặc kép; None là theo mức chung của lượt tìm.
    """

    text: str
    delta: int | None = None

    @property
    def words(self) -> tuple[str, ...]:
        """Các âm tiết của lá; nhờ đó nơi dùng khỏi phải phân biệt từ với cụm từ."""
        return (self.text,)


@dataclass(frozen=True)
class Phrase:
    """Cụm từ chính xác: các âm tiết đứng liền nhau, đúng thứ tự."""

    words: tuple[str, ...]


@dataclass(frozen=True)
class Not:
    child: Node


@dataclass(frozen=True)
class And:
    children: tuple[Node, ...]


@dataclass(frozen=True)
class Or:
    children: tuple[Node, ...]


@dataclass(frozen=True)
class Diff:
    """left trừ right; chỉ do bộ tối ưu sinh ra."""

    left: Node
    right: Node


Node = Term | Phrase | Not | And | Or | Diff


class QueryError(ValueError):
    """Truy vấn không trả lời được. ``position`` là số ký tự Unicode đứng trước chỗ sai trong chuỗi người dùng gõ, None
    nếu lỗi không nằm ở một chỗ nào.
    """

    def __init__(self, message: str, position: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.position = position


@dataclass(frozen=True)
class _Token:
    kind: str  # AND, OR, NOT, (, ), PHRASE, WORD, END
    text: str
    position: int


_LEXER = re.compile(r'\s+|(?P<paren>[()])|"(?P<phrase>[^"]*)"|(?P<quote>")|(?P<word>[^\s()"]+)')
_FUZZY = re.compile(r"(.*)~(\d)")
# Word, điện thoại và máy Mac tự đổi ngoặc thẳng thành ngoặc cong. Đổi một ký tự lấy một ký tự nên vị trí giữ nguyên.
_QUOTES = str.maketrans(dict.fromkeys("“”„‟«»＂", '"'))
_OPERATORS = re.compile(r'(?:(?:^|[\s()"])(?:AND|OR|NOT)|[^\W\d_]~\d|[\w*)"]~[12])(?=$|[\s()"])|[^\W_]\*|\*[^\W_]')
_PHRASE = re.compile(r'(?:^|[\s(])"[^"]*[^\W_][^"]*"')
_LONE_STAR = re.compile(r"(?<![\w*])\*+(?![\w*])")


def has_operators(text: str) -> bool:
    """Có AND, OR, NOT viết hoa, ~1, ~2 sau một từ hoặc dấu * dính với chữ: người viết đang dùng ngôn ngữ truy vấn."""
    return bool(_OPERATORS.search(normalize_text(text).translate(_QUOTES)))


def has_phrase(text: str) -> bool:
    """Có một cặp ngoặc kép bao quanh chữ (dấu inch trong 24" không phải ngoặc mở)."""
    return bool(_PHRASE.search(normalize_text(text).translate(_QUOTES)))


def _lex(text: str) -> list[_Token]:
    """Tách trên chuỗi nguyên bản, chỉ chuẩn hóa từng từ, để vị trí lỗi đúng với ô nhập."""
    tokens = []
    for match in _LEXER.finditer(text):
        start = match.start()
        if match["paren"]:
            tokens.append(_Token(match["paren"], match["paren"], start))
        elif match["quote"]:
            raise QueryError("Thiếu dấu ngoặc kép đóng.", start)
        elif match["phrase"] is not None:
            tokens.append(_Token("PHRASE", match["phrase"], start))
        elif match["word"]:
            word = normalize_text(match["word"])
            kind = word if word in ("AND", "OR", "NOT") else "WORD"
            if TOKEN_RE.search(word):  # bỏ qua dấu câu đứng riêng
                tokens.append(_Token(kind, word, start))
    tokens.append(_Token("END", "", len(text)))
    return tokens


class _Parser:
    """Phân tích đệ quy xuống, một ký hiệu nhìn trước."""

    def __init__(self, text: str) -> None:
        self.tokens = _lex(text)
        self.i = 0
        self.depth = 0

    @property
    def current(self) -> _Token:
        return self.tokens[self.i]

    def advance(self) -> _Token:
        token = self.current
        self.i += 1
        return token

    def parse_or(self) -> Node:
        children = [self.parse_and()]
        while self.current.kind == "OR":
            self.advance()
            children.append(self.parse_and())
        return children[0] if len(children) == 1 else Or(tuple(children))

    def parse_and(self) -> Node:
        children = [self.parse_not()]
        while self.current.kind in ("AND", "NOT", "(", "PHRASE", "WORD"):
            if self.current.kind == "AND":
                self.advance()
            children.append(self.parse_not())
        return children[0] if len(children) == 1 else And(tuple(children))

    def parse_not(self) -> Node:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise QueryError("Truy vấn lồng nhau quá sâu.", self.current.position)
        if self.current.kind == "NOT":
            self.advance()
            node: Node = Not(self.parse_not())
        else:
            node = self.parse_atom()
        self.depth -= 1
        return node

    def parse_atom(self) -> Node:
        token = self.advance()
        if token.kind == "(":
            node = self.parse_or()
            if self.current.kind != ")":
                raise QueryError("Thiếu dấu ngoặc đóng.", token.position)
            self.advance()
            return node
        if token.kind == "PHRASE":
            if star := _LONE_STAR.search(token.text):
                message = "Trong ngoặc kép, dấu * phải dính với chữ, ví dụ “đại h*”."
                raise QueryError(message, token.position + 1 + star.start())
            return _leaf(token.text, 0, token.position)
        if token.kind == "WORD":
            if match := _FUZZY.fullmatch(token.text):
                return _fuzzy_leaf(match[1], int(match[2]), token.position)
            return _leaf(token.text, None, token.position)
        if token.kind == "END":
            raise QueryError(f"Sau “{self.tokens[self.i - 2].text}” còn thiếu một từ.", token.position)
        raise QueryError(f"Trước “{token.text}” còn thiếu một từ.", token.position)


def _leaf(text: str, delta: int | None, position: int) -> Term | Phrase:
    words = query_words(text)
    if not words:
        raise QueryError(f"“{text}” không chứa âm tiết nào để tìm.", position)
    return Term(words[0], delta) if len(words) == 1 else Phrase(tuple(words))


def _fuzzy_leaf(text: str, delta: int, position: int) -> Term:
    words = query_words(text)
    if len(words) != 1:  # viết sau ngoặc kép, sau ngoặc tròn hoặc sau "đại-học"
        raise QueryError("Chỉ tìm chịu lỗi được trên từng âm tiết, không phải cụm từ.", position)
    if "*" in words[0]:
        raise QueryError("Trong một từ chỉ dùng được dấu * hoặc dấu ~, không dùng cả hai.", position)
    if delta not in (1, 2):
        raise QueryError(f"Mức chịu lỗi chỉ có thể là 1 hoặc 2, ví dụ {words[0]}~1.", position)
    return Term(words[0], delta)


def parse(text: str) -> Node:
    """Dựng cây truy vấn; ném ``QueryError`` nếu truy vấn sai cú pháp."""
    if len(text) > MAX_QUERY_LENGTH:
        raise QueryError(f"Truy vấn dài quá {MAX_QUERY_LENGTH} ký tự.", MAX_QUERY_LENGTH)
    if not TOKEN_RE.search(text):
        raise QueryError("Hãy nhập ít nhất một từ.", 0)
    parser = _Parser(text.translate(_QUOTES))
    node = parser.parse_or()
    if parser.current.kind != "END":
        raise QueryError(f"Thừa “{parser.current.text}”.", parser.current.position)
    return node


def to_text(node: Node) -> str:
    """Viết lại cây thành truy vấn; ``parse(to_text(q))`` cho lại đúng q (nếu q không có Diff)."""
    match node:
        case Term(text, None):
            return text
        case Term(text, delta):
            return f"{text}~{delta}" if delta else f'"{text}"'
        case Phrase(words):
            return '"' + " ".join(words) + '"'
        case Not(child):
            return f"NOT {_wrap(child)}"
        case And(children):
            return " AND ".join(_wrap(c) for c in children)
        case Or(children):
            return " OR ".join(_wrap(c) for c in children)
        case Diff(left, right):
            return f"{_wrap(left)} TRỪ {_wrap(right)}"


def _wrap(node: Node) -> str:
    text = to_text(node)
    return text if isinstance(node, (Term, Phrase, Not)) else f"({text})"


def positive_leaves(node: Node, positive: bool = True) -> list[Term | Phrase]:
    """Các lá không nằm dưới một số lẻ phép NOT, theo thứ tự xuất hiện, không lặp."""
    found: dict[Term | Phrase, None] = {}

    def walk(current: Node, sign: bool) -> None:
        match current:
            case Term() | Phrase():
                if sign:
                    found[current] = None
            case Not(child):
                walk(child, not sign)
            case And(children) | Or(children):
                for child in children:
                    walk(child, sign)
            case Diff(left, right):
                walk(left, sign)
                walk(right, not sign)

    walk(node, positive)
    return list(found)
