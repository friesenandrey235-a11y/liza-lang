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
    if sys.argv[1:2] == ["pkg"]:
        from .packages import main as package_command
        try:
            return package_command(sys.argv[2:])
        except (OSError, ValueError, RuntimeError) as error:
            print(f"Liza: {error}", file=sys.stderr)
            return 1
    if sys.argv[1:] == ["lsp"]:
        from .lsp import main as language_server
        return language_server()
    if len(sys.argv) == 1 or sys.argv[1:] == ["repl"]:
        from .repl import repl
        repl()
        return 0
    parser = argparse.ArgumentParser(prog="liza", description="Язык Liza · Developing Lab",
        epilog="Также: liza repl | liza lsp | liza pkg --help | liza --version")
    parser.add_argument("--version", action="version", version=f"Liza {__version__}")
    parser.add_argument("mode", choices=["routes", "new", "run", "test", "check", "tokens", "ast", "code", "trace", "asm", "serve"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--tool", action="append", default=[], metavar="ИМЯ=ФАЙЛ")
    parser.add_argument("--limit", type=int, help="Максимальное число команд ВМ")
    parser.add_argument("--db", type=Path, help="Файл SQLite")
    parser.add_argument("--data-dir", type=Path, help="Каталог для текстовых файлов")
    parser.add_argument("--index", type=Path, help="HTML-файл для GET / в режиме serve")
    parser.add_argument("--port", type=int, default=8080, help="Порт localhost для serve")
    parser.add_argument("--ollama", metavar="МОДЕЛЬ", help="Включить ai() для run")
    parser.add_argument("--api", action="store_true", help="Создать проект Liza Web")
    parser.add_argument("--app", type=Path, help="HTTP-приложение для test с временной базой")
    parser.add_argument("--explain", action="store_true", help="Пояснять исполнение run или HTTP-запросы")
    args = parser.parse_args()
    if args.explain and not (args.mode in ("run", "serve") or (args.mode == "test" and args.app)):
        parser.error("--explain доступен для run, serve или test с --app")
    if args.index and (args.mode != "serve" or args.index.suffix != ".html"):
        parser.error("--index принимает .html только для serve")
    if args.app and args.mode not in ("check", "test"):
        parser.error("--app доступен только для test или check")
    if args.api and args.mode != "new":
        parser.error("--api доступен только для new")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit должен быть положительным")
    if args.mode == "test" and (args.tool or args.data_dir or args.db):
        parser.error("test выполняет чистые функции без инструментов, файлов и баз")
    if args.ollama and args.mode != "run":
        parser.error("--ollama разрешён только для run")
    if args.mode == "serve" and (args.tool or args.data_dir or not 0 <= args.port <= 65535):
        parser.error("serve требует порт 0..65535 и не допускает --tool или --data-dir")
    try:
        if args.mode == "new":
            from .project import create
            create(args.file, api=args.api)
            return 0
        source = args.file.read_text(encoding="utf-8")
        if args.mode == "tokens":
            for t in lex(source):
                print(f"{t.line}:{t.col}  {t.text}")
            return 0
        ast = load(args.file, source)
        if args.mode == "ast":
            print(*tree(ast), sep="\n")
            return 0
        program = build(ast, ARITIES)
        app = build(load(args.app), ARITIES) if args.app else None
        if app is not None and not app.routes and app.signatures.get("handle") != 1:
            raise ValueError("Укажите приложение с маршрутами или handle(request)")
        if args.mode == "routes":
            if not program.routes:
                raise ValueError("Нет объявлений route")
            for route in program.routes:
                print(f"{route.method:6} {route.path:30} {route.action}")
        elif args.mode == "test":
            from .testing import run_tests
            return run_tests(program, args.limit, app, args.explain)
        elif args.mode == "serve":
            from .web import serve
            serve(program, args.db, args.port, args.limit, args.index, args.explain)
        elif args.mode == "code":
            print(*listing(program), sep="\n")
        elif args.mode == "asm":
            from .native import assembly
            print(assembly(program))
        elif args.mode == "check":
            print("OK")
        else:
            trace = (lambda s: print(s, file=sys.stderr)) if args.mode == "trace" else None
            from .explain import Explanation
            explanation = Explanation() if args.explain else None
            try:
                with Data(args.db, args.data_dir) as data:
                    execute(program, register(args.tool), args.limit, trace=trace, data=data,
                            model=args.ollama, explanation=explanation)
            finally:
                if explanation is not None:
                    print(*explanation.report(), sep="\n", file=sys.stderr)
        return 0
    except Error as exc:
        p = exc.pos
        if p.path and p.path != str(args.file.resolve()):
            source = Path(p.path).read_text(encoding="utf-8")
        line = source.split("\n")[p.line - 1]
        print(f"{p.path or args.file}:{p.line}:{p.col}: {exc}\n{line}\n" + " " * (p.col - 1) + "^",
              file=sys.stderr)
    except (OSError, ValueError, RuntimeError, MemoryError) as exc:
        print(f"Liza: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
