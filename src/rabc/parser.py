# parser.py trasforma i token del lexer nel tree della struct rab.
# Verifica funzioni, istruzioni, espressioni e restituisce i nodi usati dal compilatore.
#
# ------ en
#
# parser.py transforms lexer tokens into a syntax tree for the Rab structure.
# It validates functions, statements and expressions, returning nodes used by the compiler.



import os
import pprint
import re
import sys
from .i18n import position, set_language, t
from .lexer import tokenize, LexError

LEVELS = [("||",), ("&&",), ("==", "!="), ("<", ">", "<=", ">="), ("+", "-"), ("*", "/", "%")]

TYPE_NAMES = tuple(f"{sign}{bits}" for sign in "iu" for bits in (8, 16, 32, 64, 128)
                   ) + ("f16", "f32", "f64", "bool")

MODULES = {"io": ("input",), "str": ()}
MAX_STRING_SIZE = 4096
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


class ParseError(Exception):
    pass


class Node(tuple):
# nodo dell'albero: una tupla che ricorda riga e colonna
#
# ------ en
#
# tree node: a tuple that remembers its line and column
    line = None
    column = None


def locate(node, token):
    if not isinstance(node, Node):
        node = Node(node)
        node.line, node.column = token.line, token.column
    return node


class Parser:
# mantiene la posizione corrente nei token e costruisce il tree
# 
# ------ en
#
# keeps track of the current token position and builds the syntax tree
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.modules = set()
        self.imported = set()

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        token = self.peek()
        self.pos += 1

        return token

    def error(self, expected):
        token = self.peek()
        raise ParseError(t("expected", at=position(token.line, token.column),
                           expected=expected, found=token.text or t("end_of_file")))

    def accept(self, text):
        if self.peek().text == text:
            return self.advance()
        return None

    def expect(self, text):
        return self.accept(text) or self.error(f"'{text}'")

    def name(self):
        if self.peek().kind != "NAME":
            self.error(t("a_name"))
        return self.advance().text

    def ahead(self, offset):
        return self.tokens[min(self.pos + offset, len(self.tokens) - 1)].text

    def include(self):
# include std::io;   oppure   include [input] from std::io;
#
# ------ en
#
# include std::io;   or   include [input] from std::io;
        self.expect("include")
        wanted = []

        if self.accept("["):
            wanted.append(self.name())

            while self.accept(","):
                wanted.append(self.name())
            self.expect("]")
            self.expect("from")

        self.expect("std")
        self.expect("::")
        module = self.peek().text

        if module not in MODULES:
            self.error("'io' / 'str'")
        self.advance()

        for name in wanted:
            if name not in MODULES[module]:
                raise ParseError(t("not_in_module", name=name, module=module))
            self.imported.add(name)

        if not wanted:
            self.modules.add(module)
        self.expect(";")

    def string_type(self):
        token = self.peek()
        self.expect("std")
        self.expect("::")
        self.expect("str")

        if "str" not in self.modules:
            raise ParseError(f"{position(token.line, token.column)}: "
                             + t("needs_include", module="str"))
        size = 0

        if self.accept("["):
            if self.peek().kind != "NUMBER":
                self.error(t("a_size"))
            size = int(self.advance().text)

            if not 1 <= size <= MAX_STRING_SIZE:
                raise ParseError(t("bad_size", size=size, limit=MAX_STRING_SIZE))
            self.expect("]")

        return f"str:{size}"

    def type(self):
        if self.peek().text == "std" and self.ahead(2) == "str":
            return self.string_type()

        if self.peek().text not in TYPE_NAMES:
            self.error(t("a_type"))
        return self.advance().text

    def program(self):
# legge tutte le funzioni fino alla fine del source
# 
# ------ en
#
# reads all functions until the end of the source
        functions = []

        while self.peek().text == "include":
            self.include()

        while self.peek().kind != "EOF":
            functions.append(self.function())
        return ("program", functions)

    def function(self):
# interpreta tipo di ritorno, nome, parametri e corpo di una funzione
# 
# ------ en
#
# parses the return type, name, parameters and body of a function
        start = self.peek()
        return_type, name = self.type(), self.name()
        self.expect("(")

        params = self.comma_list(lambda: (self.parameter_type(), self.name()))

        body = self.block()
        self.expect(";")

        return locate(("function", return_type, name, params, body), start)

    def comma_list(self, item):
        items = []

        if not self.accept(")"):
            items.append(item())

            while self.accept(","):
                items.append(item())
            self.expect(")")
        return items

    def parameter_type(self):
