from contextlib import closing
import sqlite3
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest

from liza.compiler import build
from liza.modules import load
from liza.vm import ARITIES
from liza.web import server, Application
from test_liza import EX, compile_text


class Web(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "test.db"

    def start(self, program=None):
        self.http = server(program or build(load(EX / "tasks.liza"), ARITIES), db=self.db)
        thread = threading.Thread(target=self.http.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.http.shutdown)

    def request(self, method, path, status, body=None, headers=None):
        connection = http.client.HTTPConnection(*self.http.server_address, timeout=3)
        try:
            if body is not None and not isinstance(body, bytes):
                body = json.dumps(body).encode()
            connection.request(method, path, body, headers or {"Content-Type": "application/json"})
            response = connection.getresponse()
            result = json.loads(response.read())
            self.assertEqual(response.status, status, result)
            return result
        finally:
            connection.close()

    def test_busy_begin_and_commit(self):
        from liza.webtest import request
        self.start()
        for begin in ("BEGIN IMMEDIATE", "BEGIN"):
            with self.subTest(begin=begin), closing(sqlite3.connect(self.db)) as lock:
                lock.execute(begin)
                lock.execute("SELECT * FROM tasks").fetchall()
                self.assertEqual(self.request("GET", "/tasks", 200), [])
                reply = request(self.http.server_address, "POST", "/tasks", {"title":"pending"})
                self.assertEqual(reply["status"], 503)
                self.assertEqual(reply["body"]["code"], "database_busy")
                self.assertEqual(reply["headers"]["retry-after"], "1")
            self.assertEqual(self.request("GET", "/tasks", 200), [])
        self.request("POST", "/tasks", 201, {"title":"ok"})

    def test_request_identity(self):
        from liza.webtest import request
        self.start(compile_text('fn handle(r){return response(200,r.request_id);}'))
        a,b = [request(self.http.server_address,"GET","/",None) for _ in range(2)]
        self.assertNotEqual(a["body"],b["body"])
        for result in (a,b):
            self.assertEqual(result["body"],result["headers"]["x-request-id"])

    def test_bad_sql_is_not_busy(self):
        from liza.data import Data
        with self.assertRaisesRegex(ValueError, "no such table"), Data(self.db, write=True) as data:
            data.sql("SELECT * FROM missing", [])

    def test_crud_and_restart(self):
        self.start()
        self.assertEqual(self.request("GET", "/tasks", 200), [])
        title = "Лиза ' ? ; --"
        task = self.request("POST", "/tasks", 201, {"title": title})
        self.assertEqual(task, {"title": title, "id": 1, "status": "open"})
        self.assertEqual(self.request("GET", "/tasks?status=open", 200), [task])
        self.http.shutdown()
        self.http.server_close()
        self.start()
        self.assertEqual(self.request("GET", "/tasks/1", 200), task)
        self.request("PATCH", "/tasks/1", 200, {"status": "done"})
        self.assertEqual(self.request("GET", "/tasks?status=open", 200), [])
        self.assertEqual(self.request("GET", "/tasks?status=done", 200)[0]["id"], 1)
        self.assertEqual(self.request("GET", "/stats", 200), {"total": 1, "done": 1, "open": 0})
        self.request("DELETE", "/tasks/1", 200)
        self.request("GET", "/tasks/1", 404)

    def test_validation(self):
        self.start()
        for bad in [b"{", b"NaN", b'"\\ud800"', [], {"title": 42}, {"title": "  "},
                    {"title": "a"*201}, {"title": {}}]:
            self.request("POST", "/tasks", 400, bad)
        self.request("POST", "/tasks", 413, b"x"*65537)
        self.request("POST", "/tasks", 415, b"{}", {"Content-Type": "text/plain"})
        self.request("GET", "/tasks?status=bad", 400)
        self.request("PUT", "/tasks", 405)
        self.request("GET", "/missing", 404)
        self.request("GET", "/tasks", 403, headers={"Host": "other.invalid"})
        self.request("GET", "/tasks", 403, headers={"Origin": "http://other.invalid"})
        self.assertEqual(self.request("GET", "/tasks", 200), [])

    def test_rollback(self):
        self.start(compile_text('''
            sql("CREATE TABLE t (n INTEGER)", []);
            fn handle(r) {
                if r.method == "GET" {return response(200, sql("SELECT * FROM t", []));}
                sql("INSERT INTO t VALUES (3)", []);
                return response(409, "cancel");
            }
        '''))
        self.request("POST", "/", 409)
        self.assertEqual(self.request("GET", "/", 200), [])

    def test_hello(self):
        self.start(build(load(EX / "hello.liza"), ARITIES))
        result = self.request("GET", "/?name=A%26B", 200)
        self.assertEqual(result["message"], "Привет, A&B!")

    def test_handler_required(self):
        with self.assertRaisesRegex(ValueError, "handle"):
            Application(compile_text("fn handle() {}"), None, 10)

    def test_cli_serve(self):
        import subprocess
        import signal
        import selectors
        from test_liza import ROOT
        with subprocess.Popen([ROOT / "liza-cli", "serve", EX / "tasks.liza", "--db", self.db,
                               "--port", "0"], stdout=subprocess.PIPE, text=True) as proc:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout, selectors.EVENT_READ)
                    self.assertTrue(selector.select(5))
                address = proc.stdout.readline().split("http://")[1].split()[0]
                self.assertTrue(address.startswith("127.0.0.1:"))
                conn = http.client.HTTPConnection(address, timeout=3)
                try:
                    conn.request("GET", "/stats")
                    self.assertEqual(json.loads(conn.getresponse().read()),
                                     {"total": 0, "done": 0, "open": 0})
                finally:
                    conn.close()
            finally:
                proc.send_signal(signal.SIGINT)
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
            self.assertEqual(proc.returncode, 0)
