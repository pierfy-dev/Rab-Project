import unittest
from rabc.parser import parse, ParseError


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


def body(code):
    return parse("i32 main() {" + code + "};")[1][0][4]


class ParserTest(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(body("return 1 + 2 * 3;")[0][1],
                         ("+", ("number", 1), ("*", ("number", 2), ("number", 3))))

    def test_locked_by_default(self):
        self.assertEqual(body("i32 x = 5;")[0][1], "locked")

    def test_if_else(self):
        self.assertEqual(body("if (true) { } else { };")[0][0], "if")

    def test_missing_semicolon(self):
        for code in ("i32 main() { }", "i32 main() { if (true) { } };",
                     "i32 main() { return 0 };"):
            with self.assertRaises(ParseError):
                parse(code)

    def test_sample(self):
        self.assertEqual(len(parse(SAMPLE)[1]), 2)


if __name__ == "__main__":
    unittest.main()
