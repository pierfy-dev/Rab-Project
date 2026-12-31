import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from rabc.compiler import CompileError
from rabc.driver import build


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


def run(code, lang="en"):
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "config.yaml").write_text(f"lang: {lang}\n", encoding="utf-8")
        path = Path(folder, "t.rab")
        path.write_text(code, encoding="utf-8")
        
        return subprocess.run([str(build(path))], capture_output=True, text=True)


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

    def test_missing_return(self):
        with self.assertRaises(CompileError):
            run("i32 main() { if (true) { return 0; }; };")

    def test_runtime_errors(self):
        for code in ("print(1 / 0);", "print(2147483647 + 1);"):
            self.assertEqual(run(main(code)).returncode, 101)


if __name__ == "__main__":
    unittest.main()
