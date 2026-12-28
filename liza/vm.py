"""Цикл исполнения, стек вызовов и стандартные операции Liza."""
import json
import math
import operator as op

from dataclasses import dataclass
from .objects import Variant, Function, Instance, require, read_member, write_member, instantiate, visible
from .ai import generate
from .views import view
from .contracts import json_check
from .bridge import invoke, checked
from .frontend import Error
from .data import Data, DATA_ARITIES, encode, decode


@dataclass(slots=True)
class Cell:
    value: object


def display(value):
    if isinstance(value, (Variant, Function, Instance)):
        return repr(value)
    if isinstance(value, frozenset):
        return "{" + ", ".join(sorted(display(x) for x in value)) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(display(x) for x in value) + "]"
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def sets(fn):
    def apply(a, b):
        if not isinstance(a, frozenset) or not isinstance(b, frozenset):
            raise TypeError("Ожидались два множества")
        return fn(a, b)
    return apply


BINARY = {
    "+": op.add, "-": op.sub, "*": op.mul, "/": op.truediv, "%": op.mod,
    "^": op.pow, "<": op.lt, ">": op.gt, "<=": op.le, ">=": op.ge,
    "==": op.eq, "!=": op.ne, "∈": lambda a, b: a in b,
    "∉": lambda a, b: a not in b, "∪": sets(op.or_),
    "∩": sets(op.and_), "∖": sets(op.sub)
}
UNARY = {"-": op.neg, "+": op.pos, "!": op.not_, "√": math.sqrt}
def get_field(obj, key, fallback):
    if not isinstance(obj, dict) or not isinstance(key, str):
        raise TypeError("get ожидает объект и строковый ключ")
    return obj.get(key, fallback)


def with_field(obj, key, value):
    if not isinstance(obj, dict) or not isinstance(key, str):
        raise TypeError("with_field ожидает объект и строковый ключ")
    return {**obj, key: value}


def trim(text):
    if not isinstance(text, str):
        raise TypeError("trim ожидает строку")
    return text.strip()


def assert_eq(actual, expected):
    if actual != expected:
        raise ValueError(f"Получено {display(actual)}, ожидалось {display(expected)}")
    return True


def json_equal(actual, expected, *, diagnostic=False):
    """Сравнение значений JSON с различением boolean и number на любой глубине."""
    def visit(a, b, path):
        if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
            for key in b:
                if not visit(a[key], b[key], f"{path}[{key!r}]"):
                    return False
        elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            for i, (left, right) in enumerate(zip(a, b)):
                if not visit(left, right, f"{path}[{i}]"):
                    return False
        elif a != b or isinstance(a, bool) != isinstance(b, bool):
            if diagnostic:
                raise ValueError(f"{path}: получено {encode(a)}, ожидалось {encode(b)}")
            return False
        return True

    # До сравнения исключаем множества, BLOB и другие значения вне модели JSON.
    encode(actual)
    encode(expected)
    return visit(actual, expected, "$")


def assert_json(actual, expected):
    return json_equal(actual, expected, diagnostic=True)


FUNCTIONS = {
    "is_int": (1, lambda x: type(x) is int),
    "is_list": (1, lambda x: isinstance(x, list)),
    "lower": (1, lambda s: str.lower(s)),
    "upper": (1, lambda s: str.upper(s)),
    "split": (2, lambda s, sep: str.split(s, sep)),
    "join": (2, lambda sep, items: str.join(sep, items)),
    "keys": (1, lambda obj: list(dict.keys(obj))),
    "json_check": (2, json_check),
    "json_equal": (2, json_equal),
    "assert_json": (2, assert_json),
    "json_decode_strict": (1, lambda text: decode(text, unique=True)),
    "assert_eq": (2, assert_eq),
    "view": (2, view),
    "response": (2, lambda status, body: {"status": status, "body": body}),
    "object": (0, dict), "json_encode": (1, encode), "json_decode": (1, decode),
    "get": (3, get_field), "with_field": (3, with_field),
    "is_string": (1, lambda x: isinstance(x, str)),
    "is_object": (1, lambda x: isinstance(x, dict)),
    "trim": (1, trim),
    "len": (1, len), "sum": (1, sum), "abs": (1, abs), "sqrt": (1, math.sqrt),
    "sin": (1, math.sin), "cos": (1, math.cos), "floor": (1, math.floor),
    "div": (2, op.floordiv), "slice": (3, lambda x, i, j: x[i:j]),
    "set": (1, frozenset), "range": (2, lambda i, j: list(range(i, j))),
}
ARITIES = {name: pair[0] for name, pair in FUNCTIONS.items()}
ARITIES.update(DATA_ARITIES)
ARITIES.update(print=1, tool=2, ai=1)


