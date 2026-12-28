"""Ресурсы одного запуска. Только явно выбранные файлы и база."""
import json
import os
from pathlib import Path
import sqlite3

from .bridge import decode

DATA_ARITIES = {"read_text": 1, "write_text": 2, "sql": 2}


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def authorize(action, first, second, database, trigger):
    if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA,
                  sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT,
                  sqlite3.SQLITE_CREATE_VTABLE, sqlite3.SQLITE_DROP_VTABLE):
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and second.lower() == "load_extension":
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


class Data:
    def __init__(self, db=None, directory=None):
        self.db = db
        self.directory = directory
        self.statements = 0
        self.transaction = "нет"
        self.connection = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.connection is not None:
            con, self.connection = self.connection, None
            try:
                self.transaction = "ошибка завершения"
                con.set_authorizer(None)
                if exc_type:
                    con.rollback()
                    self.transaction = "откат"
                else:
                    con.commit()
                    self.transaction = "фиксация"
            except sqlite3.Error as error:
                raise ValueError(f"SQLite: {error}") from None
            finally:
                con.close()

    def sql(self, statement, params):
        if self.db is None:
            raise ValueError("Для SQL укажите --db")
        if not isinstance(statement, str) or not isinstance(params, list):
            raise ValueError("sql ожидает строку и список параметров")
        try:
            if self.connection is None:
                self.connection = sqlite3.connect(self.db, timeout=2)
                self.connection.row_factory = sqlite3.Row
                self.connection.execute("PRAGMA foreign_keys=ON")
                self.connection.execute("BEGIN")
                self.connection.set_authorizer(authorize)
            self.statements += 1
            cursor = self.connection.execute(statement, params)
            if cursor.description:
                return [dict(row) for row in cursor]
            return {"changes": cursor.rowcount, "last_id": cursor.lastrowid}
        except sqlite3.Error as exc:
            raise ValueError(f"SQLite: {exc}") from None

    def path(self, name):
        if self.directory is None:
            raise ValueError("Для файлов укажите --data-dir")
        if not isinstance(name, str) or not name or Path(name).name != name or name in (".", ".."):
            raise ValueError("Требуется простое имя файла без каталогов")
        path = self.directory / name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("Допустимы только обычные файлы")
        return path

    def read_text(self, name):
        fd = os.open(self.path(name), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, encoding="utf-8") as stream:
            return stream.read()

    def write_text(self, name, text):
        if not isinstance(text, str):
            raise ValueError("Нужна строка")
        with self.path(name).open("x", encoding="utf-8") as stream:
            return stream.write(text)
