"""Компиляция AST в команды стековой машины. Адрес — индекс инструкции."""
from dataclasses import dataclass

from .frontend import Error, Token
from .bridge import TYPES
from .routing import compile_routes
from .objects import Variant, link, valid_type, require


class Program(dict):
    def __init__(self):
        super().__init__()
        self.contracts = {}
        self.signatures = {}
        self.routes = []
        self.layouts = {}
        self.owners = {}
        self.annotations = {}
        self.arities = {}


@dataclass(slots=True)
class Instruction:
    op: str
    arg: object
    pos: Token


class Compiler:
    def __init__(self, program, params, inside_function, owner=None, outer=None):
        self.program = program
        self.arities = program.arities
        self.owner = owner
        self.outer = outer
        self.captured = {}
        self.types = {}
        self.scopes = [{p: i for i, p in enumerate(params)}]
        self.slots = len(params)
        self.inside_function = inside_function
        self.code = []

    def emit(self, node, op, arg=None):
        self.code.append(Instruction(op, arg, node.pos))
        return self.code[-1]

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        if self.outer:
            index = self.outer.lookup(name)
            if index is not None:
                slot = self.captured.setdefault(index, -1 - len(self.captured))
                self.types[slot] = self.outer.types.get(index, "any")
                return slot

    def resolve(self, node):
        slot = self.lookup(node.value)
        if slot is None:
            raise Error(node.pos, f"Неизвестная переменная {node.value}")
        return slot

    def check(self, node, typ, result=False):
        valid_type(self.program.layouts, typ, node.pos, result=result)
        if typ == "any":
            return
        if node.op == "const":
            try:
                require(self.program.layouts, node.value, typ)
            except TypeError as err:
                raise Error(node.pos, str(err)) from None
        self.emit(node, "CHECK", typ)

    def section(self, name, params, annotations, body):
        self.label, self.lambda_id = name, 0
        self.program.owners[name] = self.owner
        self.program.annotations[name] = annotations
        for slot, typ in enumerate(annotations[0]):
            self.types[slot] = typ
        self.result = annotations[1]
        self.visit(body)
        self.emit(body, "CONST", None)
        self.emit(body, "RETURN")
        self.program[name] = self.code

    def variant(self, node):
        kind, case = node.value
        typ = self.program.layouts.get(kind)
        if not typ or typ.kind != "enum" or case not in typ.flags:
            raise Error(node.pos, f"Неизвестный вариант {kind}::{case}")
        return Variant(kind, case)

    def visit(self, n):
        op, v, args = n.op, n.value, n.children
        if op == "block":
            self.scopes.append({})
            for child in args:
                self.visit(child)
            self.scopes.pop()
        elif op == "import":
            raise Error(n.pos, "import доступен в файлах .liza")
        elif op in ("fn", "external", "route", "class", "trait", "interface", "enum"):
            return  # отдельная секция, компилируется в build
        elif op in ("let", "assign"):
            self.visit(args[0])
            if op == "let":
                if v in self.scopes[-1]:
                    raise Error(n.pos, f"Повторное объявление {v}")
                self.scopes[-1][v] = self.slots
                self.types[self.slots] = n.types[0] if n.types else "any"
                self.slots += 1
            target = self.resolve(n)
            if v == "λthis" and self.owner:
                raise Error(n.pos, "Нельзя менять λthis")
            self.check(args[0], self.types.get(target, "any"))
            self.emit(n, "DECLARE" if op == "let" else "STORE", target)
        elif op == "variant":
            self.emit(n, "CONST", self.variant(n))
        elif op == "match":
            subject, *arms = args
            if not arms or arms[0].value is None:
                raise Error(n.pos, "В match нужен хотя бы один вариант enum")
            kind = self.variant(arms[0]).kind
            self.visit(subject)
            self.check(subject, kind)
            dispatch = self.emit(n, "MATCH", None)
            targets, fallback, ends = {}, None, []
            for arm in arms:
                if arm.value is None:
                    if arm is not arms[-1]:
                        raise Error(arm.pos, "else должен завершать match")
                    fallback = len(self.code)
                else:
                    case = self.variant(arm)
                    if case.kind != kind or case.name in targets:
                        raise Error(arm.pos, "Повтор или другой тип варианта match")
                    targets[case.name] = len(self.code)
                self.visit(arm.children[0])
                ends.append(self.emit(arm, "JUMP"))
            missing = set(self.program.layouts[kind].flags) - targets.keys()
            if missing and fallback is None:
                raise Error(n.pos, "Не покрыты варианты: " + ", ".join(sorted(missing)))
            dispatch.arg = (targets, fallback)
            for jump in ends:
                jump.arg = len(self.code)
        elif op == "var":
            if v == "π":
                self.emit(n, "PI")
            elif self.lookup(v) is None and v in self.arities:
                self.emit(n, "FUNCTION", v)
            else:
                self.emit(n, "LOAD", self.resolve(n))
        elif op == "closure":
            self.lambda_id += 1
            key = f"<{self.label}:lambda:{self.lambda_id}>"
            params = v[1]
            validate(self.program, n)
            inner = Compiler(self.program, params, True, self.owner, self)
            inner.section(key, params, n.types, args[0])
            self.emit(n, "CLOSURE", (key, tuple(inner.captured.items())))
        elif op == "invoke" or (op == "call" and self.lookup(v) is not None):
            if op == "call":
                self.emit(n, "LOAD", self.lookup(v))
            for child in args:
                self.visit(child)
            self.emit(n, "INVOKE", len(args) - int(op == "invoke"))
        elif op == "new":
            cls = self.program.layouts.get(v)
            if not cls or cls.kind != "class" or "abstract" in cls.flags:
                raise Error(n.pos, f"Нельзя создать экземпляр {v}")
            ctor = cls.methods.get("__construct")
            count = len(ctor.node.value[1]) if ctor else 0
            if len(args) != count:
                raise Error(n.pos, f"{v} ожидает аргументов: {count}")
            for index, child in enumerate(args):
                self.visit(child)
                if child.op == "const":
                    self.check(child, ctor.node.types[0][index])
            self.emit(n, "NEW", (v, count))
        elif op == "try":
            handler = self.emit(n, "TRY")
            self.visit(args[0])
            self.emit(n, "END_TRY")
            done = self.emit(n, "JUMP")
            handler.arg = len(self.code)
            self.scopes.append({v: self.slots})
            self.emit(n, "DECLARE", self.slots)
            self.slots += 1
            self.visit(args[1])
            self.scopes.pop()
            done.arg = len(self.code)
        elif op == "call" or (op == "static" and "::".join(v) in self.program.signatures):
            key = v if op == "call" else "::".join(v)
            if key not in self.arities:
                raise Error(n.pos, f"Неизвестная функция {key}")
            if len(args) != self.arities[key]:
                raise Error(n.pos, f"{key} ожидает аргументов: {self.arities[key]}")
            for index, child in enumerate(args):
                self.visit(child)
                if key in self.program.signatures and child.op == "const":
                    self.check(child, self.program.annotations[key][0][index])
            self.emit(n, "CALL", (key, len(args)))
        elif op == "static":
            cls, method = v
            if cls in ("parent", "self"):
                if not self.owner:
                    raise Error(n.pos, "Нужен контекст класса")
                cls = self.program.layouts[self.owner].parent if cls == "parent" else self.owner
            info = self.program.layouts.get(cls)
            member = info.methods.get(method) if info and info.kind == "class" else None
            if not member or "abstract" in member.node.mods or len(args) != len(member.node.value[1]):
                raise Error(n.pos, f"Проверьте вызов {cls}::{method}")
            bound = "static" not in member.node.mods
            if bound:
                if v[0] not in ("self", "parent") or self.lookup("λthis") is None:
                    raise Error(n.pos, "Нужен экземпляр класса")
                self.emit(n, "LOAD", self.lookup("λthis"))
            self.emit(n, "METHOD", (cls, method, bound))
            for index, child in enumerate(args):
                self.visit(child)
                if child.op == "const":
                    self.check(child, member.node.types[0][index])
            self.emit(n, "INVOKE", len(args))
        elif op == "for":
            if v == "λthis":
                raise Error(n.pos, "Нельзя менять λthis")
            source = args[0]
            if (source.op == "call" and source.value == "range" and len(source.children) == 2
                    and self.lookup("range") is None):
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
            if op in ("list", "set"):
                v = len(args)
            for child in args:
                self.visit(child)
            if op == "return" and args[0].op == "const":
                self.check(args[0], self.result, result=True)
            self.emit(n, op.upper(), v)


