import tempfile
from pathlib import Path
import unittest

from liza.bridge import register, invoke
from liza.frontend import Error
from test_liza import run, compile_text, cli, EX


class Stability(unittest.TestCase):
    def test_range_iterator(self):
        text = "fn first() {for i in range(7, 100) {return i;}} print(first());"
        self.assertIn("RANGE", [x.op for x in compile_text(text)["first"]])
        self.assertEqual(run(text), ["7"])
        self.assertEqual(run("print(range(1,4));"), ["[1, 2, 3]"])
        self.assertEqual(run('fn first(){ for i in range(9, 10^50) {return i;} } print(first());'), ["9"])

    def test_bridge_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "large.py"
            path.write_text("print('a'*1048577)")
            tools = register(["large="+str(path)])
            for payload in ("x", "a"*1048577):
                with self.assertRaisesRegex(ValueError, "1 МиБ"):
                    invoke(tools, "large", payload)

    def test_invalid_builtins(self):
        for source in ['print(get(2,"a",0));', 'print(trim([]));']:
            with self.assertRaises(Error):
                run(source)
        self.assertEqual(cli("run", EX / "first.liza", "--limit", "-1").returncode, 2)
