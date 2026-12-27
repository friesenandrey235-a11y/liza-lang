"""Цикл исполнения, стек вызовов и стандартные операции Liza."""
import json
import math
import operator as op

from .ai import generate
from .bridge import invoke, checked
from .frontend import Error
from .data import Data, DATA_ARITIES, encode, decode


def display(value):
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


def trim(text):
    if not isinstance(text, str):
        raise TypeError("trim ожидает строку")
    return text.strip()


def assert_eq(actual, expected):
    if actual != expected:
        raise ValueError(f"Получено {display(actual)}, ожидалось {display(expected)}")
    return True


FUNCTIONS = {
    "assert_eq": (2, assert_eq),
    "response": (2, lambda status, body: {"status": status, "body": body}),
    "object": (0, dict), "json_encode": (1, encode), "json_decode": (1, decode),
    "get": (3, get_field),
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
            entry="<main>", arguments=(), model=None):
    stack, frames = [], []
    name, ip = entry, start_ip
    if env is None:
        env = dict(enumerate(arguments))
    steps = 0
    functions = {k: v[1] for k, v in FUNCTIONS.items()}
    data = data or Data()
    functions.update({key: getattr(data, key) for key in DATA_ARITIES})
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
        if trace:
            trace(f"{name}:{ip:04} {code} {arg!r}  stack={stack!r}")
        ip += 1
        try:
            if code == "CONST":
                stack.append(arg)
            elif code == "PI":
                stack.append(math.pi)
            elif code == "STORE":
                env[arg] = stack.pop()
            elif code == "LOAD":
                stack.append(env[arg])
            elif code == "DISCARD":
                stack.pop()
            elif code == "BOOL":
                stack.append(bool(stack.pop()))
            elif code == "UNARY":
                stack.append(UNARY[arg](stack.pop()))
            elif code in ("BINARY", "INDEX"):
                right, left = stack.pop(), stack.pop()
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
                    env[item] = next(env[iterator])
                except StopIteration:
                    del env[iterator]
                    ip = end
            elif code == "KEEP_VALUE":
                if stack[-1] is not None:
                    ip = arg
                else:
                    stack.pop()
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
            elif code in ("LIST", "SET", "CALL", "OBJECT"):
                count = arg[1] if code == "CALL" else arg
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
                    stack.append(dict(zip(arg, values)))
                elif arg[0] in functions:
                    stack.append(functions[arg[0]](*values))
                else:
                    frames.append((name, ip, env))
                    name, ip, env = arg[0], 0, dict(enumerate(values))
            elif code == "RETURN":
                if not frames:
                    return steps if entry == "<main>" else stack.pop()
                name, ip, env = frames.pop()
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