def validate(program, node):
    if "λthis" in node.value[1]:
        raise Error(node.pos, "λthis зарезервировано для экземпляра")
    for typ in node.types[0]:
        valid_type(program.layouts, typ, node.pos)
    valid_type(program.layouts, node.types[1], node.pos, result=True)


def build(ast, builtins):
    program = Program()
    program.layouts = link(ast.children)
    arities = program.arities = dict(builtins)
    sections = {"<main>": ((), ((), "any"), ast, None)}
    for n in ast.children:
        if n.op not in ("fn", "external"):
            continue
        name = n.value[0]
        if name in arities:
            raise Error(n.pos, f"Повтор имени функции {name}")
        if n.op == "external":
            _, incoming, outgoing = n.value
            for kind in (incoming, outgoing):
                if kind not in TYPES:
                    raise Error(n.pos, f"Неизвестный тип {kind}")
            arities[name] = 1
            program.contracts[name] = (incoming, outgoing)
        else:
            if "::" in name and name.split("::")[0] in (*program.layouts, "self", "parent"):
                raise Error(n.pos, f"Конфликт пространства имён {name}")
            validate(program, n)
            params = n.value[1]
            arities[name] = program.signatures[name] = len(params)
            sections[name] = (params, n.types, n.children[0], None)
    for cls in program.layouts.values():
        for m in cls.methods.values():
            n = m.node
            validate(program, n)
            if cls.kind != "class" or cls.name != m.owner or not n.children:
                continue
            params, (types, result) = n.value[1], n.types
            if "static" not in n.mods:
                params = ("λthis",) + params
                types = (cls.name,) + types
            if n.value[0] == "__construct":
                result = "void"
            sections[m.key] = (params, (types, result), n.children[0], cls.name)
    if any(name.startswith("test_") for name in program.signatures):
        arities.setdefault("request", 3)
    # Маршрут может обращаться только к открытому статическому методу.
    actions = dict(program.signatures)
    for cls in program.layouts.values():
        if cls.kind == "class":
            for member in cls.methods.values():
                if (member.owner == cls.name and member.access == "public"
                        and "static" in member.node.mods and member.node.children):
                    actions[member.key] = len(member.node.value[1])
    program.routes = compile_routes(ast.children, actions)
    def accepts_object(annotation):
        return any(part.lstrip("?") in ("any", "object") for part in annotation.split("|"))

    for route in program.routes:
        params, result = sections[route.action][1]
        if not accepts_object(params[0]):
            raise Error(sections[route.action][2].pos, "Параметр маршрута должен принимать object")
        if not accepts_object(result):
            raise Error(sections[route.action][2].pos, "Обработчик маршрута должен возвращать object")
    program.annotations.update({key: value[1] for key, value in sections.items()})
    for name, (params, annotations, body, owner) in sections.items():
        compiler = Compiler(program, params, name != "<main>", owner)
        compiler.section(name, params, annotations, body)
    return program


def listing(program):
    for name, code in program.items():
        yield f"{name}:"
        for i, ins in enumerate(code):
            yield f"  {i:04}  {ins.op:12} {ins.arg!r:20}  L{ins.pos.line}"
