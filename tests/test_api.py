import json
import sqlite3
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from liza.compiler import build
from liza.frontend import Error
from liza.modules import load
from liza.routing import resolve
from liza.vm import ARITIES
from liza.web import server
from test_liza import cli, compile_text, run


class Routes(unittest.TestCase):
    def test_json_type_identity(self):
        self.assertEqual(run('print(false == 0);'), ["true"])
        with self.assertRaisesRegex(Error, "false"):
            run('assert_json({"a":[false]}, {"a":[0]});')
        with self.assertRaises(Error):
            run('assert_json({1}, {1});')
        with self.assertRaisesRegex(Error, "Повтор"):
            run(r'json_decode_strict("{\"a\":1,\"a\":2}");')
        self.assertEqual(run('print(assert_json({"a":1,"b":[]},{"b":[],"a":1.0}));'), ["true"])

    def test_ambiguous_and_invalid(self):
        for source in [
            'route GET "/{a}" => f; route GET "/{b}" => f;',
            'route GET "/{a}/{a}" => f;', 'route GET "/x" => missing;',
            'route GET "/{a" => f;', 'route GET "/x" => wrong; fn wrong(){}',
            'route GET "/x" => f; fn handle(r){}', 'route BAD "/x" => f;'
        ]:
            with self.subTest(source=source), self.assertRaises(Error):
                compile_text(source + 'fn f(req){return response(200, "ok");}')

    def test_static_precedence(self):
        routes = compile_text('''
            route GET "/tasks/{id}" => item;
            route GET "/tasks/current" => current;
            fn item(r){} fn current(r){}
        ''').routes
        self.assertEqual(resolve(routes, "GET", "/tasks/current")[0], "current")
        self.assertEqual(resolve(routes, "GET", "/tasks/5")[1], {"id": "5"})
        self.assertFalse(resolve(routes, "GET", "/tasks/")[2])

    def test_cli_does_not_run_application(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "api"
            result = cli("new", root, "--api")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / "requests.http").exists())
            routes = cli("routes", root / "main.liza")
            self.assertEqual(len(routes.stdout.splitlines()), 5, routes.stderr)
            self.assertIn("DELETE", routes.stdout)
            self.assertEqual(cli("test", root / "checks.liza").returncode, 0)
            self.assertFalse(list(root.glob("*.sqlite3")))


class Rest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "demo"
        self.assertEqual(cli("new", root, "--api").returncode, 0)
        self.program = build(load(root / "main.liza"), ARITIES)
        self.db = root / "tasks.sqlite3"
        self.start()

    def start(self):
        self.http = server(self.program, db=self.db)
        worker = threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True)
        worker.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(self.http.shutdown)

    def call(self, verb, path, status, body=None):
        c = HTTPConnection(*self.http.server_address, timeout=3)
        try:
            if isinstance(body, dict):
                body = json.dumps(body, ensure_ascii=False).encode()
            c.request(verb, path, body, {"Content-Type": "application/json; charset=UTF-8"})
            response = c.getresponse()
            data = response.read()
            self.assertEqual(response.status, status, data)
            if verb == "HEAD" or status == 204:
                self.assertEqual(data, b"")
            if status == 204:
                self.assertIsNone(response.getheader("Content-Length"))
            else:
                self.assertEqual(response.getheader("Content-Type"), "application/json; charset=utf-8")
            self.headers = response.headers
            return json.loads(data) if data else None
        finally:
            c.close()

    def test_headers(self):
        self.call("HEAD", "/tasks", 200)
        self.assertEqual(self.headers["Content-Length"], "2")
        self.call("OPTIONS", "/tasks", 204)
        self.assertEqual(self.headers["Allow"], "GET, HEAD, POST, OPTIONS")
        self.call("PUT", "/tasks/1", 405)
        self.assertEqual(self.headers["Allow"], "GET, HEAD, PATCH, DELETE, OPTIONS")
        self.call("HEAD", "/other", 404)

    def test_json_validation(self):
        for body in [b'{"title":"A","title":"B"}', b'{"title":"ok","v":{"a":1,"a":2}}',
                     b'{', b'{"title":"\xff"}', b'{"n":NaN}']:
            self.call("POST", "/tasks", 400, body)
        for title in [None, 0, "   ", "a"*201, [], {}]:
            self.call("POST", "/tasks", 422, {"title": title})
        self.call("GET", "/tasks?status=open&status=done", 400)
        self.assertEqual(self.call("GET", "/tasks", 200), [])

    def test_lifecycle(self):
        task = self.call("POST", "/tasks", 201, {"title": " λ 🐍 "})
        self.assertEqual(task, {"id": 1, "title": "λ 🐍", "status": "open"})
        self.http.shutdown()
        self.http.server_close()
        self.start()
        for id_value in ["01", "1e0", "1.0", "abc", "-1"]:
            self.call("GET", "/tasks/" + id_value, 404)
        self.call("PATCH", "/tasks/1", 422, {"status": "unknown"})
        self.assertEqual(self.call("GET", "/tasks/1", 200), task)
        self.call("PATCH", "/tasks/1", 200, {"status": "done"})
        self.assertEqual(self.call("GET", "/tasks?status=open", 200), [])
        self.assertEqual(len(self.call("GET", "/tasks?status=done", 200)), 1)
        self.call("DELETE", "/tasks/1", 204)
        self.call("GET", "/tasks/1", 404)
        with sqlite3.connect(self.db) as conn:
            plan = conn.execute("EXPLAIN QUERY PLAN SELECT * FROM tasks WHERE id = ?", ("1",))
            self.assertIn("SEARCH", plan.fetchone()[3])

    def test_native_http_suite(self):
        suite = self.db.parent / "http_tests.liza"
        self.call("POST", "/tasks", 201, {"title": "Keep me"})
        result = cli("test", suite, "--app", suite.parent / "main.liza")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("3 из 3", result.stdout)
        self.assertEqual(self.call("GET", "/tasks/1", 200)["title"], "Keep me")
        self.assertIn("--app", cli("test", suite).stderr)

    def test_fresh_database_per_test(self):
        suite = self.db.parent / "isolation.liza"
        suite.write_text('''
        fn test_write() {
            assert_eq(request("POST", "/tasks", {"title":"A"}).status, 201);
        }
        fn test_empty() {assert_eq(request("GET", "/tasks", null).body, []);}
        ''')
        result = cli("test", suite, "--app", suite.parent / "main.liza")
        self.assertEqual(result.returncode, 0, result.stderr)
