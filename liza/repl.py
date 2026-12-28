"""Интерактивная сессия. Предыдущие инструкции повторно не исполняются."""
from copy import deepcopy
from .compiler import build
from .frontend import Error, Node, Parser, lex
from .vm import ARITIES, execute


class Session:
    def __init__(self):
        self.body = ()
        self.env = {}
        self.offset = 0

    def submit(self, text, output=print):
        tokens = list(lex(text))
        if len(tokens) == 1:
            return
        # Голое выражение автоматически передаётся в print.
        if tokens[-2].text != ";" and tokens[0].text not in ("enum", "try", "namespace", "fn", "class", "abstract", "final", "interface", "trait", "if", "while", "for"):
            if tokens[0].text == "let" or tokens[1].text in ("=", ":=", ":"):
                tokens.insert(-1, type(tokens[-1])(";", tokens[-1].line, tokens[-1].col))
            elif tokens[0].text == "print" and tokens[1].text == "(":
                tokens = list(lex(text + "\n;"))
            else:
                tokens = list(lex("print(\n" + text + "\n);"))
        parsed = Parser(tokens).program()
        body = self.body + parsed.children
        program = build(Node("block", tokens[0], children=body), ARITIES)
        changes = deepcopy(self.env)
        execute(program, output=output, limit=1_000_000, env=changes, start_ip=self.offset)
        self.body, self.env = body, changes
        self.offset = len(program["<main>"]) - 2  # пропускаем неявный return null


def repl():
    session = Session()
    print("Liza · :help — справка, :quit — выход")
    lines = []
    while True:
        try:
            line = input("... " if lines else "L › ")
            if line.strip() == ":quit":
                return
            if line.strip() == ":reset":
                session, lines = Session(), []
                continue
            if line.strip() == ":help":
                print("let x = 5  |  x^2  |  fn twice(n) { return n * 2; }  |  :reset  |  :quit")
                continue
            lines.append(line)
            source = "\n".join(lines)
            depth = sum((t.text in ("(", "{", "[")) - (t.text in (")", "}", "]"))
                        for t in lex(source))
            if depth > 0:
                continue
            session.submit(source)
        except EOFError:
            return
        except KeyboardInterrupt:
            print()
        except (Error, RecursionError, ValueError) as exc:
            print(f"Ошибка: {exc}")
        lines = []
