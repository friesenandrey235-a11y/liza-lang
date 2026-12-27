"""Вызов только явно зарегистрированных пользователем программ."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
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
    payload = json.dumps(data, allow_nan=False)
    try:
        result = subprocess.run(
            tools[name], input=payload, capture_output=True, timeout=timeout,
            encoding="utf-8", cwd=Path(tools[name][1]).parent,
            env={"PATH": os.defpath, "LANG": "C.UTF-8"},
        )
    except subprocess.TimeoutExpired:
        raise ValueError(f"{name}: превышено время ожидания") from None
    if result.returncode:
        raise ValueError(f"{name}: код завершения {result.returncode}")
    try:
        return decode(result.stdout)
    except ValueError:
        raise ValueError(f"{name}: ожидался один документ JSON") from None


def invalid_number(value):
    raise ValueError(value)


def finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Число вне диапазона")
    return value


def decode(text):
    return json.loads(text, parse_constant=invalid_number, parse_float=finite)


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
