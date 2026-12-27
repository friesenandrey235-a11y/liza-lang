import unittest
from unittest.mock import patch

from liza.frontend import Error
from liza.bridge import decode
from test_liza import run, compile_text


class Contracts(unittest.TestCase):
    def test_types(self):
        with self.assertRaises(Error):
            compile_text("external read(typo): object;")
        with self.assertRaises(Error):
            compile_text("external read(string): object; read();")
        with patch("liza.bridge.invoke") as proc:
            with self.assertRaisesRegex(Error, "вход integer"):
                run("external go(integer): number; go(true);")
            proc.assert_not_called()

    def test_return(self):
        with patch("liza.bridge.invoke", return_value=4):
            with self.assertRaisesRegex(Error, "выход object"):
                run("external go(integer): object; go(2);")
            self.assertEqual(run("external go(integer): number; print(go(2));"), ["4"])

    def test_authority(self):
        with self.assertRaisesRegex(Error, "Нет разрешения"):
            run("external go(integer): number; go(2);")

    def test_json_numbers(self):
        for raw in ["1e999", "NaN", "[Infinity]"]:
            with self.assertRaises(ValueError):
                decode(raw)
