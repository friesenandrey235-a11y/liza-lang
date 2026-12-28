import hashlib
import json
import secrets
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from liza.identity import load_users
from liza.modules import load
from liza.compiler import build
from liza.postgres import placeholders
from liza.vm import ARITIES
from liza.web import server
from liza.devtools import format_source
from test_liza import cli, compile_text, run, EX, Error


class Four(unittest.TestCase):
    def test_json_variant_hint(self):
        with self.assertRaisesRegex(Error, "Light::On.*match"):
            run('enum Light { On } print(json_encode([Light::On]));')

    def test_match(self):
        self.assertEqual(run("""
            enum Light { On, Off }
            let a: Light = Light::On;
            print(match(a){ Light::On => 2, Light::Off => 1/0 });
            print(match(a){ Light::Off => 0, else => 3 });
            print(a == Light::On);
        """),["2","3","true"])
        with self.assertRaisesRegex(Error,"Ожидался тип Light"):
            run('enum Light { On } print(match("On"){Light::On => 1});')

    def test_exhaustive(self):
        for clauses in ["A::One => 1", "A::One => 1, A::One => 2, else => 3",
                        "A::One => 1, B::Two => 2", "A::Three => 1", "else => 1"]:
            with self.subTest(clauses=clauses), self.assertRaises(Error):
                compile_text("enum A { One, Two } enum B { Two } print(match(A::One){" + clauses + "});")

    def test_tools(self):
        source = 'fn main(){\n print("{"); # }\nreturn 1;\nprint(0);\n}\n'
        pretty = format_source(source)
        self.assertEqual(pretty,format_source(pretty))
        self.assertIn('    print("{"); # }',pretty)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"bad.liza"
            p.write_text(source)
            self.assertIn("L001",cli("lint",p).stdout)
            self.assertEqual(cli("fmt",p).stdout,pretty)
            self.assertEqual(p.read_text(),source)
        debug=cli("debug",EX/"state.liza","--break-line","6",stdin="p\ns\nc\n")
        self.assertIn("строка 6",debug.stderr)
        self.assertEqual(debug.stdout.strip(),"В работе")

    def test_groups_and_template(self):
        code = 'group "/api" { route GET "/welcome" => greet; } fn greet(r) {return view("<p>{{x}}</p>",{"x":"A&B"});}'
        app=compile_text(code)
        self.assertEqual(app.routes[0].path,"/api/welcome")
        with self.assertRaises(Error):
            compile_text(code+'route GET "/api/welcome" => greet;')
        from liza.webtest import test_client
        with test_client(app,None) as request:
            result=request("GET","/api/welcome",None)
            self.assertEqual(result["body"],"<p>A&amp;B</p>")
            self.assertIn("default-src 'none'",result["headers"]["content-security-policy"])

    def test_pg_params(self):
        self.assertEqual(placeholders("SELECT '?', ?, '20%'",1),"SELECT '?', %s, '20%%'")
        for query in ["SELECT 1; SELECT 2", "SELECT ?", "SELECT --x"]:
            with self.assertRaises(ValueError):
                placeholders(query,0)

    def test_private_notes(self):
        tokens={n:secrets.token_urlsafe(32) for n in ("one","two")}
        app=build(load(EX/"private_notes.liza"), ARITIES)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"users.json"
            p.write_text(json.dumps({n:hashlib.sha256(t.encode()).hexdigest() for n,t in tokens.items()}))
            with server(app,db=Path(tmp)/"test.db",users=load_users(p)) as srv:
                thread=Thread(target=srv.serve_forever,args=(0.02,),daemon=True)
                thread.start()
                def req(name,data=None):
                    c=HTTPConnection(*srv.server_address,timeout=3)
                    headers={"Content-Type":"application/json"}
                    if name:
                        headers["Authorization"]="Bearer "+tokens[name]
                    try:
                        c.request("POST" if data else "GET","/api/notes",json.dumps(data) if data else None,headers)
                        with c.getresponse() as response:
                            if response.status == 401:
                                self.assertEqual(response.getheader("WWW-Authenticate"),"Bearer")
                            return response.status,json.loads(response.read())
                    finally:
                        c.close()
                try:
                    self.assertEqual(req(None)[0],401)
                    self.assertEqual(req("one",{"title":"first"})[0],201)
                    self.assertEqual(req("two"),(200,[]))
                    self.assertEqual(req("two",{"owner":"one","title":"x"})[0],422)
                    self.assertEqual(req("one"),(200,[{"title":"first"}]))
                finally:
                    srv.shutdown()
                    thread.join()
