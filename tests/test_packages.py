from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from test_liza import EX, ROOT


class Packages(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "shop"
            shutil.copytree(EX / "shop", root)
            def command(*args, good=True):
                proc = subprocess.run([ROOT / "liza-cli", *args], cwd=root,
                                      text=True, capture_output=True, timeout=4)
                self.assertEqual(proc.returncode, 0 if good else 1, proc.stderr)
                return proc.stdout.strip()
            command("pkg", "check")
            self.assertEqual(command("run", "main.liza"), "8500")
            lib = root / "vendor/prices/lib.liza"
            lib.write_text(lib.read_text() + "\n")
            command("pkg", "check", good=False)
            command("run", "main.liza", good=False)
            command("pkg", "lock")
            command("pkg", "check")
            command("pkg", "init", "another", good=False)
            command("pkg", "add", "..", good=False)
            (root / "vendor/prices/linked").symlink_to(root)
            command("pkg", "lock", good=False)