# &std::str prende in prestito un testo, &open std::str può anche cambiarlo
#
# ------ en
#
# &std::str borrows a text, &open std::str can also change it
        if not self.accept("&"):
            return self.type()
        mark = "&open " if self.accept("open") else "&"

        return mark + self.type()

    def argument(self):
# quando chiami una funzione scrivi &nome oppure &open nome per prestare
#
# ------ en
#
# when calling a function write &name or &open name to lend
        start = self.peek()

        if not self.accept("&"):
            return self.expression()
        mutable = bool(self.accept("open"))

        return locate(("borrow", mutable, self.name()), start)

    def block(self):
# legge un gruppo di istruzioni racchiuso tra parentesi graffe
# 
# ------ en
#
# reads a group of statements enclosed by curly braces
        self.expect("{")
        statements = []

        while not self.accept("}"):
            if self.peek().kind == "EOF":
                self.error("'}'")
            statements.append(self.statement())
        return statements

    def condition(self):
        self.expect("(")
        expr = self.expression()
        self.expect(")")

        return expr

    def statement(self):
# distingue controlli di flusso, ritorni e istruzioni semplici
# 
# ------ en
#
# distinguishes flow control, returns and simple statements
        start = self.peek()

        if self.accept("if"):
            node = self.if_statement()
        elif self.accept("while"):
            node = ("while", self.condition(), self.block())
        elif self.accept("for"):
            node = self.for_statement()
        elif self.accept("return"):
            node = ("return", self.expression())
        else:
            node = self.simple_statement()
        self.expect(";")

        return locate(node, start)

    def simple_statement(self):
        word = self.peek().text

        if word == "std" and self.ahead(2) == "io":
            return self.full_input()

        if word == "input" and "input" in self.imported and self.ahead(1) == "<":
            self.advance()
            return self.input_target()

        is_string = word == "std" and self.ahead(2) == "str"

        if word in ("open", "locked") + TYPE_NAMES or is_string:
            mode = self.advance().text if word in ("open", "locked") else "locked"
            var_type = self.type()

            if self.accept("["):
                return self.array_declaration(mode, var_type)

            name = self.name()
            value = self.expression() if self.accept("=") else None

            return ("declare", mode, var_type, name, value)
        
        name = self.name()

        if self.accept("["):
            return self.element_assignment(name)

        if self.accept("."):
            node = self.method(name)

            if node[0] in ("length", "clone"):
                self.error("'='")
            return node

        if self.accept("="):
            return ("assign", name, self.expression())

# x += y, x -= y e x++ sono scorciatoie per un'assegnazione
#
# ------ en
#
# x += y, x -= y and x++ are shortcuts for an assignment
        operator = self.peek()

        if operator.text in ("+=", "-=", "++"):
            self.advance()

            if operator.text == "++":
                amount = locate(("number", 1), operator)
            else:
                amount = self.expression()

            current = locate(("variable", name), operator)
            return ("assign", name,
                    locate((operator.text[0], current, amount), operator))

        if self.accept("("):
            return ("call", name, self.comma_list(self.argument))
        self.error(t("or_call"))

    def full_input(self):
        token = self.peek()

        for text in ("std", "::", "io", "::", "input"):
            self.expect(text)

        if "io" not in self.modules and "input" not in self.imported:
            raise ParseError(f"{position(token.line, token.column)}: "
                             + t("needs_include", module="io"))
        return self.input_target()

    def input_target(self):
# la freccia <- salva quello che scrive l'utente in una variabile
#
# ------ en
#
# the <- arrow stores what the user types into a variable
        self.expect("<")
        self.expect("-")

        return ("input", self.name())

    def array_declaration(self, mode, var_type):
# legge per esempio: i32[6] numbers = [1, 2, 3]
#
# ------ en
#
# reads for example: i32[6] numbers = [1, 2, 3]
        if self.peek().kind != "NUMBER":
            self.error(t("a_size"))
        size = int(self.advance().text)

        self.expect("]")
        name = self.name()
        values = []

        if not self.accept("="):
            return ("array", mode, var_type, size, name, None)
        self.expect("[")

        if not self.accept("]"):
            values.append(self.expression())

            while self.accept(","):
                values.append(self.expression())
            self.expect("]")

        return ("array", mode, var_type, size, name, values)

    def element_assignment(self, name):
        index = self.expression()
        self.expect("]")
        operator = self.peek()

        if operator.text not in ("=", "+=", "-=", "++"):
            self.error("'='")
        self.advance()

        if operator.text == "++":
            value = locate(("number", 1), operator)
        else:
            value = self.expression()

        return ("set_index", name, index, operator.text, value)

    def method(self, name):
