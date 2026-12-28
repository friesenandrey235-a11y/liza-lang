"""Из корня проекта запустите python3 -m tools.bench_memory."""
import statistics
import tracemalloc
import gc
from liza.compiler import build
from liza.frontend import Parser, lex
from liza.vm import ARITIES, execute

source = "let total = 0;\n" + "total = total + 1;\n" * 2000 + "assert_eq(total,2000);"
def measure():
    gc.collect()
    tracemalloc.start()
    ast = Parser(list(lex(source))).program()
    program = build(ast, ARITIES)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    execute(program)
    return peak

samples = [measure() for _ in range(5)]
print(samples, "median bytes", statistics.median(samples))
