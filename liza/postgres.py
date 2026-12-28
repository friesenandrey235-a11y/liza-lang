"""Необязательный адаптер для доверенного кода и SQL из переносимого подмножества."""
from contextlib import contextmanager
from datetime import date
import os
import re

from .data import Data, DatabaseBusy

POSTGRES = object()


def placeholders(statement, count):
    # Параметры bind остаются у драйвера. Не заменяем ? внутри строк и имён.
    parts = []
    for token in re.findall(r"""'(?:''|[^'])*'|"(?:""|[^"])*"|--|/\*|.""", statement, re.S):
        if token in ("'", '"', ";", "--", "/*", "$", "\\") or "\\" in token:
            raise ValueError("PostgreSQL: используйте одиночный переносимый запрос без комментариев")
        parts.append("%s" if token == "?" else token.replace("%", "%%"))
    if parts.count("%s") != count:
        raise ValueError("Проверьте число параметров SQL")
    return "".join(parts)


class Postgres(Data):
    dialect = "PostgreSQL"

    def __init__(self, directory=None):
        super().__init__(directory=directory)
        try:
            import psycopg2
        except ImportError:
            raise ValueError("Для --postgres требуется psycopg2") from None
        self.driver = psycopg2
        if not os.environ.get("LIZA_POSTGRES_DSN"):
            raise ValueError("Укажите LIZA_POSTGRES_DSN для --postgres")

    @contextmanager
    def errors(self):
        try:
            yield
        except self.driver.Error as exc:
            if exc.pgcode in {"55P03", "40001", "40P01"}:
                raise DatabaseBusy(f"PostgreSQL занята · SQLSTATE {exc.pgcode}") from None
            raise ValueError(f"Ошибка PostgreSQL · SQLSTATE {exc.pgcode or 'unknown'}") from None

    def __exit__(self, kind, value, tb):
        if self.connection is not None:
            con, self.connection = self.connection, None
            try:
                self.transaction = "ошибка завершения"
                with self.errors():
                    if kind:
                        con.rollback()
                        self.transaction = "откат"
                    else:
                        con.commit()
                        self.transaction = "фиксация"
            finally:
                con.close()

    def sql(self, statement, params):
        if not isinstance(statement, str) or not isinstance(params, list):
            raise ValueError("sql ожидает строку и список параметров")
        query = placeholders(statement, len(params))
        with self.errors():
            if self.connection is None:
                self.connection = self.driver.connect(os.environ["LIZA_POSTGRES_DSN"], connect_timeout=4)
                with self.connection.cursor() as cursor:
                    cursor.execute("SET LOCAL lock_timeout = '2s'")
                    cursor.execute("SET LOCAL statement_timeout = '5s'")
            self.statements += 1
            with self.connection.cursor() as cursor:
                cursor.execute(query, params)
                if cursor.description:
                    columns = [c.name for c in cursor.description]
                    return [{k:v.isoformat() if isinstance(v, date) else v
                             for k,v in zip(columns,row)} for row in cursor]
                return {"changes":cursor.rowcount,"last_id":None}
