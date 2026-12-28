"""Инструменты исходного кода. Форматирование и анализ не исполняют программу."""
from collections import defaultdict
import sys
from .frontend import lex


def format_source(source):
    lines = defaultdict(list)
    for token in lex(source):
        if token.text != "<EOF>":
            lines[token.line].append(token.text)
    output, depth = [], 0
    for number, raw in enumerate(source.split("\n"), 1):
        words = lines[number]
        closers = 0
        for word in words:
            if word not in (")", "]", "}"):
                break
            closers += 1
        output.append("    " * max(0, depth - closers) + raw.strip() if raw.strip() else "")
        depth += sum((w in ("(", "[", "{")) - (w in (")", "]", "}")) for w in words)
    return "\n".join(output).rstrip() + "\n"


def warnings(node):
    if node.op == "block":
        for prev, child in zip(node.children, node.children[1:]):
            if prev.op in ("return", "throw"):
                yield child.pos, "L001 недостижимый код после " + prev.op
    if node.op == "if" and node.children[0].op == "const":
        yield node.pos, "L002 условие if постоянно"
    if node.op == "discard" and node.children[0].op in ("const", "var", "variant"):
        yield node.pos, "L003 результат выражения не используется"
    for child in node.children:
        yield from warnings(child)


class Debugger:
    """Остановка до инструкции, команды не вычисляют произвольные выражения."""
    def __init__(self, line=None):
        self.line = line
        self.running = line is not None
        self.previous = None

    def observe(self, name, ins, stack, depth):
        here = (ins.pos.path, ins.pos.line, name, depth)
        changed = self.previous != here
        self.previous = here
        if self.running and not (changed and self.line == ins.pos.line):
            return
        print(f"{name} · строка {ins.pos.line} · {ins.op} · глубина {depth}", file=sys.stderr)
        while True:
            print("[s] шаг [p] стек [c] дальше [q] выход", file=sys.stderr)
            command = sys.stdin.readline()
            if not command or command.strip() == "q":
                raise ValueError("Отладка остановлена")
            if command.strip() == "p":
                print(repr(stack)[-800:], file=sys.stderr)
            elif command.strip() in ("", "s", "c"):
                self.running = command.strip() == "c"
                return
