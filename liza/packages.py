"""Локальные пакеты без сети, установочных сценариев и глобального кэша."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

MANIFEST = "liza.json"
LOCK = "liza.lock"


def valid_name(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_-]*", value)


def inside(root, rel):
    if not isinstance(rel, str) or not rel or Path(rel).is_absolute():
        raise ValueError("Ожидался относительный путь")
    path = (root / rel).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Выход за пределы проекта: {rel}")
    return path


def manifest(root):
    obj = json.loads(inside(root, MANIFEST).read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or not valid_name(obj.get("name")):
        raise ValueError("Неверное имя пакета")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", str(obj.get("version"))):
        raise ValueError("Ожидается версия X.Y.Z")
    deps = obj.setdefault("dependencies", {})
    if not isinstance(deps, dict) or not all(map(valid_name, deps)):
        raise ValueError("dependencies должен содержать имена пакетов")
    entry = inside(root, obj.get("entry"))
    if entry.suffix != ".liza" or not entry.is_file():
        raise ValueError(f"Нет входного файла {entry}")
    return obj


def snapshot(root):
    obj = manifest(root)
    packages = {}
    for name, rel in sorted(obj["dependencies"].items()):
        folder = inside(root, rel)
        package = manifest(folder)
        if folder == root or package["name"] != name or package["dependencies"]:
            raise ValueError(f"{name}: требуется одноимённый пакет без зависимостей")
        files = {}
        for path in sorted(folder.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"Ссылка внутри пакета: {path}")
            if path.suffix == ".liza" and path.is_file():
                files[path.relative_to(folder).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        packages[name] = {"path": rel, "version": package["version"],
                          "entry": package["entry"], "files": files}
    return {"format": 1, "packages": packages}


def verify(root):
    expected = snapshot(root)
    lock = inside(root, LOCK)
    if not lock.is_file() or json.loads(lock.read_text(encoding="utf-8")) != expected:
        raise ValueError("Зависимости изменились. Проверьте файлы и выполните pkg lock")
    return expected["packages"]


def write(root, name, obj):
    dest = root / name
    if dest.is_symlink():
        raise ValueError("Ссылка вместо файла проекта")
    with NamedTemporaryFile("w", dir=root, delete=False, encoding="utf-8") as out:
        json.dump(obj, out, ensure_ascii=False, sort_keys=True, indent=2)
        out.write("\n")
    Path(out.name).replace(dest)


def main(argv):
    parser = argparse.ArgumentParser(prog="liza pkg")
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("name")
    init.add_argument("--entry", default="main.liza")
    add = sub.add_parser("add")
    add.add_argument("path")
    sub.add_parser("lock")
    sub.add_parser("check")
    sub.add_parser("list")
    remove = sub.add_parser("remove")
    remove.add_argument("name")
    args = parser.parse_args(argv)
    root = Path.cwd()
    if args.action == "init":
        if (root / MANIFEST).exists() or not valid_name(args.name):
            raise ValueError("Проверьте имя проекта и наличие liza.json")
        entry = inside(root, args.entry)
        if entry.suffix != ".liza" or not entry.is_file():
            raise ValueError("Сначала создайте входной файл .liza")
        write(root, MANIFEST, {"name": args.name, "entry": args.entry,
                               "version": "0.1.0", "dependencies": {}})
    elif args.action == "add":
        obj = manifest(root)
        folder = inside(root, args.path)
        other = manifest(folder)
        name = other["name"]
        if folder == root or other["dependencies"] or name in obj["dependencies"]:
            raise ValueError("Нужна новая прямая зависимость без вложенных пакетов")
        obj["dependencies"][name] = args.path
        write(root, MANIFEST, obj)
    elif args.action == "remove":
        obj = manifest(root)
        if args.name not in obj["dependencies"]:
            raise ValueError("Нет такой зависимости")
        del obj["dependencies"][args.name]
        write(root, MANIFEST, obj)
    elif args.action == "list":
        for name, package in sorted(verify(root).items()):
            print(name, package["version"], package["path"])
    elif args.action == "lock":
        write(root, LOCK, snapshot(root))
    else:
        verify(root)
    print("OK")
    return 0
