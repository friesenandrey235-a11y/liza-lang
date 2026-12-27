from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from liza.data import Data
from liza.frontend import Error
from liza.vm import execute
from test_liza import run, compile_text, cli, EX


class Storage(unittest.TestCase):
    def test_objects(self):
        self.assertEqual(run('λx := {"a": [{"n": 7}]}; print(json_decode(json_encode(λx)).a[0].n);'),
                         ["7"])
        with self.assertRaises(Error):
            run('print({"a":1,"a":2});')
        self.assertEqual(run('print(get(object(),"a",4)); print({"a","b"});'), ["4", "{a, b}"])

    def test_denied(self):
        for text in ['sql("SELECT 1", []);', 'read_text("a");', 'write_text("a","b");']:
            with self.assertRaises(Error):
                run(text)

    def test_files(self):
        with TemporaryDirectory() as d, Data(directory=Path(d)) as data:
            self.assertEqual(data.write_text("x", "тест"), 4)
            self.assertEqual(data.read_text("x"), "тест")
            with self.assertRaises(FileExistsError):
                data.write_text("x", "other")
            (Path(d) / "link").symlink_to("x")
            for name in ("link", "../x", "/etc/hosts"):
                with self.assertRaises(ValueError):
                    data.read_text(name)

    def test_sql(self):
        with TemporaryDirectory() as d:
            db = Path(d) / "demo.db"
            for key in (1, 2):
                result = cli("run", EX / "data.liza", "--db", db)
                self.assertIn(f'"id":{key}', result.stdout, result.stderr)
            with self.assertRaises(Error), Data(db) as data:
                execute(compile_text('sql("DELETE FROM notes", []); print(1 / 0);'), data=data)
            with Data(db) as data:
                self.assertEqual(len(data.sql("SELECT * FROM notes", [])), 2)
                self.assertEqual(data.sql("SELECT ? AS s", ["a'b"]), [{"s": "a'b"}])
                for s in ["ATTACH ':memory:' AS another", "PRAGMA database_list", "COMMIT"]:
                    with self.assertRaises(ValueError):
                        data.sql(s, [])
