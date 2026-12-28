import tempfile
import subprocess
import unittest
from pathlib import Path
from test_liza import run, compile_text, cli, EX, ROOT, Error
from liza.web import Application, server


class Release25(unittest.TestCase):
    def test_namespaces(self):
        self.assertEqual(run("""
            namespace A { fn text() { return "a"; } }
            namespace B { fn text() { return upper(A::text()); } }
            print(A::text() + B::text());
        """), ["aA"])
        with self.assertRaises(Error):
            compile_text("class A {} namespace A { fn f() {} }")

    def test_unwind(self):
        self.assertEqual(run("""
            fn fail() { throw 42; }
            fn ok() { try { return 1; } catch(e) { return 0; } }
            try {
                try { print(ok()); print(3 + fail()); }
                catch(e) { throw e+1; }
            } catch(e) { print(e); }
            print(5);
        """), ["1", "43", "5"])
        with self.assertRaises(Error):
            run('try { print(1/0); } catch(e) {}')
        with self.assertRaises(Error):
            run('throw "stop";')

    def test_types(self):
        result = cli('run', EX/'validation.liza')
        self.assertEqual(result.stdout.splitlines(), ['42', 'Liza', 'Проверьте поле title'])
        for code in ['λx: int|int := 1;', 'λx: int|void := 1;', 'λx: string|int := true;']:
            with self.assertRaises(Error):
                compile_text(code)
        self.assertEqual(run('λx: ?int|string := null; λx = "a"; print(λx);'), ['a'])

    def test_library(self):
        self.assertEqual(run('print(join("-",split(lower("A B")," "))); print(keys({"x":1}));'),['a-b','[x]'])

    def test_pkg(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path/'lib').mkdir()
            def pkg(folder,*args):
                return subprocess.check_output([ROOT/'liza-cli','pkg',*args],cwd=folder,text=True)
            for folder in (path, path/'lib'):
                (folder/'main.liza').write_text('')
                pkg(folder,'init',folder.name if folder!=path else 'demo')
            pkg(path,'add','lib')
            pkg(path,'lock')
            self.assertIn('lib 0.1.0 lib',pkg(path,'list'))
            pkg(path,'remove','lib')
            pkg(path,'lock')
            self.assertEqual(pkg(path,'list'),'OK\n')
            self.assertTrue((path/'lib/main.liza').exists())

    def test_index(self):
        program = compile_text('route GET "/data" => data; fn data(r) { return response(200, 1); }')
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'index.html'
            path.write_text('<p>Лиза</p>')
            with server(program, index=path) as http:
                status, data, headers = http.app.dispatch(dict(method='GET',path='/'))
                self.assertEqual((status,data),(200,path.read_bytes()))
                self.assertIn('text/html',headers['Content-Type'])
                self.assertEqual(http.app.dispatch(dict(method='POST',path='/'))[0],405)
                self.assertEqual(http.app.dispatch(dict(method='GET',path='/data'))[1],b'1')
