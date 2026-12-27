import json
import platform
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from liza import __version__
from liza.bridge import invoke, register
from liza.compiler import build
from liza.frontend import Error, Parser, lex
from liza.native import assembly
from liza.repl import Session
from liza.vm import ARITIES, execute

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
TOOLS = [f"{p.stem}={p}" for p in (EX / "tools").glob("*") if p.is_file()]


def compile_text(source):
    return build(Parser(list(lex(source))).program(), ARITIES)


def run(source, tools=None):
    output = []
    execute(compile_text(source), limit=100000, output=output.append, tools=tools)
    return output


def cli(*args, stdin=""):
    return subprocess.run([ROOT / "liza-cli", *args], input=stdin, text=True,
                          capture_output=True, cwd="/tmp", timeout=10)


class Language(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(run("print(2+3*4); print(-2^2); print(2^3^2);"), ["14", "-4", "512"])

    def test_unbounded_integer(self):
        self.assertEqual(run("print(div(2^1000, 2^998));"), ["4"])

    def test_sets(self):
        self.assertEqual(run("print({1,2} ∪ {2,3}); print(1 ∈ {1}); print(3 ∉ {});"),
                         ["{1, 2, 3}", "true", "true"])

    def test_lex(self):
        self.assertEqual(run('let число = 5; # ok\nprint("a//b"); print(число ≥ 2);'),
                         ["a//b", "true"])

    def test_scopes(self):
        self.assertEqual(run("let x=2; if true {let x=5; print(x);} print(x);"), ["5", "2"])

    def test_short_circuit(self):
        self.assertEqual(run("print(false && (1/0)); print(true || (1/0));"), ["false", "true"])

    def test_stack(self):
        self.assertEqual(run("fn f(n) {if n == 0 {return 0;} return 1+f(n-1);} print(f(2000));"), ["2000"])

    def test_forward_calls(self):
        self.assertEqual(run("print(f()); fn f(){return g();} fn g(){return 9;}"), ["9"])

    def test_bad_programs(self):
        for s in ["return 1;", "let x = 1", "if true {", "print(missing);", "x=3;",
                  "fn f(a,a){}", "let x=2; let x=4;", "print();", "print(1/0);",
                  "print([][5]);", "print(√(-1));", "print(1e999);", 'print("oops);',
                  "print(3 > 2 > 1);", "print(1 ∩ 2);", "if true { let x=1; } print(x);", "@"]:
            with self.subTest(s=s), self.assertRaises(Error):
                run(s)

    def test_limit(self):
        with self.assertRaisesRegex(Error, "лимит"):
            execute(compile_text("while true {}"), limit=50)

    def test_graph(self):
        self.assertEqual(run((EX / "graph.liza").read_text()), ["{A, B, C}", "{D}"])

    def test_math(self):
        self.assertEqual(run((EX / "math.liza").read_text()),
                         ["{3, 4}", "{1, 2, 3, 4, 5}", "{1, 2}", "5.0", "1.0", "3628800"])

    def test_matrix(self):
        self.assertEqual(run((EX / "matrix.liza").read_text()), ["[17, 39]"])

    def test_machine(self):
        self.assertEqual(run((EX / "tape.liza").read_text()), ["[6, 3, 1, 1]"])

    def test_denied(self):
        with self.assertRaisesRegex(Error, "Нет разрешения"):
            run((EX / "orchestra.liza").read_text())

    def test_bridge_errors(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "t.py"
            for code in ["print('bad')", "exit(2)", "import time; time.sleep(2)"]:
                file.write_text(code)
                with self.assertRaises(ValueError):
                    invoke(register(["t=" + str(file)]), "t", None, timeout=0.3)

    @unittest.skipUnless(shutil.which("node") and shutil.which("php"), "Node and PHP")
    def test_orchestra(self):
        self.assertEqual(run((EX / "orchestra.liza").read_text(), register(TOOLS)),
                         run((EX / "graph.liza").read_text()))
        with self.assertRaises(ValueError):
            invoke(register(TOOLS), "verify", [{"reachable": ["D"]}, ["A"]])

    def test_repl_transaction(self):
        session = Session()
        out = []
        session.submit("let x=3")
        session.submit("print(x)", out.append)
        with self.assertRaises(Error):
            session.submit("x=2; print(1/0);", out.append)
        session.submit("x^2", out.append)
        self.assertEqual(out, ["3", "9"])

    def test_repl_cli(self):
        result = cli(stdin="fn f(n) {\nreturn n * 5;\n}\nf(3)\n:quit\n")
        self.assertIn("15", result.stdout)

    def test_cli(self):
        self.assertEqual(cli("--version").stdout.strip(), "Liza " + __version__)
        for cmd in ["tokens", "ast", "code", "check", "trace", "run", "asm"]:
            result = cli(cmd, EX / "first.liza")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(result.stdout)
        failed = cli("run", EX / "orchestra.liza")
        self.assertEqual(failed.returncode, 1)
        self.assertIn(":2:13:", failed.stderr)
        self.assertIn("^", failed.stderr)
        self.assertEqual(cli("check", EX / "orchestra.liza").stdout, "OK\n")

    def test_editors(self):
        base = ROOT / "editors/liza-language"
        config = json.loads((base / "package.json").read_text())
        self.assertEqual(config["version"], __version__)
        for file in base.rglob("*.json"):
            for item in json.loads(file.read_text()).get("patterns", []):
                if "match" in item:
                    re.compile(item["match"])
        ElementTree.parse(ROOT / ".run/Liza.run.xml")
        for task in json.loads((ROOT / ".vscode/tasks.json").read_text())["tasks"]:
            args = [a.replace("${file}", str(EX / "first.liza")) for a in task["args"]]
            self.assertEqual(cli(*args).returncode, 0)

    def test_unsupported_native(self):
        for s in ["print(1/3);", "print(9223372036854775807+1);", "while true {}",
                  "let x=print(1);", "fn a(){}"]:
            with self.assertRaises(Error):
                assembly(compile_text(s))

    @unittest.skipUnless(shutil.which("gcc") and platform.machine() == "x86_64"
                         and platform.system() == "Linux", "GNU/Linux x86-64")
    def test_native(self):
        with tempfile.TemporaryDirectory() as d:
            src, binary = Path(d) / "test.s", Path(d) / "test"
            for s in [(EX / "first.liza").read_text(),
                      "let x=10; let y=4; print(x-y); x=-x; print(x*y); print(2);"]:
                src.write_text(assembly(compile_text(s)) + "\n")
                subprocess.run(["gcc", src, "-o", binary], check=True)
                self.assertEqual(subprocess.check_output([binary], text=True).splitlines(), run(s))


if __name__ == "__main__":
    unittest.main()
