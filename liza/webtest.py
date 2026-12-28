"""HTTP-тесты получают изолированный экземпляр приложения и временную SQLite."""
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from urllib.parse import quote
from tempfile import TemporaryDirectory
from threading import Thread

from .data import encode, decode
from .web import server
from .routing import METHODS


def request(address, method, path, body):
    if method not in (*METHODS, "HEAD", "OPTIONS"):
        raise ValueError("Недопустимый метод HTTP")
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError("Нужен путь внутри тестового приложения")
    client = HTTPConnection(*address, timeout=5)
    try:
        payload = None if body is None else encode(body).encode("utf-8")
        client.request(method, quote(path, safe="/?&=;%:+,@!$()*~"), payload, {"Content-Type": "application/json"})
        with client.getresponse() as response:
            raw = response.read(1048577)
            if len(raw) > 1048576:
                raise ValueError("Ответ теста больше 1 МиБ")
            text = raw.decode("utf-8")
            html = response.headers.get_content_type() == "text/html"
            return {"status": response.status,
                    "body": (text if html else decode(text, unique=True)) if raw else None,
                    "headers": {k.lower(): v for k, v in response.getheaders()}}
    except HTTPException as exc:
        raise ValueError(f"Ошибка HTTP: {exc}") from None
    finally:
        client.close()


@contextmanager
def test_client(app, limit, explain=False):
    with TemporaryDirectory() as folder:
        with server(app, db=Path(folder) / "test.sqlite3", limit=limit, explain=explain) as http:
            worker = Thread(target=http.serve_forever, args=(0.02,), daemon=True)
            worker.start()
            try:
                yield lambda method, path, body: request(http.server_address, method, path, body)
            finally:
                http.shutdown()
                worker.join()
