"""Создать тестовые учётные записи в новом приватном каталоге на Linux."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("names", nargs="+")
    args = parser.parse_args()
    if len(set(args.names)) != len(args.names) or not all(
            re.fullmatch("[A-Za-z0-9_-]{1,64}",name) for name in args.names):
        parser.error("Выберите уникальные имена из латинских букв, цифр, дефиса и подчёркивания")
    args.directory.mkdir(mode=0o700)
    users = {}
    for name in args.names:
        token = secrets.token_urlsafe(32)
        users[name] = sha256(token.encode("ascii")).hexdigest()
        with (args.directory/(name+".header")).open("x") as f:
            f.write("Authorization: Bearer "+token+"\n")
    with (args.directory/"users.json").open("x") as f:
        json.dump(users, f)


if __name__ == "__main__":
    main()
