"""Компиляция AST в команды стековой машины. Адрес — индекс инструкции."""
from dataclasses import dataclass

from .frontend import Error, Token
from .bridge import TYPES


class Program(dict):
    def __init__(self):
        super().__init__()
        self.contracts = {}
        self.signatures = {}


@dataclass
class Instruction:
    op: str
    arg: object
    pos: Token


class Compiler:
    def __init__(self, arities, params, inside_function):
        self.arities = arities
        self.scopes = [{p: i for i, p in enumerate(params)}]
        self.slots = len(params)
        self.inside_function = inside_function
        self.code = []

    def emit(self, node, op, arg=None):
        self.code.append(Instruction(op, arg, node.pos))
        return self.code[-1]

    def resolve(self, node):
        for scope in reversed(self.scopes):
            if node.value in scope:
                return scope[node.value]
        raise Error(node.pos, f"Неизвестная переменная {node.value}")

    def visit(self, n):
        op, v, args = n.op, n.value, n.children
        if op == "block":
            self.scopes.append({})
            for child in args:
                self.visit(child)
            self.scopes.pop()
        elif op == "import":
            raise Error(n.pos, "import доступен в файлах .liza")
        elif op in ("fn", "external"):
            return  # отдельная секция, компилируется в build
        elif op in ("let", "assign"):
            self.visit(args[0])
            if op == "let":
                if v in self.scopes[-1]:
                    raise Error(n.pos, f"Повторное объявление {v}")
                self.scopes[-1][v] = self.slots
                self.slots += 1
            self.emit(n, "STORE", self.resolve(n))
        elif op == "var":
            if v == "π":
                self.emit(n, "PI")
            else:
                self.emit(n, "LOAD", self.resolve(n))
        elif op == "for":
            source = args[0]
            if source.op == "call" and source.value == "range" and len(source.children) == 2:
                for arg in source.children:
                    self.visit(arg)
                self.emit(source, "RANGE")
            else:
                self.visit(source)
            # Итератор хранится в кадре функции, стек остаётся чистым при return.
            iterator, item = self.slots, self.slots + 1
            self.slots += 2
            self.emit(n, "ITER", iterator)
            start = len(self.code)
            next_item = self.emit(n, "NEXT")
            self.scopes.append({v: item})
            self.visit(args[1])
            self.scopes.pop()
            self.emit(n, "JUMP", start)
            next_item.arg = (iterator, item, len(self.code))
        elif op in ("while", "if"):
            start = len(self.code)
            self.visit(args[0])
            skip = self.emit(n, "IF_FALSE")
            self.visit(args[1])
            if op == "while":
                self.emit(n, "JUMP", start)
            if len(args) == 3:
                end = self.emit(n, "JUMP")
                skip.arg = len(self.code)
                self.visit(args[2])
                end.arg = len(self.code)
            else:
                skip.arg = len(self.code)
        elif op == "binary" and v == "??":
            self.visit(args[0])
            done = self.emit(n, "KEEP_VALUE")
            self.visit(args[1])
            done.arg = len(self.code)
        elif op == "binary" and v in ("&&", "||"):
            self.visit(args[0])
            self.emit(n, "BOOL")
            done = self.emit(n, "KEEP_FALSE" if v == "&&" else "KEEP_TRUE")
            self.visit(args[1])
            self.emit(n, "BOOL")
            done.arg = len(self.code)
        else:
            if op == "return" and not self.inside_function:
                raise Error(n.pos, "return вне функции")
            if op == "call":
                if v not in self.arities:
                    raise Error(n.pos, f"Неизвестная функция {v}")
                if self.arities[v] != len(args):
                    raise Error(n.pos, f"{v} ожидает аргументов: {self.arities[v]}")
                v = (v, len(args))
            if op in ("list", "set"):
                v = len(args)
            for child in args:
                self.visit(child)
            self.emit(n, op.upper(), v)


def build(ast, builtins):
    arities = dict(builtins)
    sections = {"<main>": ((), ast)}
    program = Program()
    for n in ast.children:
        if n.op == "external":
            name, incoming, outgoing = n.value
            if name in arities:
                raise Error(n.pos, f"Повтор имени функции {name}")
            for kind in (incoming, outgoing):
                if kind not in TYPES:
                    raise Error(n.pos, f"Неизвестный тип {kind}")
            arities[name] = 1
            program.contracts[name] = (incoming, outgoing)
        if n.op == "fn":
            name, params = n.value
            if name in arities:
                raise Error(n.pos, f"Повтор имени функции {name}")
            arities[name] = len(params)
            sections[name] = (params, n.children[0])
            program.signatures[name] = len(params)
    for name, (params, body) in sections.items():
        compiler = Compiler(arities, params, name != "<main>")
        compiler.visit(body)
        compiler.emit(body, "CONST", None)
        compiler.emit(body, "RETURN")
        program[name] = compiler.code
    return program


def listing(program):
    for name, code in program.items():
        yield f"{name}:"
        for i, ins in enumerate(code):
            yield f"  {i:04}  {ins.op:12} {ins.arg!r:20}  L{ins.pos.line}"
