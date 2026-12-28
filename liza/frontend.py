"""Текст → токены → абстрактное синтаксическое дерево."""
import json
import re
from dataclasses import dataclass


class Error(Exception):
    def __init__(self, pos, message):
        self.pos = pos
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    line: int
    col: int
    path: str = ""


@dataclass(frozen=True, slots=True)
class Node:
    op: str
    pos: Token
    value: object = None
    children: tuple = ()
    types: tuple = ()
    mods: tuple = ()


PATTERN = re.compile(
    r'#[^\n]*|//[^\n]*|[ \t\r\n]+|"(?:(?:\\[^\n])|[^"\\\n])*"'
    r'|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|[^\W\d]\w*'
    r'|=>|:=|::|:|[.][.][.]|[?][.]|[.]|[?][?]|==|!=|<=|>=|&&|\|\||[-+*/%^=<>!;(),{}\[\]∪∩∈∉∖≤≥≠×÷∧∨¬√π?|]'
)
ALIASES = dict(zip("≤≥≠×÷∧∨¬", ("<=", ">=", "!=", "*", "/", "&&", "||", "!")))
PREC = {
    "??": 1, "||": 1, "&&": 2, "==": 3, "!=": 3, "<": 3, ">": 3,
    "<=": 3, ">=": 3, "∈": 3, "∉": 3, "∪": 4, "∖": 4,
    "+": 4, "-": 4, "*": 5, "/": 5, "%": 5, "∩": 5, "^": 7
}
RESERVED = {"enum", "match", "let", "fn", "return", "while", "if", "else", "true", "false", "null", "π", "class", "new", "interface", "trait", "extends", "implements", "namespace", "try", "throw", "catch"}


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

    def annotation(self):
        if not self.accept(":"):
            return "any"
        prefix = "?" if self.accept("?") else ""
        typ = self.take()
        if not typ.text.isidentifier():
            raise Error(typ, "Ожидался тип")
        parts = [prefix + typ.text]
        while self.accept("|"):
            parts.append(self.name())
        return "|".join(parts)

    def function(self, t, modifiers=(), anonymous=False):
        name = "" if anonymous else self.name()
        self.take("(")
        def parameter():
            return self.name(), self.annotation()
        params = self.sequence(")", parameter)
        names = tuple(p[0] for p in params)
        if len(set(names)) != len(names):
            raise Error(t, "Повтор параметра")
        result = self.annotation()
        if "abstract" in modifiers:
            self.take(";")
            body = ()
        elif anonymous and self.accept("=>"):
            body = (Node("return", t, children=(self.expr(),)),)
        else:
            body = (self.block(),)
        return Node("closure" if anonymous else "fn", t, (name, names), body,
                    (tuple(p[1] for p in params), result), modifiers)

    def class_decl(self):
        token = self.take()
        kind = token.text
        flags = ()
        if kind in ("abstract", "final"):
            flags = (kind,)
            kind = self.take("class").text
        name = self.name()
        parent = None
        interfaces = []
        if kind == "class" and self.accept("extends"):
            parent = self.name()
        if kind != "trait" and self.accept("extends" if kind == "interface" else "implements"):
            interfaces.append(self.name())
            while self.accept(","):
                interfaces.append(self.name())
        self.take("{")
        members = []
        while not self.accept("}"):
            t = self.tok
            if kind == "class" and self.accept("use"):
                members.append(Node("use", t, self.name()))
                self.take(";")
                continue
            mods = []
            while self.tok.text in ("public","protected","private","static","abstract","final"):
                mods.append(self.take().text)
            access = [m for m in mods if m in ("public","protected","private")]
            if len(access) > 1 or len(set(mods)) != len(mods):
                raise Error(t, "Конфликт модификаторов")
            if not access:
                mods.append("public")
            if kind == "interface" and "abstract" not in mods:
                mods.append("abstract")
            if self.accept("fn"):
                members.append(self.function(t, tuple(mods)))
            else:
                if kind == "interface" or any(m in mods for m in ("abstract","static","final")):
                    raise Error(t, "Недопустимое поле")
                self.accept("let")
                field = self.name()
                typ = self.annotation()
                initial = (self.expr(),) if self.accept("=") else ()
                self.take(";")
                members.append(Node("field", t, field, initial, (typ,), tuple(mods)))
        return Node(kind, token, (name, parent, tuple(interfaces)), tuple(members), mods=flags)

    def route(self, prefix):
        t = self.take()
        method = self.name()
        path = self.take()
        try:
            if not path.text.startswith('"'):
                raise ValueError
            pattern = json.loads(path.text)
            pattern.encode("utf-8")
        except ValueError:
            raise Error(path, "Ожидалась строка пути") from None
        self.take("=>")
        action = self.name()
        if self.accept("::"):
            action += "::" + self.name()
        self.take(";")
        if not pattern.startswith("/"):
            raise Error(path, "Маршрут начинается с /")
        return Node("route", t, (method, prefix + pattern, action))

    def program(self):
        nodes = []
        while self.tok.text != "<EOF>":
            if self.accept("enum"):
                t = self.tokens[self.i-1]
                name = self.name()
                self.take("{")
                variants = self.sequence("}", self.name)
                if not variants or len(set(variants)) != len(variants):
                    raise Error(t, "Нужны неповторяющиеся варианты enum")
                nodes.append(Node("enum", t, (name, None, ()), mods=variants))
            elif self.tok.text in ("class", "interface", "trait") or (
                    self.tok.text in ("final", "abstract") and self.tokens[self.i+1].text == "class"):
                nodes.append(self.class_decl())
            elif self.accept("namespace"):
                space = self.name()
                self.take("{")
                while not self.accept("}"):
                    fn = self.function(self.take("fn"))
                    nodes.append(Node("fn", fn.pos, (space + "::" + fn.value[0], fn.value[1]),
                                      fn.children, fn.types))
            elif self.tok.text == "route" and self.tokens[self.i+1].text.isidentifier():
                nodes.append(self.route(""))
            elif self.tok.text == "group" and self.tokens[self.i+1].text.startswith('"'):
                self.take()
                base = self.take()
                try:
                    prefix = json.loads(base.text)
                    prefix.encode("utf-8")
                except ValueError:
                    raise Error(base, "Неверный префикс группы") from None
                if not prefix.startswith("/") or prefix.endswith("/"):
                    raise Error(base, "Ожидался префикс вида /api")
                self.take("{")
                while not self.accept("}"):
                    if self.tok.text != "route":
                        raise Error(self.tok, "В группе доступны только маршруты")
                    nodes.append(self.route(prefix))
            elif self.tok.text == "import" and self.tokens[self.i+1].text.startswith('"'):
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
            elif self.tok.text == "fn" and self.tokens[self.i+1].text != "(":
                nodes.append(self.function(self.take()))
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
        if self.accept("throw"):
            thrown = self.expr()
            self.take(";")
            return Node("throw", t, children=(thrown,))
        if self.accept("try"):
            body = self.block()
            self.take("catch")
            self.take("(")
            key = self.name()
            if key == "λthis":
                raise Error(t, "Нельзя менять λthis")
            self.take(")")
            return Node("try", t, key, (body, self.block()))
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
        if t.text.startswith("λ") and len(t.text) > 1 and self.tokens[self.i+1].text in (":=", ":"):
            name = self.name()
            typ = self.annotation()
            self.take(":=")
            node = Node("let", t, name, (self.expr(),), (typ,))
        elif self.accept("let"):
            name = self.name()
            typ = self.annotation()
            self.take("=")
            node = Node("let", t, name, (self.expr(),), (typ,))
        elif self.accept("return"):
            node = Node("return", t, children=(Node("const", t) if self.tok.text == ";" else self.expr(),))
        elif t.text != "<EOF>" and self.tokens[self.i + 1].text == "=":
            name = self.name()
            self.take("=")
            node = Node("assign", t, name, (self.expr(),))
        else:
            target = self.expr()
            if self.accept("="):
                if target.op != "index" or target.pos.text != ".":
                    raise Error(t, "Ожидалось поле объекта")
                node = Node("setfield", t, target.children[1].value, (target.children[0], self.expr()))
            else:
                node = Node("discard", t, children=(target,))
        self.take(";")
        return node

    def expr(self, minimum=1):
        t = self.take()
        s = t.text
        if s == "match":
            self.take("(")
            subject = self.expr()
            self.take(")")
            self.take("{")
            arms = []
            while not self.accept("}"):
                pattern = self.take()
                if pattern.text == "else":
                    key = None
                else:
                    self.take("::")
                    key = (pattern.text, self.name())
                self.take("=>")
                arms.append(Node("arm", pattern, key, (self.expr(),)))
                if not self.accept(","):
                    self.take("}")
                    break
            left = Node("match", t, children=(subject,*arms))
        elif s == "fn":
            left = self.function(t, anonymous=True)
        elif s == "new":
            name = self.name()
            self.take("(")
            left = Node("new", t, name, self.sequence(")", self.expr))
        elif s == "(":
            left = self.expr()
            self.take(")")
        elif s in ("-", "+", "!", "√"):
            left = Node("unary", t, s, (self.expr(6),))
        elif s == "{" and (self.tok.text == "..." or
                            (self.tok.text.startswith('"') and self.tokens[self.i+1].text == ":")):
            keys, values = [], []
            while True:
                if self.accept("..."):
                    keys.append(None)
                    values.append(self.expr())
                    if self.accept(","):
                        continue
                    break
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
            if self.accept("::"):
                method = self.name()
                if self.accept("("):
                    left = Node("static", t, (s, method), self.sequence(")", self.expr))
                else:
                    left = Node("variant", t, (s, method))
            elif self.accept("("):
                left = Node("call", t, s, self.sequence(")", self.expr))
            else:
                left = Node("var", t, s)
        else:
            raise Error(t, "Ожидалось выражение")

        compared = False
        while True:
            if call := self.accept("("):
                left = Node("invoke", call, children=(left,) + self.sequence(")", self.expr))
                continue
            if dot := self.accept(".") or self.accept("?."):
                key = self.take()
                if not key.text.isidentifier():
                    raise Error(key, "Ожидалось имя поля")
                op = "optional" if dot.text == "?." else "index"
                left = Node(op, dot, children=(left, Node("const", key, key.text)))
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
