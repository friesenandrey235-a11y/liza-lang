"""Тесты на самой Liza. В каждом запуске чистый кадр виртуальной машины."""
import sys
from .frontend import Error
from .vm import execute


def run_tests(program, limit=None):
    if len(program["<main>"]) != 2:
        raise ValueError("Тестовый файл должен содержать только объявления и импорты")
    names = [n for n in program.signatures if n.startswith("test_")]
    if not names:
        raise ValueError("Не найдено функций test_")
    failures = 0
    for name in names:
        if program.signatures[name]:
            print(f"FAIL {name}: тест требует ноль параметров", file=sys.stderr)
            failures += 1
            continue
        try:
            execute(program, entry=name, limit=limit or 100000)
        except Error as exc:
            pos = exc.pos
            print(f"{pos.path}:{pos.line}:{pos.col}: FAIL {name}: {exc}", file=sys.stderr)
            failures += 1
        else:
            print(f"OK {name}")
    print(f"Пройдено {len(names) - failures} из {len(names)}")
    return int(bool(failures))
