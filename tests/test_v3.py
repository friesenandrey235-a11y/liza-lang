from pathlib import Path
import tempfile
import unittest

from test_liza import run, compile_text, cli, EX, Error, ROOT
from liza.lsp import analyze, definition
from liza.web import Application
from liza.modules import load
from liza.vm import ARITIES
from liza.compiler import build


class ReleaseThree(unittest.TestCase):
    def test_spread(self):
        self.assertEqual(run("""
            λa := {"x":1,"y":false}; λb := {...λa,"x":3,...{"y":null}};
            assert_json(λb,{"x":3,"y":null});
            assert_json({"x":3,...λa},λa);
            print(λa.x); print(λb.x);
        """), ["1","3"])
        for source in ['λa := {...[]};','λa := {...null};','λa := {"x":1,...object(),"x":2};']:
            with self.assertRaises(Error):
                run(source)

    def test_optional(self):
        self.assertEqual(run("""
            λa := {"b":false,"n":0};
            print(λa?.missing?.name ?? "none"); print(λa?.b ?? true); print(λa?.n ?? 4);
        """), ["none","false","0"])
        for source in ['print(3?.key);','class A {private z;} print(new A()?.z);',
                       'λa := object(); λa?.x = 1;']:
            with self.assertRaises(Error):
                run(source)

    def test_route(self):
        program = compile_text("""
            route GET "/entries/{id}" => Entries::show;
            class Entries {
                static fn show(r: object): object {return response(200, r.params.id);}
            }
        """)
        status, body, _ = Application(program,None,None).dispatch(dict(method='GET',path='/entries/42'))
        self.assertEqual((status,body),(200,b'"42"'))

    def test_bad_route(self):
        for method in ['private static fn a(x) {}','fn a(x) {}','static fn a() {}',
                       'static fn a(x: int) {}','static fn a(x): string {return "";}']:
            with self.subTest(method=method), self.assertRaises(Error):
                compile_text('route GET "/x" => C::a; class C {'+method+'}')

    def test_editor(self):
        uri = (EX/'profile.liza').as_uri()
        code = 'route GET "/" => C::show;\nclass C {\n static fn show(r) {return response(200,null);}\n}'
        errors, _, targets = analyze(uri,code)
        self.assertFalse(errors)
        pos = definition(code, targets, {'line':0,'character':21})
        self.assertEqual(pos['range']['start']['line'],2)

    def test_neighbour_import(self):
        from shutil import copytree
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"shop"
            copytree(EX/'shop',folder)
            (folder/'part.liza').write_text('import "pkg/prices";')
            (folder/'main.liza').write_text('import "part.liza";')
            build(load(folder/'main.liza'),ARITIES)

    def test_profile(self):
        result = cli('run', EX/'profile.liza')
        self.assertEqual(result.stdout.splitlines(), ['Изучить объекты','Автор не указан','Первая запись'])
