"""Скомпилировать только проверенные функции лабораторных для автономной ВМ."""
import json
from pathlib import Path
from liza.compiler import build
from liza.modules import load
from liza.vm import ARITIES

root = Path(__file__).resolve().parent
source = root / "lessons.liza"
program = build(load(source), ARITIES)
output = {}
for name in ("bfs", "regions", "product"):
    output[name] = []
    for ins in program[name]:
        if (ins.op not in "CALL INDEX BINARY RETURN LOAD CONST IF_FALSE KEEP_FALSE STORE DECLARE BOOL JUMP LIST OBJECT".split()
                or ins.op == "CALL" and ins.arg not in (("len",1),("slice",3))
                or ins.op == "BINARY" and ins.arg not in ("∈","∉","==","<","*","+")):
            raise ValueError((name, ins))
        output[name].append([ins.op, ins.arg])
print("const lessons=" + json.dumps(output, ensure_ascii=False) + ";")
print("const source=" + json.dumps(source.read_text(), ensure_ascii=False) + ";")
