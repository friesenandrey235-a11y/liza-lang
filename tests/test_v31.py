import unittest
from test_liza import compile_text, run, Error, cli, EX


class Liza31(unittest.TestCase):
    def test_literal_calls(self):
        for prefix, name in [("fn f(x:int){}", "f"),
                             ("namespace N { fn f(x:int){} }", "N::f")]:
            with self.subTest(name=name):
                compile_text(prefix + name + "(2);")
                with self.assertRaisesRegex(Error, "int.*bool"):
                    compile_text(prefix + name + "(true);")
                with self.assertRaisesRegex(Error, "int.*bool"):
                    run(prefix + " let bad = true; " + name + "(bad);")

    def test_json_equality(self):
        self.assertEqual(run("""
            print(false == 0);
            print(json_equal(false,0));
            print(json_equal({"a":[1,true]}, {"a":[1,1]}));
            print(json_equal({"x":1,"y":null},{"y":null,"x":1.0}));
            print(json_equal([1], [1,2]));
            print(json_equal({"a":null},object()));
        """), ["true","false","false","true","false","false"])
        with self.assertRaisesRegex(Error, r"\$\['a'\]\[0\]"):
            run('assert_json({"a":[true]}, {"a":[1]});')

    def test_explain_mode(self):
        result = cli("check", EX / "first.liza", "--explain")
        self.assertEqual(result.returncode, 2)
        self.assertIn("serve", result.stderr)

    def test_explanation(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from liza.webtest import test_client
        app = compile_text("""
            route PATCH "/items/{id}" => edit;
            sql("CREATE TABLE t(n INTEGER)", []);
            fn edit(r) {
                sql("INSERT INTO t VALUES (1)", []);
                return response(422, {"code":"unknown_field","field":"private"});
            }
        """)
        for enabled in [False, True]:
            log = StringIO()
            with redirect_stderr(log), test_client(app, None, explain=enabled) as request:
                result = request("PATCH", "/items/secret?token=hidden", {"x":"value"})
            self.assertEqual(result["status"], 422)
            self.assertEqual(result["body"]["field"], "private")
            rid = result["headers"]["x-request-id"]
            self.assertRegex(rid, r"^[0-9a-f]{32}$")
            duration = result["headers"]["server-timing"].split("=")[1]
            self.assertGreaterEqual(float(duration),0)
            self.assertEqual(log.getvalue(), (
                "PATCH /items/{id} → edit · HTTP 422 неизвестное поле"
                " · SQL-вызовов 1 · транзакция SQLite: откат" f" · id={rid} · {duration} ms\n" if enabled else ""))

    def test_lesson(self):
        result = cli("run", EX / "lesson31.liza")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "1")

    def test_explain_cli(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as folder:
            app, tests = Path(folder)/"app.liza", Path(folder)/"tests.liza"
            app.write_text('''
                route GET "/ping" => ping;
                route POST "/save" => save;
                fn ping(r) { return response(200, true); }
                fn save(r) {
                    sql("CREATE TABLE t(id INTEGER)", []);
                    return response(201, true);
                }
            ''')
            tests.write_text('''
                fn test_example() {
                    assert_eq(request("GET","/ping",null).status,200);
                    assert_eq(request("POST","/save",null).status,201);
                }
            ''')
            result = cli("test", tests, "--app", app, "--explain")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("SQL-вызовов 0 · транзакция SQLite: нет", result.stderr)
            self.assertIn("SQL-вызовов 1 · транзакция SQLite: фиксация", result.stderr)
