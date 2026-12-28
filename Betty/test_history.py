import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
LIZA = os.environ.get("LIZA_BIN", ROOT.parent / "liza-cli")


class History(unittest.TestCase):
    def test_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            db = path / "history.db"
            cli = [ROOT / "betty", "migrations", "--db", db]
            subprocess.run([LIZA, "run", ROOT / "history_check.liza", "--db", db], check=True)
            lines = subprocess.check_output(cli, text=True).splitlines()
            self.assertEqual([line.split("  ")[1] for line in lines],
                             ["old [без номера]", "z_create", "a_insert"])
            shutil.copy(ROOT / "template/app/framework/betty.liza", path)
            bad = path / "fail.liza"
            bad.write_text('import "betty.liza"; fn step() {} Schema::apply("rolled_back",step); throw "abort";')
            result = subprocess.run([LIZA, "run", bad, "--db", db], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("abort", result.stderr)
            self.assertEqual(subprocess.check_output(cli, text=True).splitlines(), lines)
            con = sqlite3.connect(path / "legacy.db")
            try:
                with con:
                    con.execute("CREATE TABLE betty_migrations(name TEXT PRIMARY KEY, applied TEXT)")
                    con.executemany("INSERT INTO betty_migrations VALUES (?, 'same')", [("z",), ("a",)])
            finally:
                con.close()
            self.assertEqual(subprocess.check_output(cli[:-1] + [path / "legacy.db"], text=True).splitlines(),
                             ["same  z [без номера]", "same  a [без номера]"])


if __name__ == "__main__":
    unittest.main()
