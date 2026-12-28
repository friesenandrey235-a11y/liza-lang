"""Статическое связывание функций из локальных и стандартных модулей."""
from pathlib import Path

from .packages import inside, verify
from .frontend import Error, Node, Parser, lex

STD = Path(__file__).resolve().parent / "stdlib"


def load(file, source=None):
    root = Path(file).resolve()
    seen, active = set(), set()
    nodes = []
    packages = None

    def visit(path, at=None):
        nonlocal packages
        if path in active:
            raise Error(at, f"Циклический импорт {path.name}")
        if path in seen:
            return
        active.add(path)
        text = source if path == root and source is not None else path.read_text(encoding="utf-8")
        ast = Parser(list(lex(text, str(path)))).program()
        for node in ast.children:
            if node.op == "import":
                target = node.value
                if target.startswith("pkg/"):
                    if path.parent != root.parent:
                        raise Error(node.pos, "Импорт пакета доступен в каталоге главного файла")
                    try:
                        if packages is None:
                            packages = verify(root.parent)
                        entry = packages[target[4:]]
                        base = inside(root.parent, entry["path"])
                        rel = entry["entry"]
                    except (KeyError, ValueError, OSError) as exc:
                        raise Error(node.pos, f"Пакет {target}: {exc}") from None
                elif target.startswith("std/"):
                    base, rel = STD, target[4:] + ".liza"
                else:
                    base, rel = path.parent, target
                child = (base / rel).resolve()
                if (Path(rel).is_absolute() or not child.is_relative_to(base)
                        or child.suffix != ".liza" or not child.is_file()):
                    raise Error(node.pos, f"Недоступный модуль {target}")
                visit(child, node.pos)
            elif path != root and node.op not in ("fn", "class", "interface", "trait", "enum"):
                raise Error(node.pos, "В модуле допустимы функции, типы и импорты")
            else:
                nodes.append(node)
        active.remove(path)
        seen.add(path)
        return ast.pos

    return Node("block", visit(root), children=tuple(nodes))
