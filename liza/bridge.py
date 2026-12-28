"""Вызов только явно зарегистрированных пользователем программ."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import selectors
import tempfile
import time
import sys


def register(specs):
    tools = {}
    for spec in specs:
        name, sep, file = spec.partition("=")
        path = Path(file).resolve()
        if not sep or not name.isidentifier() or name in tools or not path.is_file():
            raise ValueError(f"Неверное объявление --tool {spec}")
        runner = {".py": sys.executable, ".js": "node", ".php": "php"}.get(path.suffix)
        if not runner or not shutil.which(runner):
            raise ValueError(f"Нет интерпретатора для {path}")
        tools[name] = [shutil.which(runner), str(path)]
    return tools


def invoke(tools, name, data, timeout=5):
    if not isinstance(name, str) or name not in tools:
        raise ValueError(f"Нет разрешения для инструмента {name!r}")
    payload = json.dumps(data, allow_nan=False).encode()
    if len(payload) > 1048576:
        raise ValueError(f"{name}: запрос больше 1 МиБ")
    output = bytearray()
    with tempfile.TemporaryFile() as source, selectors.DefaultSelector() as events:
        source.write(payload)
        source.seek(0)
        with subprocess.Popen(
            tools[name], stdin=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=Path(tools[name][1]).parent, env={"PATH": os.defpath, "LANG": "C.UTF-8"}
        ) as proc:
            deadline = time.monotonic() + timeout
            events.register(proc.stdout, selectors.EVENT_READ)
            try:
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not events.select(remaining):
                        raise subprocess.TimeoutExpired(proc.args, timeout)
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > 1048576:
                        raise ValueError(f"{name}: ответ больше 1 МиБ")
                if proc.wait(timeout=max(0, deadline - time.monotonic())):
                    raise ValueError(f"{name}: код завершения {proc.returncode}")
            except subprocess.TimeoutExpired:
                raise ValueError(f"{name}: превышено время ожидания") from None
            finally:
                if proc.poll() is None:
                    proc.kill()
    try:
        return decode(output.decode("utf-8"))
    except ValueError:
        raise ValueError(f"{name}: ожидался один документ JSON") from None


def invalid_number(value):
    raise ValueError(value)


def finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Число вне диапазона")
    return value


def unique_fields(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Повтор поля JSON")
        result[key] = value
    return result


def decode(text, *, unique=False):
    return json.loads(text, parse_constant=invalid_number, parse_float=finite,
                      object_pairs_hook=unique_fields if unique else None)


TYPES = {
    "integer": (int,), "number": (int, float), "boolean": (bool,),
    "string": (str,), "array": (list,), "object": (dict,), "nil": (type(None),)
}


def checked(tools, name, value, contract):
    incoming, outgoing = contract
    if type(value) not in TYPES[incoming]:
        raise ValueError(f"{name}: ожидался вход {incoming}")
    result = invoke(tools, name, value)
    if type(result) not in TYPES[outgoing]:
        raise ValueError(f"{name}: ожидался выход {outgoing}")
    return result
