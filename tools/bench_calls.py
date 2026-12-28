"""Запуск из корня репозитория командой python3 -m tools.bench_calls."""
from statistics import median
from timeit import repeat
from liza.compiler import build
from liza.frontend import Parser, lex
from liza.vm import execute, ARITIES

source = 'for i in range(0, 30000) { abs(i); }'
program = build(Parser(list(lex(source))).program(), ARITIES)
print("median, ms:", round(1000 * median(repeat(lambda: execute(program), number=1, repeat=7)), 2))