# numbers.push(x), numbers.pop() e numbers.length()
#
# ------ en
#
# numbers.push(x), numbers.pop() and numbers.length()
        word = self.peek().text

        if word not in ("push", "pop", "length", "clone"):
            self.error("'push', 'pop', 'length' / 'clone'")
        self.advance()

        self.expect("(")

        if word in ("pop", "length", "clone"):
            self.expect(")")
            return (word, name)

        value = self.expression()
        self.expect(")")

        return ("push", name, value)

    def if_statement(self):
        condition, then = self.condition(), self.block()
        other = []

        if self.accept("else"):
            start = self.peek()

            if self.accept("if"):
                other = [locate(self.if_statement(), start)]
            else:
                other = self.block()
        return ("if", condition, then, other)

    def for_statement(self):
        self.expect("(")
        first = self.peek()
        start = locate(self.simple_statement(), first)

        self.expect(";")
        condition = self.expression()

        self.expect(";")
        third = self.peek()
        step = locate(self.simple_statement(), third)

        if step[0] == "declare":
            self.error(t("a_step"))

        self.expect(")")

        return ("for", start, condition, step, self.block())

    def expression(self, level=0):
# risolve le precedenze degli operatori usando una lista di livelli
# 
# ------ en
#
# resolves operator precedence using a list of levels
        if level == len(LEVELS):
            return self.atom()
        
        left = self.expression(level + 1)

        while self.peek().text in LEVELS[level]:
            operator = self.advance()
            left = locate((operator.text, left, self.expression(level + 1)), operator)

        return left

    def atom(self):
        token = self.peek()
        return locate(self.read_atom(), token)

    def read_atom(self):
        token = self.peek()

# conversione di tipo, per esempio f64(x)
#
# ------ en
#
# type conversion, for example f64(x)
        if token.text in TYPE_NAMES and token.text != "bool":
            self.advance()
            self.expect("(")
            expr = self.expression()
            self.expect(")")

            return ("convert", token.text, expr)

        if self.accept("!"):
            return ("!", self.atom())
        
        if self.accept("-"):
            if self.peek().kind == "NUMBER":
                return ("number", -int(self.advance().text))
            
            if self.peek().kind == "FLOAT":
                return ("float", -float(self.advance().text))
            
            return ("neg", self.atom())
        if token.kind == "FLOAT":
            return ("float", float(self.advance().text))
        
        if token.kind == "NUMBER":
            return ("number", int(self.advance().text))
        
        if token.kind == "STRING":
            raw = self.advance().text[1:-1]
            return ("string", re.sub(r"\\(.)", lambda found: ESCAPES[found[1]], raw))
        
        if token.text in ("true", "false"):
            return ("bool", self.advance().text == "true")
        
        if token.kind == "NAME":
            name = self.advance().text

# length(numbers) fa la stessa cosa di numbers.length()
#
# ------ en
#
# length(numbers) does the same as numbers.length()
            if name == "length" and self.accept("("):
                array_name = self.name()
                self.expect(")")
                return ("length", array_name)

            if self.accept("("):
                return ("call", name, self.comma_list(self.argument))

            if self.accept("["):
                index = self.expression()
                self.expect("]")
                return ("index", name, index)

            if self.accept("."):
                node = self.method(name)

                if node[0] == "push":
                    self.error(t("a_value"))
                return node

            return ("variable", name)
        
        if self.accept("("):
            expr = self.expression()
            self.expect(")")

            return expr
        self.error(t("a_value"))


def parse(source):
    return Parser(tokenize(source)).program()


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python -m rabc.parser file.rab")

    set_language(os.path.dirname(os.path.abspath(sys.argv[1])))

    try:
        with open(sys.argv[1], encoding="utf-8-sig") as f:
            tree = parse(f.read())
    except (OSError, UnicodeError, LexError, ParseError) as error:
        sys.exit(t("error", detail=error))
    except RecursionError:
        sys.exit(t("error", detail=t("too_deep")))

    pprint.pprint(tree, width=70)


if __name__ == "__main__":
    main()