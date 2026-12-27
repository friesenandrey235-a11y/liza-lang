"""Текст → токены → абстрактное синтаксическое дерево."""
import json
import re
from dataclasses import dataclass


class Error(Exception):
    def __init__(self, pos, message):
        self.pos = pos
        super().__init__(message)


@dataclass(frozen=True)
class Token:
    text: str
    line: int
    col: int
    path: str = ""


@dataclass(frozen=True)
class Node:
    op: str
    pos: Token
    value: object = None
    children: tuple = ()


PATTERN = re.compile(
    r'#[^\n]*|//[^\n]*|[ \t\r\n]+|"(?:(?:\\[^\n])|[^"\\\n])*"'
    r'|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|[^\W\d]\w*'
    r'|:=|:|[.]|[?][?]|==|!=|<=|>=|&&|\|\||[-+*/%^=<>!;(),{}\[\]∪∩∈∉∖≤≥≠×÷∧∨¬√π]'
)
ALIASES = dict(zip("≤≥≠×÷∧∨¬", ("<=", ">=", "!=", "*", "/", "&&", "||", "!")))
PREC = {
    "??": 1, "||": 1, "&&": 2, "==": 3, "!=": 3, "<": 3, ">": 3,
    "<=": 3, ">=": 3, "∈": 3, "∉": 3, "∪": 4, "∖": 4,
    "+": 4, "-": 4, "*": 5, "/": 5, "%": 5, "∩": 5, "^": 7
}
RESERVED = {"let", "fn", "return", "while", "if", "else", "true", "false", "null", "π"}


