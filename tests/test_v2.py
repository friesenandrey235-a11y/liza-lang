import unittest
from test_liza import run, compile_text, cli, EX, Error, Session
from liza.lsp import analyze, definition


class LanguageTwo(unittest.TestCase):
    def test_examples(self):
        for name, expected in [('functions', ['11','12','18']),
                               ('classes', ['Привет, Лиза!', '{"text":"Привет, Лиза!"}'])]:
            result = cli("run", EX / (name + ".liza"))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), expected)

    def test_capture(self):
        self.assertEqual(run("""
            fn make(x: int) {
                return [fn() { x = x+1; }, fn() => fn() => x];
            }
            λa := make(1); λb := make(9);
            λa[0](); print(λa[1]()()); print(λb[1]()());
        """), ["2", "9"])

    def test_loop_capture(self):
        self.assertEqual(run("""
            λf := []; for i in range(0, 3) { λf = λf + [fn() => i]; }
            print(λf[0]() + λf[2]());
        """), ["2"])

    def test_callable(self):
        self.assertEqual(run("""
            fn apply(f: callable, x) { return f(x); }
            fn twice(x) { return x+x; }
            print(apply(twice, 5)); print(apply(len, [1,2]));
            print((fn(a) => fn(b) => a+b)(3)(9));
        """), ["10","2","12"])

    def test_inheritance(self):
        self.assertEqual(run("""
            interface X { fn value(): int; }
            interface Y extends X {}
            class A implements Y {
                protected n: int;
                fn __construct(n: int) { λthis.n = n; }
                fn value(): int { return λthis.n; }
            }
            class B extends A {
                fn __construct() { parent::__construct(3); }
                fn value(): int { return parent::value() + 1; }
                fn add() { return fn(x) => λthis.n + x; }
            }
            fn read(x: X): int { return x.value(); }
            λa := new A(8); λb := new B(); λf := λb.value;
            print(read(λa)); print(read(λb)); print(λf()); print(λb.add()(4));
        """), ["8","4","4","7"])

    def test_private_factory(self):
        self.assertEqual(run("""
            class A {
                private n: int = 1;
                private fn __construct() {}
                static fn make(): A { return new A(); }
                fn next() { λthis.n = λthis.n+1; return λthis.n; }
            }
            λa := A::make(); print(λa.next()); print(λa.next()); print(A::make().next());
        """), ["2","3","2"])

    def test_types(self):
        self.assertEqual(run("""
            fn maybe(a: ?string): ?string { return a; }
            λa: ?string := maybe(null); λa = "ok"; print(λa);
            fn done(): void { return; } done();
        """), ["ok"])

    def test_compile_errors(self):
        for source in [
            'class A extends B {} class B extends A {}',
            'final class A {} class B extends A {}',
            'abstract class A {} new A();',
            'interface I { fn a(); } class A implements I {}',
            'interface I { fn a(x: int); } class A implements I { fn a(x: bool) {} }',
            'class A { final fn a() {} } class B extends A { fn a() {} }',
            'class A { fn a() {} } class B extends A { private fn a() {} }',
            'trait T { fn x() {} } class A { use T; fn x() {} }',
            'λx: int := true;', 'λx: Unknown := 1;', 'λx: void := null;',
            'fn a(): int { return false; }', 'fn a(x: int) {} a(true);',
            'class A { private a: string = 3; }', 'class A {} new A(1);',
        ]:
            with self.subTest(source=source), self.assertRaises(Error):
                compile_text(source)

    def test_runtime_errors(self):
        for source in [
            'class A { private n = 2; } print(new A().n);',
            'class A { protected n; } new A().n = 1;',
            'class A { private fn x() {} } new A().x();',
            'class A { private fn __construct() {} } new A();',
            'class A { n: int; } print(new A().n);',
            'class A { n: int; } new A().n = false;',
            'class A {} new A().missing = 4;',
            'λx := fn(a) => a; λx();', 'λx := len; λx(1,2);',
            'λx := 3; λx();', 'fn f(): int {} f();',
            'fn f(a: int) {} λx := true; f(λx);',
            'λx: int := 1; λf := fn(a) { λx = a; }; λf("x");',
        ]:
            with self.subTest(source=source), self.assertRaises(Error):
                run(source)

    def test_session(self):
        s, out = Session(), []
        for line in ["fn make(x) { return fn() => x; }", "λf := make(8)",
                     "λg := fn() => 3", "class A { n = 2; }", "λa := new A()"]:
            s.submit(line)
        with self.assertRaises(Error):
            s.submit("λa.n = 5; 1/0;")
        s.submit("λf()+λg()+λa.n", out.append)
        self.assertEqual(out, ["13"])

    def test_ide(self):
        path = (EX / "classes.liza")
        text = path.read_text()
        errors, _, targets = analyze(path.as_uri(), text)
        self.assertFalse(errors)
        line = next(i for i, s in enumerate(text.splitlines()) if "Greeting::" in s)
        self.assertEqual(definition(text, targets, {"line": line, "character": 14})["uri"], path.as_uri())
