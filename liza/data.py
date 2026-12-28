"""Ресурсы одного запуска. Только явно выбранные файлы и база."""
import json
import os
from pathlib import Path
import sqlite3

from .bridge import decode

DATA_ARITIES = {"db_driver": 0, "read_text": 1, "write_text": 2, "sql": 2}


class DatabaseBusy(RuntimeError):
    """Конфликт ресурсов, при котором транзакция не зафиксирована."""


def sqlite_failure(exc):
    code = getattr(exc, "sqlite_errorcode", None)
    if (code is not None and (code & 255) in (5, 6)) or (
            code is None and str(exc) in ("database is locked", "database table is locked", "database is busy")):
        return DatabaseBusy("SQLite занята, транзакция не сохранена")
    return ValueError(f"SQLite: {exc}")


def unsupported_json(value):
    from .objects import Variant
    if isinstance(value, Variant):
        raise TypeError(f"JSON не поддерживает {value}. Преобразуйте вариант через match в строку или число")
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def encode(value):
    return json.dumps(value, default=unsupported_json, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def authorize(action, first, second, database, trigger):
    if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA,
                  sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT,
                  sqlite3.SQLITE_CREATE_VTABLE, sqlite3.SQLITE_DROP_VTABLE):
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and second.lower() == "load_extension":
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def database(db=None, directory=None, *, write=False):
    from .postgres import POSTGRES, Postgres
    return Postgres(directory) if db is POSTGRES else Data(db, directory, write=write)


class Data:
    dialect = "SQLite"

    def db_driver(self):
        return self.dialect.lower()

    def __init__(self, db=None, directory=None, *, write=False):
        self.db = db
        self.write = write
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
                if not con.in_transaction:
                    self.transaction = "не начата"
                elif exc_type:
                    con.rollback()
                    self.transaction = "откат"
                else:
                    con.commit()
                    self.transaction = "фиксация"
            except sqlite3.Error as error:
                if con.in_transaction:
                    con.rollback()
                    self.transaction = "откат"
                raise sqlite_failure(error) from None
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
                self.connection.create_function("liza_lower", 1, lambda s: s.lower() if isinstance(s, str) else None, deterministic=True)
                self.connection.execute("PRAGMA foreign_keys=ON")
                self.connection.execute("BEGIN IMMEDIATE" if self.write else "BEGIN")
                self.connection.set_authorizer(authorize)
            self.statements += 1
            cursor = self.connection.execute(statement, params)
            if cursor.description:
                return [dict(row) for row in cursor]
            return {"changes": cursor.rowcount, "last_id": cursor.lastrowid}
        except sqlite3.Error as exc:
            raise sqlite_failure(exc) from None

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