def execute(program, tools=None, limit=None, output=print, trace=None, *, env=None, start_ip=0, data=None,
            entry="<main>", arguments=(), model=None, client=None, explanation=None):
    stack, frames, handlers = [], [], []
    name, ip = entry, start_ip
    layouts = program.layouts

    def bind(key, values):
        expected = program.annotations[key][0]
        if len(values) != len(expected):
            raise TypeError(f"{key} ожидает аргументов: {len(expected)}")
        for value, typ in zip(values, expected):
            require(layouts, value, typ)
        return {i: Cell(value) for i, value in enumerate(values)}

    if env is None:
        try:
            env = bind(entry, arguments)
        except TypeError as exc:
            raise Error(program[entry][0].pos, str(exc)) from None
    steps = 0
    functions = {k: v[1] for k, v in FUNCTIONS.items()}
    data = data or Data()
    functions.update({key: getattr(data, key) for key in DATA_ARITIES})
    if "request" not in program.signatures and "request" not in program.contracts:
        def request(method, path, payload):
            if client is None:
                raise ValueError("HTTP-тесту нужен test ... --app main.liza")
            return client(method, path, payload)
        functions["request"] = request
    functions["print"] = lambda x: output(display(x))
    functions["ai"] = lambda prompt: generate(model, prompt)
    functions["tool"] = lambda key, data: invoke(tools or {}, key, data)
    for key, contract in program.contracts.items():
        functions[key] = lambda data, k=key, c=contract: checked(tools or {}, k, data, c)
    while True:
        ins = program[name][ip]
        code, arg = ins.op, ins.arg
        if limit is not None and steps >= limit:
            raise Error(ins.pos, "Исчерпан лимит инструкций")
        steps += 1
        if explanation is not None:
            explanation.observe(name, ins, stack, len(frames))
        if trace:
            trace(f"{name}:{ip:04} {code} {arg!r}  stack={stack!r}")
        ip += 1
        try:
            if code == "CONST":
                stack.append(arg)
            elif code == "PI":
                stack.append(math.pi)
            elif code == "DECLARE":
                env[arg] = Cell(stack.pop())
            elif code == "STORE":
                env[arg].value = stack.pop()
            elif code == "LOAD":
                stack.append(env[arg].value)
            elif code == "FUNCTION":
                stack.append(Function(arg))
            elif code == "CLOSURE":
                key, captures = arg
                stack.append(Function(key, captures={i: env[o] for o, i in captures}))
            elif code == "CHECK":
                require(layouts, stack[-1], arg)
            elif code == "SETFIELD":
                value = stack.pop()
                write_member(layouts, stack.pop(), arg, value, program.owners[name])
            elif code == "METHOD":
                cls, key, bound = arg
                member = layouts[cls].methods[key]
                visible(layouts, member, program.owners[name])
                stack.append(Function(member.key, stack.pop() if bound else None))
            elif code == "DISCARD":
                stack.pop()
            elif code == "BOOL":
                stack.append(bool(stack.pop()))
            elif code == "UNARY":
                stack.append(UNARY[arg](stack.pop()))
            elif code == "OPTIONAL":
                field, obj = stack.pop(), stack.pop()
                if obj is None:
                    stack.append(None)
                elif isinstance(obj, dict):
                    stack.append(obj.get(field))
                elif isinstance(obj, Instance):
                    stack.append(read_member(layouts, obj, field, program.owners[name]))
                else:
                    raise TypeError("Оператор ?. ожидает объект или null")
            elif code in ("BINARY", "INDEX"):
                right, left = stack.pop(), stack.pop()
                if code == "INDEX" and isinstance(left, Instance):
                    stack.append(read_member(layouts, left, right, program.owners[name]))
                    continue
                fn = op.getitem if code == "INDEX" else BINARY[arg]
                stack.append(fn(left, right))
            elif code == "RANGE":
                stop, start = stack.pop(), stack.pop()
                stack.append(range(start, stop))
            elif code == "ITER":
                env[arg] = iter(stack.pop())
            elif code == "NEXT":
                iterator, item, end = arg
                try:
                    env[item] = Cell(next(env[iterator]))
                except StopIteration:
                    del env[iterator]
                    ip = end
            elif code == "KEEP_VALUE":
                if stack[-1] is not None:
                    ip = arg
                else:
                    stack.pop()
            elif code == "TRY":
                handlers.append((len(frames), len(stack), arg))
            elif code == "END_TRY":
                handlers.pop()
            elif code == "THROW":
                thrown = stack.pop()
                if not handlers:
                    raise Error(ins.pos, f"Необработанное исключение: {display(thrown)}")
                depth, height, resume = handlers.pop()
                while len(frames) > depth:
                    name, ip, env, _ = frames.pop()
                del stack[height:]
                stack.append(thrown)
                ip = resume
            elif code == "MATCH":
                targets, fallback = arg
                ip = targets.get(stack.pop().name, fallback)
            elif code == "JUMP":
                ip = arg
            elif code == "IF_FALSE":
                if not stack.pop():
                    ip = arg
            elif code in ("KEEP_FALSE", "KEEP_TRUE"):
                if stack[-1] == (code == "KEEP_TRUE"):
                    ip = arg
                else:
                    stack.pop()
            elif code in ("LIST", "SET", "CALL", "OBJECT", "INVOKE", "NEW"):
                count = arg[1] if code in ("CALL", "NEW") else arg
                if code == "OBJECT":
                    count = len(arg)
                start = len(stack) - count
                values = stack[start:]
                del stack[start:]
                if code == "LIST":
                    stack.append(values)
                elif code == "SET":
                    stack.append(frozenset(values))
                elif code == "OBJECT":
                    obj = {}
                    for field, value in zip(arg, values):
                        if field is None:
                            if not isinstance(value, dict):
                                raise TypeError("После ... ожидается объект")
                            obj.update(value)
                        else:
                            obj[field] = value
                    stack.append(obj)
                elif code == "CALL" and arg[0] in functions:
                    # Число аргументов прямого вызова уже проверил компилятор.
                    stack.append(functions[arg[0]](*values))
                else:
                    instance = None
                    if code == "NEW":
                        instance, ctor = instantiate(layouts, arg[0], program.owners[name])
                        if not ctor:
                            stack.append(instance)
                            continue
                        target = Function(ctor.key, instance)
                    else:
                        target = stack.pop() if code == "INVOKE" else Function(arg[0])
                    if not isinstance(target, Function):
                        raise TypeError("Ожидалась функция")
                    key = target.name
                    if key in functions:
                        if len(values) != program.arities[key]:
                            raise TypeError(f"{key} ожидает аргументов: {program.arities[key]}")
                        stack.append(functions[key](*values))
                    else:
                        if target.bound is not None:
                            values.insert(0, target.bound)
                        local = bind(key, values)
                        frames.append((name, ip, env, instance))
                        name, ip, env = key, 0, {**target.captures, **local}
            elif code == "RETURN":
                while handlers and handlers[-1][0] == len(frames):
                    handlers.pop()
                require(layouts, stack[-1], program.annotations[name][1])
                if not frames:
                    return steps if entry == "<main>" else stack.pop()
                name, ip, env, instance = frames.pop()
                if instance is not None:
                    stack[-1] = instance
            else:
                raise RuntimeError(code)
            if stack and isinstance(stack[-1], complex):
                raise ValueError("Комплексные числа пока не поддерживаются")
            if stack and isinstance(stack[-1], float) and not math.isfinite(stack[-1]):
                raise ValueError("Результат вне диапазона вещественных чисел")
        except ZeroDivisionError:
            raise Error(ins.pos, "Деление на ноль") from None
        except (ArithmeticError, LookupError, TypeError, ValueError, OSError) as exc:
            callers = " → ".join([frame[0] for frame in frames[-5:]] + [name])
            raise Error(ins.pos, f"{callers}: {exc}") from None
