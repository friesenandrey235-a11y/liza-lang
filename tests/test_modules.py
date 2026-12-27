import tempfile
import unittest
from pathlib import Path

from liza.modules import load
from liza.vm import execute, ARITIES
from liza.compiler import build
from liza.frontend import Error
from liza.repl import Session


class Modules(unittest.TestCase):
    def test_standard(self):
        output = []
        execute(build(load("examples/modules.liza"), ARITIES), output=output.append)
        self.assertEqual(output, ["2", "7.0", "100", "{A, B, C}"])

    def test_local(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "entry.liza"
            mod = Path(d) / "helper.liza"
            file.write_text('import "helper.liza"; import "helper.liza"; print(f());')
            mod.write_text('fn f(){return 42;}')
            output = []
            execute(build(load(file), ARITIES), output=output.append)
            self.assertEqual(output, ["42"])
            for bad in ['import "entry.liza";', 'print(1);', 'import "../entry.liza";']:
                mod.write_text(bad)
                with self.assertRaises(Error):
                    load(file)

    def test_repl(self):
        s = Session()
        out = []
        for line in ["λx := 5", "λx = λx + 1", "λx"]:
            s.submit(line, out.append)
        self.assertEqual(out, ["6"])
