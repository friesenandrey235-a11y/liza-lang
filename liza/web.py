"""Локальный учебный HTTP-сервер. Один запрос — одна ВМ и транзакция."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import sys
from time import perf_counter_ns
from uuid import uuid4
from urllib.parse import parse_qsl, unquote, urlsplit

from .identity import identify
from .views import Page
from .data import DatabaseBusy, database, decode, encode
from .frontend import Error
from .vm import execute
from .routing import resolve

MAX_BODY = 65536


class Reject(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Application:
    def __init__(self, program, db, limit):
        if not program.routes and program.signatures.get("handle") != 1:
            raise ValueError("Нужна функция fn handle(request) с одним параметром")
        self.program = program
        self.db = db
        self.index = None
        self.limit = 100000 if limit is None else limit

    def initialize(self):
        with database(self.db, write=True) as data:
            execute(self.program, data=data, limit=self.limit)

    def dispatch(self, request, explanation=None):
        action = "handle"
        method = request["method"]
        if self.index is not None and request["path"] == "/":
            allow = {"Allow": "GET, HEAD, OPTIONS"}
            if method == "OPTIONS":
                return 204, b"", allow
            if method not in ("GET", "HEAD"):
                return 405, b'{"error":"Method not allowed"}', allow
            return 200, self.index, {"Content-Type": "text/html; charset=utf-8"}
        if self.program.routes:
            action, params, allow = resolve(self.program.routes, method, request["path"],
                                            explanation=explanation)
            if not allow:
                raise Reject(404, "Not found")
            if method == "OPTIONS":
                return 204, b"", {"Allow": allow}
            if not action:
                return 405, b'{"error":"Method not allowed"}', {"Allow": allow}
            request["params"] = params
        if method == "HEAD":
            request["method"] = "GET"
        with database(self.db, write=method in ("POST", "PUT", "PATCH", "DELETE")) as data:
            if explanation is not None:
                explanation.update(action=action, data=data)
            result = execute(self.program, data=data, limit=self.limit,
                             entry=action, arguments=(request,))
            if not isinstance(result, dict) or "body" not in result:
                raise ValueError("Ожидался response(status, body)")
            status = result.get("status")
            if type(status) is not int or not (200 <= status <= 599) or status in (205, 304):
                raise ValueError("Недопустимый статус JSON-ответа")
            if status == 200 and isinstance(result["body"], Page):
                return 200, result["body"].text.encode("utf-8"), {
                    "Content-Type": "text/html; charset=utf-8",
                    "Content-Security-Policy": "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
                }
            if status >= 400:
                raise Reject(status, result["body"])
            if status == 204:
                if result["body"] is not None:
                    raise ValueError("Для 204 ожидается null")
                return status, b"", {}
            return status, encode(result["body"]).encode("utf-8"), {}


class Handler(BaseHTTPRequestHandler):
    server_version = "LizaDev"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, *args):
        pass  # не журналируем query string

    def read_request(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host")
        if host not in hosts or len(self.headers.get_all("Host", [])) != 1:
            raise Reject(403, "Invalid host")
        if self.headers.get("Origin", "http://" + host) != "http://" + host:
            raise Reject(403, "Cross-origin request denied")
        if "Transfer-Encoding" in self.headers:
            raise Reject(400, "Transfer encoding not supported")
        values = self.headers.get_all("Content-Length", ["0"])
        if len(values) != 1 or not values[0].isascii() or not values[0].isdigit():
            raise Reject(400, "Invalid Content-Length")
        principal = None
        if self.server.users is not None:
            principal = identify(self.server.users, self.headers.get_all("Authorization", []))
            if principal is None:
                raise Reject(401, "Unauthorized")
        length = int(values[0])
        if length > MAX_BODY:
            raise Reject(413, "Body too large")
        body = None
        if length:
            if self.headers.get_content_type() != "application/json":
                raise Reject(415, "Expected application/json")
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise Reject(400, "Incomplete body")
            body = decode(raw.decode("utf-8"), unique=True)
            encode(body).encode("utf-8")  # отвергаем одиночные суррогаты
        target = urlsplit(self.path)
        path = unquote(target.path, errors="strict")
        pairs = parse_qsl(target.query, keep_blank_values=True, max_num_fields=50, errors="strict")
        query = dict(pairs)
        if self.server.app.program.routes and len(pairs) != len(query):
            raise Reject(400, "Repeated query parameter")
        return {"user": principal, "method": self.command, "path": path, "parts": path.strip("/").split("/"),
                "query": query, "body": body}

    def handle_api(self):
        request_id = uuid4().hex
        started = perf_counter_ns()
        headers = {}
        explanation = {} if self.server.explain else None
        try:
            try:
                request = self.read_request()
                request["request_id"] = request_id
            except (ValueError, RecursionError, TimeoutError):
                raise Reject(400, "Invalid request or JSON") from None
            status, payload, headers = self.server.app.dispatch(request, explanation)
        except Reject as error:
            status = error.status
            body = error.message
            if explanation is not None and status == 422 and isinstance(body, dict):
                reason = body.get("code")
                if isinstance(reason, str):
                    explanation["reason"] = {
                        "unknown_field": "неизвестное поле",
                        "required": "пропущено обязательное поле",
                        "type": "неверный тип данных",
                    }.get(reason, "")
            try:
                payload = encode({"error": body} if isinstance(body, str) else body).encode("utf-8")
            except (ValueError, TypeError, RecursionError):
                status, payload = 500, b'{"error":"Invalid response"}'
        except DatabaseBusy:
            status, payload = 503, b'{"error":"Database temporarily unavailable","code":"database_busy"}'
            headers["Retry-After"] = "1"
            if explanation is not None:
                explanation["reason"] = "база занята"
        except (Error, ValueError, TypeError, RecursionError) as error:
            print(f"Liza HTTP [{request_id}]: {error}", file=sys.stderr)
            status, payload = 500, b'{"error":"Handler failed"}'
        elapsed = (perf_counter_ns() - started) / 1_000_000
        headers["X-Request-ID"] = request_id
        headers["Server-Timing"] = f"app;dur={elapsed:.3f}"
        if explanation is not None:
            # Только метаданные программы и счётчики. Не печатаем ввод клиента.
            data = explanation.get("data")
            route = explanation.get("route", "—")
            action = explanation.get("action", "—")
            reason = explanation.get("reason", "")
            print(f"{self.command} {route} → {action} · HTTP {status} {reason}".rstrip()
                  + f" · SQL-вызовов {data.statements if data else 0}"
                  + f" · транзакция {data.dialect if data else self.server.dialect}: {data.transaction if data else 'нет'}"
                  + f" · id={request_id} · {elapsed:.3f} ms", file=sys.stderr, flush=True)
        if status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        if status != 204:
            if "Content-Type" not in headers:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD" and status != 204:
            self.wfile.write(payload)

    do_OPTIONS = do_HEAD = do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = handle_api


def server(program, db=None, port=0, limit=None, index=None, explain=False, users=None):
    app = Application(program, db, limit)
    if index is not None:
        if not program.routes or any(route.path == "/" for route in program.routes):
            raise ValueError("--index требует таблицу маршрутов без /")
        app.index = index.read_text(encoding="utf-8").encode("utf-8")
    httpd = HTTPServer(("127.0.0.1", port), Handler)
    try:
        app.initialize()
    except BaseException:
        httpd.server_close()
        raise
    httpd.app = app
    httpd.explain = explain
    httpd.users = users
    from .postgres import POSTGRES
    httpd.dialect = "PostgreSQL" if db is POSTGRES else "SQLite"
    return httpd


def serve(program, db, port, limit, index=None, explain=False, users=None):
    with server(program, db, port, limit, index, explain, users) as httpd:
        print(f"Liza · http://127.0.0.1:{httpd.server_port} · Ctrl+C для выхода", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
