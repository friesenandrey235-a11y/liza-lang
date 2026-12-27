import tempfile
import unittest
from pathlib import Path
from test_liza import cli, EX, ROOT
from liza.modules import load
from liza.compiler import build
from liza.vm import ARITIES


class Release(unittest.TestCase):
    def test_suite(self):
        result = cli("test", EX / "checks.liza")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 из 4", result.stdout)

    def test_negative(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "failure.liza"
            for source in ["fn test_bad(x){}", "fn helper(){}",
                           "fn test_bad(){while true {}}", 'print(1); fn test_bad(){}']:
                file.write_text(source)
                self.assertEqual(cli("test", file, "--limit", "50").returncode, 1)
            file.write_text("fn test_a(){assert_eq(2,3);} fn test_b(){assert_eq(1,1);}")
            result = cli("test", file)
            self.assertIn("FAIL test_a", result.stderr)
            self.assertIn("OK test_b", result.stdout)
            self.assertEqual(result.returncode, 1)

    def test_examples(self):
        for path in (ROOT / "examples").rglob("*.liza"):
            with self.subTest(file=path):
                build(load(path), ARITIES)

    def test_new(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "notes"
            self.assertEqual(cli("new", folder).returncode, 0)
            main = folder / "main.liza"
            self.assertEqual(cli("check", main).returncode, 0)
            self.assertEqual(cli("test", folder / "checks.liza").returncode, 0)
            main.write_text("# edited")
            self.assertEqual(cli("new", folder).returncode, 1)
            self.assertEqual(main.read_text(), "# edited")
