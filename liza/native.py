"""Учебная генерация ассемблера GNU для Linux x86-64, System V ABI."""
import operator
from .frontend import Error


def assembly(program):
    code = program["<main>"]
    if len(program) != 1:
        raise Error(code[0].pos, "asm: функции пока не поддерживаются")
    # Два прохода в одном: проверяем диапазон и выдаём операции без свёртки.
    stack, slots = [], {}
    ops = {"+": ("addq", operator.add), "-": ("subq", operator.sub),
           "*": ("imulq", operator.mul)}
    lines = ['.section .rodata', '.Lfmt: .string "%ld\\n"', '.text',
             '.globl main', 'main:', '  pushq %rbp', '  movq %rsp, %rbp']
    size = 1 + max((i.arg for i in code if i.op in ("STORE", "DECLARE")), default=-1)
    lines.append(f"  subq ${16 * ((size + 1) // 2)}, %rsp")
    for index, ins in enumerate(code[:-2]):
        op, arg = ins.op, ins.arg
        if op == "CONST" and type(arg) is int:
            stack.append(arg)
            lines.extend([f"  movabsq ${arg}, %rax", "  pushq %rax"])
        elif op in ("STORE", "DECLARE"):
            slots[arg] = stack.pop()
            lines.append(f"  popq {-8 * (arg + 1)}(%rbp)")
        elif op == "LOAD":
            stack.append(slots[arg])
            lines.append(f"  pushq {-8 * (arg + 1)}(%rbp)")
        elif op == "BINARY" and arg in ops:
            mnemonic, fn = ops[arg]
            b, a = stack.pop(), stack.pop()
            stack.append(fn(a, b))
            lines.extend(["  popq %rcx", "  popq %rax", f"  {mnemonic} %rcx, %rax", "  pushq %rax"])
        elif op == "UNARY" and arg == "-":
            stack[-1] = -stack[-1]
            lines.append("  negq (%rsp)")
        elif op == "CALL" and arg == ("print", 1) and len(stack) == 1:
            stack[-1] = None
            lines.extend(["  popq %rsi", "  leaq .Lfmt(%rip), %rdi", "  xorl %eax, %eax",
                          "  call printf@PLT", "  pushq $0"])
        elif op == "DISCARD":
            stack.pop()
            lines.append("  addq $8, %rsp")
        else:
            raise Error(ins.pos, f"asm: не поддерживается {op} {arg!r}")
        if stack and stack[-1] is None and op != "CALL":
            raise Error(ins.pos, "asm: print допустим только отдельной командой")
        if op == "CALL" and code[index + 1].op != "DISCARD":
            raise Error(ins.pos, "asm: print допустим только отдельной командой")
        if stack and stack[-1] is not None and not -(2**63) <= stack[-1] < 2**63:
            raise Error(ins.pos, "asm: переполнение int64")
    return "\n".join(lines + ["  xorl %eax, %eax", "  leave", "  ret",
                              '.section .note.GNU-stack,"",@progbits'])