def lex(source, path=""):
    i, line, col = 0, 1, 1
    while i < len(source):
        match = PATTERN.match(source, i)
        if not match:
            raise Error(Token(source[i], line, col, path), "Неизвестный символ или незакрытая строка")
        raw = match[0]
        if not raw.isspace() and not raw.startswith(("#", "//")):
            yield Token(ALIASES.get(raw, raw), line, col, path)
        line += raw.count("\n")
        col = len(raw.rsplit("\n", 1)[1]) + 1 if "\n" in raw else col + len(raw)
        i = match.end()
    yield Token("<EOF>", line, col, path)


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0

    @property
    def tok(self):
        return self.tokens[self.i]

    def take(self, expected=None):
        t = self.tok
        if expected is not None and t.text != expected:
            raise Error(t, f"Ожидалось {expected!r}, получено {t.text!r}")
        if t.text == "<EOF>":
            raise Error(t, "Неожиданный конец программы")
        self.i += 1
        return t

    def accept(self, text):
        if self.tok.text == text:
            return self.take()

    def name(self):
        t = self.take()
        if not t.text.isidentifier() or t.text in RESERVED:
            raise Error(t, "Ожидалось имя")
        return t.text

    def sequence(self, end, parse):
        items = []
        if not self.accept(end):
            items.append(parse())
            while self.accept(","):
                items.append(parse())
            self.take(end)
        return tuple(items)

    def program(self):
        nodes = []
        while self.tok.text != "<EOF>":
            if self.tok.text == "import" and self.tokens[self.i+1].text.startswith('"'):
                t = self.take()
                target = self.expr()
                if target.op != "const" or not isinstance(target.value, str):
                    raise Error(t, "Ожидался путь модуля")
                self.take(";")
                nodes.append(Node("import", t, target.value))
            elif self.tok.text == "external" and self.tokens[self.i+1].text.isidentifier():
                t = self.take()
                name = self.name()
                self.take("(")
                incoming = self.name()
                self.take(")")
                self.take(":")
                outgoing = self.name()
                self.take(";")
                nodes.append(Node("external", t, (name, incoming, outgoing)))
            elif self.tok.text == "fn":
                t = self.take()
                name = self.name()
                self.take("(")
                params = self.sequence(")", self.name)
                if len(set(params)) != len(params):
                    raise Error(t, "Повтор параметра")
                nodes.append(Node("fn", t, (name, params), (self.block(),)))
            else:
                nodes.append(self.statement())
        return Node("block", self.tokens[0], children=tuple(nodes))

    def block(self):
        t = self.take("{")
        body = []
        while not self.accept("}"):
            body.append(self.statement())
        return Node("block", t, children=tuple(body))

    def statement(self):
        t = self.tok
        if t.text == "for" and self.tokens[self.i+1].text.isidentifier():
            self.take()
            name = self.name()
            self.take("in")
            return Node("for", t, name, (self.expr(), self.block()))
        if t.text in ("if", "while"):
            self.take()
            children = (self.expr(), self.block())
            if t.text == "if" and self.accept("else"):
                children += (self.block(),)
            return Node(t.text, t, children=children)
        if t.text.startswith("λ") and len(t.text) > 1 and self.tokens[self.i+1].text == ":=":
            name = self.name()
            self.take(":=")
            node = Node("let", t, name, (self.expr(),))
        elif self.accept("let"):
            name = self.name()
            self.take("=")
            node = Node("let", t, name, (self.expr(),))
        elif self.accept("return"):
            node = Node("return", t, children=(self.expr(),))
        elif t.text != "<EOF>" and self.tokens[self.i + 1].text == "=":
            name = self.name()
            self.take("=")
            node = Node("assign", t, name, (self.expr(),))
        else:
            node = Node("discard", t, children=(self.expr(),))
        self.take(";")
        return node

    def expr(self, minimum=1):
        t = self.take()
        s = t.text
        if s == "(":
            left = self.expr()
            self.take(")")
        elif s in ("-", "+", "!", "√"):
            left = Node("unary", t, s, (self.expr(6),))
        elif s == "{" and self.tok.text.startswith('"') and self.tokens[self.i+1].text == ":":
            keys, values = [], []
            while True:
                key = self.take()
                if not key.text.startswith('"'):
                    raise Error(key, "Ожидался строковый ключ")
                try:
                    field = json.loads(key.text)
                except ValueError:
                    raise Error(key, "Ошибка в ключе объекта") from None
                if field in keys:
                    raise Error(key, f"Повтор ключа {field}")
                keys.append(field)
                self.take(":")
                values.append(self.expr())
                if not self.accept(","):
                    break
            self.take("}")
            left = Node("object", t, tuple(keys), tuple(values))
        elif s in ("[", "{"):
            left = Node("list" if s == "[" else "set", t,
                        children=self.sequence("]" if s == "[" else "}", self.expr))
        elif s.startswith('"') or s[0].isdigit() or s in ("true", "false", "null"):
            try:
                left = Node("const", t, json.loads(s))
            except ValueError:
                raise Error(t, "Некорректный литерал") from None
        elif s == "π" or (s.isidentifier() and s not in RESERVED):
            if self.accept("("):
                left = Node("call", t, s, self.sequence(")", self.expr))
            else:
                left = Node("var", t, s)
        else:
            raise Error(t, "Ожидалось выражение")

        compared = False
        while True:
            if dot := self.accept("."):
                key = self.take()
                if not key.text.isidentifier():
                    raise Error(key, "Ожидалось имя поля")
                left = Node("index", dot, children=(left, Node("const", key, key.text)))
                continue
            if index := self.accept("["):
                key = self.expr()
                self.take("]")
                left = Node("index", index, children=(left, key))
                continue
            op = self.tok
            prec = PREC.get(op.text, 0)
            if prec < minimum:
                return left
            if prec == 3:
                if compared:
                    raise Error(op, "Соедините сравнения через &&")
                compared = True
            self.take()
            right = self.expr(prec if op.text == "^" else prec + 1)
            left = Node("binary", op, op.text, (left, right))


def tree(node, indent=""):
    label = "" if node.value is None else f" {node.value!r}"
    yield f"{indent}{node.op}{label}"
    for child in node.children:
        yield from tree(child, indent + "  ")
