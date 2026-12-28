import unittest
from test_liza import compile_text, cli, EX, Error
from liza.contracts import json_check


class Liza35(unittest.TestCase):
    def test_nested_contract(self):
        schema = {"id":"int", "tags?":["string"], "name":"?string"}
        self.assertIsNone(json_check({"id":1, "name":None},schema))
        self.assertEqual(json_check({"id":False},schema)["code"], "type")
        self.assertEqual(json_check({"id":1},schema)["path"],["name"])
        self.assertEqual(json_check({"extra":1},schema)["code"],"unknown_field")
        self.assertEqual(json_check({"id":1,"tags":["a",None]},schema)["path"],["tags",1])
        for invalid in [[],["int","string"],{"a":"int","a?":"bool"},{"x?":"typo"}]:
            with self.assertRaises(ValueError):
                json_check({},invalid)

    def test_static_literal(self):
        with self.assertRaisesRegex(Error, "int.*bool"):
            compile_text("class T { static fn f(n:int){} } T::f(true);")

    def test_constructor_literal(self):
        with self.assertRaisesRegex(Error, "int.*bool"):
            compile_text("class T { fn __construct(n:int){} } new T(true);")

    def test_explain(self):
        res = cli("run", EX/"lesson31.liza","--explain")
        self.assertEqual(res.returncode,0,res.stderr)
        self.assertEqual(res.stdout.strip(),"1")
        self.assertIn("условие ложно",res.stderr)
        self.assertIn("Инструкций ВМ",res.stderr)
        self.assertNotIn("Прочитать главу",res.stderr)

    def test_functional(self):
        from liza.compiler import build
        from liza.modules import load
        from liza.vm import execute, ARITIES
        execute(build(load(EX/"functional35.liza"),ARITIES),output=lambda x:None)
