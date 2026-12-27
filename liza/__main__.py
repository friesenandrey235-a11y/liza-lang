import argparse
import sys
from pathlib import Path

from . import __version__
from .bridge import register
from .compiler import build, listing
from .frontend import Error, lex, tree
from .modules import load
from .data import Data
from .vm import ARITIES, execute


def main():
    if len(sys.argv) == 1 or sys.argv[1:] == ["repl"]:
        from .repl import repl
        repl()
        return 0
    parser = argparse.ArgumentParser(prog="liza", description="Язык Liza · Developing Lab")
    parser.add_argument("--version", action="version", version=f"Liza {__version__}")
    parser.add_argument("mode", choices=["run", "check", "tokens", "ast", "code", "trace", "asm"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--tool", action="append", default=[], metavar="ИМЯ=ФАЙЛ")
    parser.add_argument("--limit", type=int, help="Максимальное число команд ВМ")
    parser.add_argument("--db", type=Path, help="Файл SQLite")
    parser.add_argument("--data-dir", type=Path, help="Каталог для текстовых файлов")
    args = parser.parse_args()
    try:
        source = args.file.read_text(encoding="utf-8")
        tokens = list(lex(source))
        if args.mode == "tokens":
            for t in tokens:
                print(f"{t.line}:{t.col}  {t.text}")
            return 0
        ast = load(args.file, source)
        if args.mode == "ast":
            print(*tree(ast), sep="\n")
            return 0
        program = build(ast, ARITIES)
        if args.mode == "code":
            print(*listing(program), sep="\n")
        elif args.mode == "asm":
            from .native import assembly
            print(assembly(program))
        elif args.mode == "check":
            print("OK")
        else:
            trace = (lambda s: print(s, file=sys.stderr)) if args.mode == "trace" else None
            with Data(args.db, args.data_dir) as data:
                execute(program, register(args.tool), args.limit, trace=trace, data=data)
        return 0
    except Error as exc:
        p = exc.pos
        if p.path and p.path != str(args.file.resolve()):
            source = Path(p.path).read_text(encoding="utf-8")
        line = source.split("\n")[p.line - 1]
        print(f"{p.path or args.file}:{p.line}:{p.col}: {exc}\n{line}\n" + " " * (p.col - 1) + "^",
              file=sys.stderr)
    except (OSError, ValueError, RecursionError, MemoryError) as exc:
        print(f"Liza: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
