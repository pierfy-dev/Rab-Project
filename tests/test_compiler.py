import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from rabc.compiler import CompileError
from rabc.driver import build
from rabc.parser import ParseError


SAMPLE = """
i32 sum(i32 a, i32 b) {
    return a + b;
};

i32 main() {
    locked i32 x = 5;
    open i32 y = 10;
    y = sum(x, y);
    if (y > 10) {
        print(y);
    };
    return 0;
};
"""

INCLUDES = "include std::io;\ninclude std::str;\n"


def run(code, lang="en", typed=""):
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "config.yaml").write_text(f"lang: {lang}\n", encoding="utf-8")
        path = Path(folder, "t.rab")
        path.write_text(code, encoding="utf-8")
        
        return subprocess.run([str(build(path))], capture_output=True, text=True,
                              input=typed, encoding="utf-8")


def main(code):
    return "i32 main() {" + code + " return 0; };"


@unittest.skipUnless(shutil.which("clang"), "clang is not installed")
class CompilerTest(unittest.TestCase):
    def test_sample(self):
        self.assertEqual(run(SAMPLE).stdout, "15\n")

    def test_while_and_bool(self):
        code = main("open i32 i = 0; while (i < 3) { print(i); i = i + 1; }; print(i == 3);")
        self.assertEqual(run(code).stdout, "0\n1\n2\ntrue\n")

    def test_safety_errors(self):
        for code in ("i32 x = 1; x = 2;", "print(y);", "i32 x = true;",
                     "i32 x = 1; if (true) { i32 x = 2; };"):
            with self.assertRaises(CompileError):
                run(main(code))

    def test_for_else_if_and_operators(self):
        code = main("for (open i32 i = 0; i < 4; i = i + 1) {"
                    "  if (i == 0) { print(-1); } else if (i % 2 == 0) { print(i); }"
                    "  else { print(!(i > 0)); }; };"
                    "for (open i32 i = 0; i < 1; i = i + 1) { };"
                    "print(false && 1 / 0 == 0); print(true || 1 / 0 == 0);")
        
        self.assertEqual(run(code).stdout, "-1\nfalse\n2\nfalse\nfalse\ntrue\n")

    def test_float(self):
        code = main("f64 a = 1.5; f32 b = -2.5; print(a * 2.0); print(2.0 * b);"
                    "print(-a); print(a > 1.0); print(1.0 / 0.0 > a);")
        
        self.assertEqual(run(code).stdout, "3\n-5\n-1.5\ntrue\ntrue\n")

    def test_types_do_not_mix(self):
        for code in ("f64 a = 1;", "i32 a = 1.5;", "f32 a = 1.0; f64 b = a;",
                     "print(1 + 1.5);"):
            with self.assertRaises(CompileError):
                run(main(code))

    def test_all_integers(self):
        for bits in (8, 16, 32, 64, 128):
            
            low, high = -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
            top = 2 ** bits - 1
            
            code = main(f"i{bits} a = {low}; i{bits} b = {high}; u{bits} c = {top};"
                        f"print(a); print(b); print(c); print(c / 3); print(b % 7);"
                        f"print(a < 0); print(c > 1);")
            
            self.assertEqual(run(code).stdout.split(),
                             [str(low), str(high), str(top), str(top // 3),
                              str(high % 7), "true", "true"])
            
            for bad in (f"i{bits} x = {high}; print(x * 2);",
                        f"u{bits} x = 0; print(x - 1);",
                        f"i{bits} x = {low}; print(-x);",
                        f"i{bits} x = {low}; print(x / -1);"):
                self.assertEqual(run(main(bad)).returncode, 101, bad)

    def test_type_limits(self):
        for code in ("u8 a = 256;", "u8 a = -1;", "i8 a = 128;",
                     "u8 a = 1; print(-a);", "i8 a = 1; i16 b = a;"):
            with self.assertRaises(CompileError):
                run(main(code))

    def test_f16(self):
        code = main("f16 a = 1.5; open f16 b = a * 2.0; b = b + a; print(b); print(b > a);")
        self.assertEqual(run(code).stdout, "4.5\ntrue\n")

    def test_language(self):
        for lang, runtime, compile_time in (
                ("en", "error: overflow", "undeclared variable"),
                ("it", "errore: overflow", "variabile non dichiarata")):
            result = run(main("print(2147483647 + 1);"), lang)
            
            self.assertEqual(result.stdout.strip(), runtime)
            
            with self.assertRaisesRegex(CompileError, compile_time):
                run(main("print(y);"), lang)

    def test_error_position(self):
        with self.assertRaisesRegex(CompileError, "line 2, column 1"):
            run("i32 main() { i32 x = 1;\nx = 2; return 0; };")
        with self.assertRaisesRegex(CompileError, "line 2, column 7"):
            run("i32 main() {\nprint(y); return 0; };")

    def test_new_operators(self):
        code = main("open i32 i = 0; i++; i += 10; i -= 2; print(i);"
                    "print(i <= 9); print(i >= 10); print(1.5 <= 1.5);"
                    "for (open u8 n = 0; n <= 2; n++) { print(n); };")
        self.assertEqual(run(code).stdout.split(),
                         ["9", "true", "false", "true", "0", "1", "2"])

    def test_conversions(self):
        code = main("i32 a = 7; i32 b = 2; print(f64(a) / f64(b)); print(i32(-2.9));"
                    "u8 c = u8(200); print(i64(c)); print(f16(a)); print(f32(2.5));"
                    "print(f64(i128(a))); print(u128(3.9)); print(i8(i64(-128)));")
        self.assertEqual(run(code).stdout.split(),
                         ["3.5", "-2", "200", "7", "2.5", "7", "3", "-128"])
        for bad in ("i32 x = 300; print(u8(x));", "i32 x = -1; print(u64(x));",
                    "u32 x = 3000000000; print(i32(x));", "print(i32(3000000000.0));",
                    "print(i32(0.0 / 0.0));", "print(u8(-1.0));"):
            self.assertEqual(run(main(bad)).returncode, 101, bad)
        for code in ("print(u8(300));", "print(i32(true));"):
            with self.assertRaises(CompileError):
                run(main(code))

    def test_arrays(self):
        code = main("open i32[6] a = [1, 2, 3, 4, 5]; a.push(6); print(length(a)); print(a.length());"
                    "a[0] = 10; a[1] += 5; a[2]++; a[3] -= 1; print(a[0] + a[1] + a[2] + a[3]);"
                    "print(a.pop()); a.pop(); print(a.length());"
                    "u8[3] b = [200]; print(b[0]); open bool[2] c = []; c.push(true); print(c[0]);"
                    "open i32 sum = 0; for (open i32 i = 0; i < length(a); i++) { sum += a[i]; };"
                    "print(sum);"
                    "for (open i32 n = 0; n < 2; n++) { open i8[1] d = []; d.push(1); };")
        self.assertEqual(run(code).stdout.split(),
                         ["6", "6", "24", "6", "4", "200", "true", "24"])

    def test_array_runtime_errors(self):
        for code in ("i32[6] a = [1]; print(a[1]);", "i32[6] a = [1]; print(a[-1]);",
                     "open i32[1] a = [1]; a.push(2);", "open i32[1] a = []; a.pop();",
                     "open i32[2] a = [1]; a[1] = 3;", "open i32[2] a = [1]; a[0] += a.pop();",
                     "i32[2] a = [1]; u128 i = 340282366920938463463374607431768211455; print(a[i]);"):
            self.assertEqual(run(main(code)).returncode, 101, code)

    def test_array_compile_errors(self):
        for code in ("i32[2] a = [1]; a.push(2);", "i32[2] a = [1]; a[0] = 2;",
                     "i32[2] a = [1]; print(a.pop());", "i32[1] a = [1, 2];",
                     "i32[0] a = [];", "i32[100000] a = [];", "i32[2] a = [true];",
                     "open i32[2] a = [1]; print(a);", "i32 x = 1; print(x[0]);",
                     "i32[2] a = [1]; i32 b = a;", "i32 x = 1; print(length(x));", "i32[2] a = [1]; print(a[true]);"):
            with self.assertRaises(CompileError):
                run(main(code))

    def test_length_needs_parentheses(self):
        with self.assertRaises(ParseError):
            run(main("i32[2] a = [1]; print(a.length);"))

    def test_strings_and_input(self):
        code = INCLUDES + main(
            'print("qual è il tuo nome?"); open std::str nome; std::io::input <- nome;'
            'open i8 eta; std::io::input <- eta;'
            'print("Ciao " + nome + "! Tra un anno farai " + (eta + 1) + " anni.");'
            'print(length(nome)); print(nome == "Piè"); std::str x = "a" + 1.5 + true; print(x);')
        self.assertEqual(run(code, typed="Piè\n17\n").stdout.splitlines(),
                         ["qual è il tuo nome?", "Ciao Piè! Tra un anno farai 18 anni.",
                          "3", "true", "a1.5true"])

    def test_input_types_and_import(self):
        code = "include [input] from std::io;\n" + main(
            "open u128 a; input <- a; open i8 b; input <- b; open f32 c; input <- c;"
            "open bool d; input <- d; print(a); print(b); print(c); print(d);")
        typed = f"{2 ** 128 - 1}\n-128\n2.5\ntrue\n"
        self.assertEqual(run(code, typed=typed).stdout.split(),
                         [str(2 ** 128 - 1), "-128", "2.5", "true"])

    def test_bad_input(self):
        for var_type, typed in (("i8", "128"), ("i8", "ciao"), ("i8", ""), ("u8", "-1"),
                                ("u128", str(2 ** 128)), ("f32", "1e99"), ("f64", "2x"),
                                ("bool", "si"), ("std::str[3]", "ciao")):
            code = INCLUDES + main(f"open {var_type} a; std::io::input <- a;")
            self.assertEqual(run(code, typed=typed + "\n").returncode, 101, (var_type, typed))

    def test_default_values_and_less_than_negative(self):
        code = INCLUDES + main("open i32 a; open f64 b; open bool c; open std::str d;"
                               "open i32[3] e; print(a); print(b); print(c); print(d);"
                               "print(length(e)); print(a<-1);")
        self.assertEqual(run(code).stdout, "0\n0\nfalse\n\n0\nfalse\n")

    def test_string_errors(self):
        for code in ('std::str a = "x"; a = "y";', "std::str a;", "i32 a;",
                     'std::str a = 1;', 'print("a" - 1);', "open std::str[2][2] a;"):
            with self.assertRaises(CompileError):
                run(INCLUDES + main(code))
        for code in (main("open std::str a;"), main("open i8 a; std::io::input <- a;")):
            with self.assertRaises(ParseError):
                run(code)
        long = INCLUDES + main('open std::str[3] a; a = "ciao";')
        self.assertEqual(run(long).returncode, 101)

    def test_ownership(self):
        code = INCLUDES + main(
            'open std::str a = "ciao"; std::str b = a; print(b); a = "nuovo"; print(a);'
            'std::str c = a.clone(); print(a + " " + c); print(a.clone() == c);'
            'open std::str d = ""; for (open i32 i = 0; i < 1000; i++) { d = d + "x"; };'
            'print(length(d)); d = d; print(length(d));'
            'if (true) { std::str e = d; print(length(e)); }; d = b.clone(); print(d);'
            'std::str[8] f = d; std::str g = f; print(f + g);')
        self.assertEqual(run(code).stdout.split("\n")[:-1],
                         ["ciao", "nuovo", "nuovo nuovo", "true", "1000", "1000",
                          "1000", "ciao", "ciaociao"])

    def test_long_input(self):
        code = INCLUDES + main("open std::str a; std::io::input <- a; print(length(a));")
        self.assertEqual(run(code, typed="x" * 5000 + "\n").stdout, "5000\n")

    def test_use_after_move(self):
        for code in ('std::str a = "x"; std::str b = a; print(a);',
                     'std::str a = "x"; std::str b = a; std::str c = a;',
                     'std::str a = "x"; if (true) { std::str b = a; }; print(a);',
                     'std::str a = "x"; open i32 i = 0; while (i < 2) { std::str b = a; i++; };',
                     'std::str a = "x"; std::str b = a; print(length(a));',
                     'i32 a = 1; i32 b = a.clone();'):
            with self.assertRaises(CompileError, msg=code):
                run(INCLUDES + main(code))

    def test_borrowing(self):
        functions = (
            "i32 show(&std::str text) { print(text); return length(text); };"
            "i32 mark(&open std::str text) { text = text + \"!\"; return 1; };"
            "i32 twice(&open std::str text) { mark(&open text); mark(&open text); show(&text); return 0; };"
            "i32 both(&std::str a, &std::str b) { print(a + b); return 0; };"
            "i32 take(std::str text) { if (length(text) > 2) { print(text); return 1; }; return 0; };"
            "i32 read(&open std::str text) { std::io::input <- text; return 0; };")
        code = INCLUDES + functions + main(
            'open std::str name = "Rab"; show(&name); mark(&open name); print(name);'
            'twice(&open name); both(&name, &name);'
            'print(name + " " + mark(&open name)); print(name);'
            'take(name.clone()); take("abc"); std::str[8] small = "fix"; take(small); print(small);'
            'take(name); name = "di nuovo"; read(&open name); print(name);')
        result = run(code, typed="ciao\n")
        self.assertEqual(result.stdout.split("\n")[:-1],
                         ["Rab", "Rab!", "Rab!!!", "Rab!!!Rab!!!", "Rab!!! 1", "Rab!!!!",
                          "Rab!!!!", "abc", "fix", "fix", "Rab!!!!", "ciao"])

    def test_borrow_errors(self):
        functions = (
            "i32 show(&std::str a) { return 0; };"
            "i32 edit(&open std::str a) { return 0; };"
            "i32 mix(&open std::str a, &std::str b) { return 0; };"
            "i32 take(std::str a) { return 0; };"
            "i32 keep(&std::str a, std::str b) { return 0; };")
        start = 'open std::str x = "x"; std::str fixed = "y"; '
        for code in ("show(x);", "edit(&x);", "show(&open x);", "edit(&open fixed);",
                     "take(&x);", "mix(&open x, &x);", "keep(&x, x);", "keep(&x, take(x));",
                     "take(x); show(&x);", "print(&x);", "open i32 n = 1; show(&n);",
                     "while (take(x) == 0) { print(1); };",
                     "for (open i32 i = 0; take(x) == i; i++) {};",
                     "while (take(x) == 1) {}; print(x);"):
            with self.assertRaises(CompileError, msg=code):
                run(INCLUDES + functions + main(start + code))

        for function in ("i32 bad(&std::str a) { std::str b = a; return 0; };",
                         "i32 bad(&std::str a) { a = \"z\"; return 0; };",
                         "i32 bad(std::str[4] a) { return 0; };",
                         "i32 bad(&i32 a) { return 0; };",
                         "std::str bad() { return \"z\"; };"):
            with self.assertRaises(CompileError, msg=function):
                run(INCLUDES + function + main(""))

    def test_missing_return(self):
        with self.assertRaises(CompileError):
            run("i32 main() { if (true) { return 0; }; };")

    def test_runtime_errors(self):
        for code in ("print(1 / 0);", "print(2147483647 + 1);"):
            self.assertEqual(run(main(code)).returncode, 101)


if __name__ == "__main__":
    unittest.main()