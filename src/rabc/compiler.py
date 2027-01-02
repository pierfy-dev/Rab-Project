# compiler.py controlla l'albero sintattico di Rab e lo traduce in LLVM IR.
# Verifica tipi, variabili, funzioni e operazioni, gestendo anche gli errori.
#
# ------ en
#
# compiler.py checks Rab's syntax tree and translates it into LLVM IR.
# It validates types, variables, functions and operations, including errors.
#

import sys

from modules.std.io.input import InputModule, PARSE_INTEGER, READ_LINE, READ_TEXT
from modules.std.str.str import CHARACTERS, COPY_TEXT, StringModule, TEXT_INTEGER
from .common import (ARITHMETIC, COMPARISONS, CompileError, FLOATS, FLOAT_OPERATIONS, INTS,
                     MAX_ARRAY_BYTES, PRINT_INTEGER, TYPES, add_position, always_returns,
                     float_constant, integer_limits, is_literal, string_constant)
from .i18n import t
from .parser import Node

def has_call(node):
# controlla se dentro un'espressione c'è una chiamata a funzione
#
# ------ en
#
# checks whether an expression contains a function call
    if not isinstance(node, (tuple, list)):
        return False

    if node and node[0] == "call":
        return True
    return any(has_call(part) for part in node)


class Compiler(StringModule, InputModule):
    def __init__(self):
        self.functions = {}
        self.counter = 0
        self.arrays = {}
        self.sizes = {}
        self.texts = []
        self.moved = set()
        self.heap = set()

    def new(self, prefix):
        self.counter += 1
        return f"{prefix}{self.counter}"

    def emit(self, line):
        self.lines.append("  " + line)

    def value(self, instruction):
        register = "%" + self.new("t")
        self.emit(f"{register} = {instruction}")
        return register

    def label(self, name):
        self.lines.append(f"{name}:")

    def panic_if(self, condition, message):
        bad, good = self.new("panic"), self.new("ok")
        self.emit(f"br i1 {condition}, label %{bad}, label %{good}")
        self.label(bad)
        self.emit(f"call i32 @puts(ptr @{message})")
        self.emit("call void @exit(i32 101)")
        self.emit("unreachable")
        self.label(good)
# registra tutte le funzioni prima di generare il codice
# 
# ------ en
#
# registers all functions before generating the code
    def compile(self, tree):

        functions = tree[1]

        for node in functions:
            _, return_type, name, params, _ = node

            if return_type.startswith("str:"):
                raise add_position(CompileError(t("string_return")), node)

            for kind_of_param, _ in params:
                is_text = kind_of_param.startswith(("str:", "&"))

                if is_text and kind_of_param.split()[-1].lstrip("&") != "str:0":
                    raise add_position(CompileError(t("only_str_params")), node)

            if name in ("print", "length") or name in self.functions:
                error = CompileError(t("bad_function_name", name=name))
                raise add_position(error, node)
            self.functions[name] = (return_type, [t for t, _ in params])

        if self.functions.get("main") != ("i32", []):
            raise CompileError(t("no_main"))

        out = [
            'declare i32 @printf(ptr, ...)',
            'declare i32 @puts(ptr)',
            'declare void @exit(i32)',
            '@format = private constant [6 x i8] c"%.*g\\0A\\00"',
            '@yes = private constant [5 x i8] c"true\\00"',
            '@no = private constant [6 x i8] c"false\\00"',
            string_constant("overflow", t("run_overflow")),
            string_constant("division", t("run_division")),
            string_constant("conversion", t("run_conversion")),
            string_constant("index", t("run_index")),
            string_constant("full", t("run_full")),
            string_constant("empty", t("run_empty")),
            string_constant("input", t("run_input")),
            string_constant("long", t("run_long")),
            string_constant("word_true", "true"),
            string_constant("word_false", "false"),
            'declare i32 @getchar()',
            'declare i32 @fflush(ptr)',
            'declare i64 @strlen(ptr)',
            'declare ptr @malloc(i64)',
            'declare ptr @realloc(ptr, i64)',
            'declare void @free(ptr)',
            string_constant("memory", t("run_memory")),
            'declare i32 @strcmp(ptr, ptr)',
            'declare ptr @strcpy(ptr, ptr)',
            'declare ptr @strcat(ptr, ptr)',
            'declare ptr @memmove(ptr, ptr, i64)',
            'declare i32 @sprintf(ptr, ptr, ...)',
            'declare double @strtod(ptr, ptr)',
            'declare double @llvm.fabs.f64(double)',
            'declare double @llvm.trunc.f64(double)',
        ]
        for bits in (8, 16, 32, 64, 128):
            for name in ARITHMETIC.values():
                for sign in "su":
                    out.append(f"declare {{i{bits}, i1}} "
                               f"@llvm.{sign}{name}.with.overflow.i{bits}(i{bits}, i{bits})")
        out += [PRINT_INTEGER, TEXT_INTEGER, READ_LINE, PARSE_INTEGER, CHARACTERS,
                COPY_TEXT, READ_TEXT]

        for function in functions:
            try:
                out.extend(self.function(function))
            except CompileError as error:
                raise add_position(error, function)

        out += self.texts
        console = []

        if sys.platform == "win32":
# su Windows il terminale deve usare UTF-8 per mostrare le lettere accentate
#
# ------ en
#
# on Windows the terminal needs UTF-8 to show accented letters
            out.append("declare i32 @SetConsoleOutputCP(i32)")
            out.append("declare i32 @SetConsoleCP(i32)")
            console = ["  call i32 @SetConsoleOutputCP(i32 65001)",
                       "  call i32 @SetConsoleCP(i32 65001)"]

        out += ["define i32 @main() {",
                *console,
                "  %r = call i32 @rab_main()",
                "  ret i32 %r",
                "}"]
        return "\n".join(out) + "\n"

    def function(self, node):
# crea una funzione LLVM e prepara i parametri e lo scope locale
# 
# ------ en
#
# creates an LLVM function and prepares parameters and local scope
        _, return_type, name, params, body = node

        if not always_returns(body):
            raise CompileError(t("missing_return", name=name))
        
        self.return_type = return_type
        self.lines, self.allocas = [], []
        self.moved, self.heap = set(), set()
        self.borrowed = set()
        scope, arguments = {}, []

        for var_type, param in params:
            if param in scope:
                raise CompileError(t("repeated_parameter", name=name, parameter=param))
            
            argument = "%" + self.new("a")

            if var_type.startswith(("str:", "&")):
                arguments.append(f"ptr {argument}")
                self.string_parameter(scope, param, var_type, argument)
                continue

            arguments.append(f"{TYPES[var_type]} {argument}")
            self.variable(scope, param, var_type, "locked", argument)

        self.statements(body, scope)
        self.emit("unreachable")
        header = f"define {TYPES[return_type]} @rab_{name}({', '.join(arguments)}) {{"

        return [header, "entry:"] + self.allocas + self.lines + ["}"]

    def variable(self, scope, name, var_type, mode, value):
        pointer = "%" + self.new("v")
        self.allocas.append(f"  {pointer} = alloca {TYPES[var_type]}")
        self.emit(f"store {TYPES[var_type]} {value}, ptr {pointer}")

        scope[name] = (var_type, mode, pointer)

    def lookup(self, scope, name):
        if name not in scope:
            raise CompileError(t("undeclared", name=name))
        return scope[name]

    def check(self, found, wanted, where):
        if found != wanted:
            raise CompileError(t("mismatch", where=where, wanted=wanted, found=found))

    def statements(self, block, outer):
        scope = dict(outer)
        for node in block:
            self.statement(node, scope)

# alla fine del blocco le stringhe create qui vengono liberate
#
# ------ en
#
# at the end of the block the strings created here are freed
        self.free_strings(scope, outer)

    def statement(self, node, scope):
        try:
            self.compile_statement(node, scope)
        except CompileError as error:
            raise add_position(error, node)

    def compile_statement(self, node, scope):
# converte dichiarazioni, assegnazioni, ritorni e controlli di flusso in LLVM IR
# 
# ------ en
#
# converts declarations, assignments, returns and flow control into LLVM IR
        kind = node[0]

        if kind == "declare":
            _, mode, var_type, name, expr = node

            if name in scope:
                raise CompileError(t("name_used", name=name))
            
            if expr is None and mode == "locked":
                raise CompileError(t("locked_without_value", name=name))

            if var_type.startswith("str:"):
                self.declare_string(node, scope)
                return

            if expr is None:
                value = "0x0000000000000000" if var_type in FLOATS else "0"
                value = "false" if var_type == "bool" else value
                self.variable(scope, name, var_type, mode, value)
                return

            value_type, value = self.expression(expr, scope, var_type)
            self.check(value_type, var_type, f"'{name}'")
            self.variable(scope, name, var_type, mode, value)

        elif kind == "assign":
            var_type, mode, pointer = self.lookup(scope, node[1])

            if "[" in var_type:
                raise CompileError(t("array_as_value", name=node[1]))

            if mode == "locked":
                raise CompileError(t("is_locked", name=node[1]))

            if var_type.startswith("str:"):
                self.assign_string(node, scope)
                return
            
            value_type, value = self.expression(node[2], scope, var_type)
            self.check(value_type, var_type, f"'{node[1]}'")
            self.emit(f"store {TYPES[var_type]} {value}, ptr {pointer}")

        elif kind == "input":
            self.read_input(node[1], scope)

        elif kind == "array":
            self.declare_array(node, scope)

        elif kind == "set_index":
            self.set_element(node, scope)

        elif kind == "push":
            self.push(node, scope)

        elif kind == "pop":
            self.expression(node, scope)

        elif kind == "return":
            value_type, value = self.expression(node[1], scope, self.return_type)
            self.check(value_type, self.return_type, "return")
            self.free_strings(scope, {})
            self.emit(f"ret {TYPES[value_type]} {value}")
            self.label(self.new("after"))

        elif kind == "call" and node[1] == "print":
            self.print_value(node[2], scope)

        elif kind == "call":
            self.expression(node, scope)

        elif kind == "if":
            then, other, end = self.new("then"), self.new("else"), self.new("end")
            self.branch(node[1], scope, then, other)

            before, after = set(self.moved), set()

            for label, inner in ((then, node[2]), (other, node[3])):
                self.moved = set(before)
                self.label(label)
                self.statements(inner, scope)
                self.emit(f"br label %{end}")

                if not always_returns(inner):
                    after |= self.moved

            self.moved = after
            self.label(end)

        elif kind == "while":
            test, loop, end = self.new("test"), self.new("loop"), self.new("end")
            self.emit(f"br label %{test}")
            self.label(test)
            before = set(self.moved)
            self.branch(node[1], scope, loop, end)
            after_condition = set(self.moved)
            self.label(loop)
            self.statements(node[2], scope)

            if not always_returns(node[2]):
                self.check_loop_moves(scope, before)

            self.moved = after_condition
            self.emit(f"br label %{test}")
            self.label(end)

        elif kind == "for":
            _, start, condition, step, inner = node
            local = dict(scope)
            self.statement(start, local)
            test, loop, end = self.new("test"), self.new("loop"), self.new("end")
            self.emit(f"br label %{test}")
            self.label(test)
            before = set(self.moved)
            self.branch(condition, local, loop, end)
            after_condition = set(self.moved)
            self.label(loop)
            self.statements(inner, local)
            self.statement(step, local)

            if not always_returns(inner):
                self.check_loop_moves(local, before)

            self.moved = after_condition
            self.emit(f"br label %{test}")
            self.label(end)
            self.free_strings(local, scope)

    def branch(self, condition, scope, if_true, if_false):
        value_type, value = self.expression(condition, scope)
        self.check(value_type, "bool", t("condition"))
        self.emit(f"br i1 {value}, label %{if_true}, label %{if_false}")

    def print_value(self, arguments, scope):
# gestisce stampa degli int, float e booleani
# 
# ------ en
#
# handles printing integer, decimal and boolean values

        if len(arguments) != 1:
            raise CompileError(t("print_one"))
        
        value_type, value = self.expression(arguments[0], scope)

        if value_type == "str":
            self.emit(f"call i32 @puts(ptr {value})")
            self.release(value)

        elif value_type in INTS:
            signed = value_type[0] == "i"
            negative = "false"

            if INTS[value_type] < 128:
                extend = "sext" if signed else "zext"
                value = self.value(f"{extend} {TYPES[value_type]} {value} to i128")

            if signed:
                negative = self.value(f"icmp slt i128 {value}, 0")
                opposite = self.value(f"sub i128 0, {value}")
                value = self.value(f"select i1 {negative}, i128 {opposite}, i128 {value}")
            self.emit(f"call void @print_integer(i128 {value}, i1 {negative})")

        elif value_type in FLOATS:

            if value_type != "f64":
                value = self.value(f"fpext {TYPES[value_type]} {value} to double")

            digits = FLOATS[value_type][2]
            self.emit(f"call i32 (ptr, ...) @printf(ptr @format, i32 {digits}, double {value})")
        else:
            text = self.value(f"select i1 {value}, ptr @yes, ptr @no")
            self.emit(f"call i32 @puts(ptr {text})")

    def expression(self, node, scope, wanted=None):
        try:
            return self.compile_expression(node, scope, wanted)
        except CompileError as error:
            raise add_position(error, node)

    def compile_expression(self, node, scope, wanted):

        kind = node[0]

        if kind == "string":
            return "str", self.literal(node[1])

        if kind == "borrow":
            raise CompileError(t("borrow_only_call"))

        if kind == "clone":
            var_type = self.lookup(scope, node[1])[0]

            if not var_type.startswith("str:"):
                raise CompileError(t("only_strings", name=node[1]))
            return "str", self.copy_text(self.text_of(node[1], scope))

        if kind == "convert":
            return self.convert(node[1], node[2], scope)

        if kind == "number":
            var_type = wanted if wanted in INTS else "i32"
            low, high = integer_limits(var_type)

            if not low <= node[1] <= high:
                raise CompileError(t("out_of_range", type=var_type, number=node[1]))
            return var_type, str(node[1])
        
        if kind == "float":
            var_type = wanted if wanted in FLOATS else "f64"
            return var_type, float_constant(node[1], var_type)
        if kind == "neg":
            value_type, value = self.expression(node[1], scope, wanted)

            if value_type in FLOATS:
                return value_type, self.value(f"fneg {TYPES[value_type]} {value}")
            
            if value_type not in INTS or value_type[0] != "i":
                raise CompileError(t("no_negation", type=value_type))
            return value_type, self.arithmetic("-", value_type, "0", value)
        
        if kind == "bool":
            return "bool", "true" if node[1] else "false"
        
        if kind == "variable":
            var_type, _, pointer = self.lookup(scope, node[1])

            if "[" in var_type:
                raise CompileError(t("array_as_value", name=node[1]))

            if var_type.startswith("str:"):
                return "str", self.text_of(node[1], scope)
            return var_type, self.value(f"load {TYPES[var_type]}, ptr {pointer}")
        
        if kind == "call":
            return self.call(node[1], node[2], scope)

        if kind == "index":
            element, _, pointer, size, length = self.array(scope, node[1])
            index = self.index_value(node[2], scope)
            return element, self.load_element(element, pointer, size, length, index)

        if kind == "element":
            element, _, pointer, size, length = self.array(scope, node[1])
            return element, self.load_element(element, pointer, size, length, node[2])

        if kind == "length":
            var_type, _, pointer = self.lookup(scope, node[1])

            if var_type.startswith("str:"):
                text = self.text_of(node[1], scope)
                return "i32", self.value(f"call i32 @characters(ptr {text})")

            length = self.array(scope, node[1])[4]
            return "i32", self.value(f"load i32, ptr {length}")

        if kind == "pop":
            return self.pop(node[1], scope)

        if kind == "!":
            value_type, value = self.expression(node[1], scope)
            self.check(value_type, "bool", "!")
            return "bool", self.value(f"xor i1 {value}, true")
        
        if kind in ("&&", "||"):
            return self.logic(kind, node[1], node[2], scope)

        hint = wanted if kind in FLOAT_OPERATIONS else None

        if is_literal(node[1]) and not is_literal(node[2]):
            right_type, right = self.expression(node[2], scope, hint)
            left_type, left = self.expression(node[1], scope, right_type)
        else:
            left_type, left = self.expression(node[1], scope, hint)

# se a destra c'è una chiamata, potrebbe cambiare o liberare il testo a sinistra:
# ne teniamo una copia
#
# ------ en
#
# if there is a call on the right, it could change or free the text on the left:
# we keep a copy of it
            if left_type == "str" and left not in self.heap and has_call(node[2]):
                left = self.copy_text(left)

            right_type, right = self.expression(node[2], scope, left_type)

        if "str" in (left_type, right_type):
            return self.string_operation(kind, (left_type, left), (right_type, right))

        if left_type in FLOATS:
            self.check(right_type, left_type, kind)
            operands = f"{TYPES[left_type]} {left}, {right}"

            if kind in COMPARISONS:
                return "bool", self.value(f"fcmp {COMPARISONS[kind]} {operands}")
            return left_type, self.value(f"{FLOAT_OPERATIONS[kind]} {operands}")
        
        if kind in ("==", "!="):
            self.check(right_type, left_type, kind)
            operation = "eq" if kind == "==" else "ne"
            return "bool", self.value(f"icmp {operation} {TYPES[left_type]} {left}, {right}")
        
        if left_type not in INTS:
            raise CompileError(t("need_number", operator=kind, found=left_type))
        
        self.check(right_type, left_type, kind)
        signed = left_type[0] == "i"
        prefix = "s" if signed else "u"
        llvm = TYPES[left_type]

        if kind in ("<", ">", "<=", ">="):
            names = {"<": "lt", ">": "gt", "<=": "le", ">=": "ge"}
            operation = prefix + names[kind]
            return "bool", self.value(f"icmp {operation} {llvm} {left}, {right}")
        
        if kind in ("/", "%"):
            bad = self.value(f"icmp eq {llvm} {right}, 0")
            if signed:
                smallest = -(2 ** (INTS[left_type] - 1))
                minimum = self.value(f"icmp eq {llvm} {left}, {smallest}")
                minus = self.value(f"icmp eq {llvm} {right}, -1")
                too_big = self.value(f"and i1 {minimum}, {minus}")
                bad = self.value(f"or i1 {bad}, {too_big}")
            self.panic_if(bad, "division")
            operation = prefix + ("div" if kind == "/" else "rem")
            return left_type, self.value(f"{operation} {llvm} {left}, {right}")
        return left_type, self.arithmetic(kind, left_type, left, right)

    def declare_array(self, node, scope):
# riserva lo spazio per tutti gli elementi e tiene il conto
# di quanti sono usati
#
# ------ en
#
# reserves room for every element and keeps count
# of how many are in use
        _, mode, element, size, name, values = node

        if name in scope:
            raise CompileError(t("name_used", name=name))

        if element.startswith("str:"):
            raise CompileError(t("string_array"))

        if values is None:
            if mode == "locked":
                raise CompileError(t("locked_without_value", name=name))
            values = []

        item_bytes = 1 if element == "bool" else int(element[1:]) // 8

        if not 1 <= size <= MAX_ARRAY_BYTES // item_bytes:
            raise CompileError(t("bad_size", size=size, limit=MAX_ARRAY_BYTES // item_bytes))

        if len(values) > size:
            raise CompileError(t("too_many", count=len(values), size=size))

        results = []

        for expr in values:
            value_type, value = self.expression(expr, scope, element)
            self.check(value_type, element, f"'{name}'")
            results.append(value)

        pointer = "%" + self.new("v")
        length = "%" + self.new("n")
        self.allocas.append(f"  {pointer} = alloca [{size} x {TYPES[element]}]")
        self.allocas.append(f"  {length} = alloca i32")

        for position_in_array, value in enumerate(results):
            slot = self.slot(element, pointer, size, position_in_array)
            self.emit(f"store {TYPES[element]} {value}, ptr {slot}")

        self.emit(f"store i32 {len(results)}, ptr {length}")

        self.arrays[pointer] = (size, length)
        scope[name] = (f"{element}[{size}]", mode, pointer)

    def array(self, scope, name):
        var_type, mode, pointer = self.lookup(scope, name)

        if "[" not in var_type:
            raise CompileError(t("not_array", name=name))

        size, length = self.arrays[pointer]
        return var_type.split("[")[0], mode, pointer, size, length

    def open_array(self, scope, name):
        element, mode, pointer, size, length = self.array(scope, name)

        if mode == "locked":
            raise CompileError(t("is_locked", name=name))
        return element, pointer, size, length

    def slot(self, element, pointer, size, index):
        return self.value(f"getelementptr [{size} x {TYPES[element]}], "
                          f"ptr {pointer}, i32 0, i32 {index}")

    def index_value(self, node, scope):
        source, value = self.expression(node, scope)

        if source not in INTS:
            raise CompileError(t("need_number", operator="[]", found=source))

        if INTS[source] < 128:
            extend = "sext" if source[0] == "i" else "zext"
            value = self.value(f"{extend} {TYPES[source]} {value} to i128")
        return value

    def checked_slot(self, element, pointer, size, length, index):
# ferma il programma se l'indice è fuori dai limiti
#
# ------ en
#
# stops the program if the index is out of bounds
        used = self.value(f"load i32, ptr {length}")
        wide = self.value(f"zext i32 {used} to i128")
        self.panic_if(self.value(f"icmp uge i128 {index}, {wide}"), "index")

        small = self.value(f"trunc i128 {index} to i32")
        return self.slot(element, pointer, size, small)

    def load_element(self, element, pointer, size, length, index):
        slot = self.checked_slot(element, pointer, size, length, index)
        return self.value(f"load {TYPES[element]}, ptr {slot}")

    def set_element(self, node, scope):
        _, name, index_node, operator, value_node = node
        element, pointer, size, length = self.open_array(scope, name)
        index = self.index_value(index_node, scope)

        if operator != "=":
            current = Node(("element", name, index))
            value_node = Node((operator[0], current, value_node))

        value_type, value = self.expression(value_node, scope, element)
        self.check(value_type, element, f"'{name}'")

        slot = self.checked_slot(element, pointer, size, length, index)
        self.emit(f"store {TYPES[element]} {value}, ptr {slot}")

    def push(self, node, scope):
        _, name, expr = node
        element, pointer, size, length = self.open_array(scope, name)

        value_type, value = self.expression(expr, scope, element)
        self.check(value_type, element, f"'{name}'")

        used = self.value(f"load i32, ptr {length}")
        self.panic_if(self.value(f"icmp sge i32 {used}, {size}"), "full")

        slot = self.slot(element, pointer, size, used)
        self.emit(f"store {TYPES[element]} {value}, ptr {slot}")
        self.emit(f"store i32 {self.value(f'add i32 {used}, 1')}, ptr {length}")

    def pop(self, name, scope):
        element, pointer, size, length = self.open_array(scope, name)

        used = self.value(f"load i32, ptr {length}")
        self.panic_if(self.value(f"icmp eq i32 {used}, 0"), "empty")

        last = self.value(f"sub i32 {used}, 1")
        self.emit(f"store i32 {last}, ptr {length}")

        slot = self.slot(element, pointer, size, last)
        return element, self.value(f"load {TYPES[element]}, ptr {slot}")

    def convert(self, target, node, scope):
# converte un numero in un altro tipo; se il valore non ci sta,
# il programma si ferma
#
# ------ en
#
# converts a number to another type; if the value does not fit,
# the program stops
        wanted = None

        if is_literal(node) and target in INTS:
            wanted = target

        source, value = self.expression(node, scope, wanted)

        if source == "bool":
            raise CompileError(t("bad_conversion", found=source, wanted=target))

        if source == target:
            return target, value

        if source in FLOATS and target in FLOATS:
            operation = "fpext" if int(target[1:]) > int(source[1:]) else "fptrunc"
            return target, self.value(
                f"{operation} {TYPES[source]} {value} to {TYPES[target]}")

        if source in INTS and target in FLOATS:
            operation = "sitofp" if source[0] == "i" else "uitofp"
            return target, self.value(
                f"{operation} {TYPES[source]} {value} to {TYPES[target]}")

        if source in FLOATS:
            return target, self.float_to_integer(source, target, value)

        return target, self.integer_to_integer(source, target, value)

    def float_to_integer(self, source, target, value):
        if source != "f64":
            value = self.value(f"fpext {TYPES[source]} {value} to double")

        low, high = integer_limits(target)
        whole = self.value(f"call double @llvm.trunc.f64(double {value})")
        above = self.value(f"fcmp oge double {whole}, {float_constant(float(low), 'f64')}")
        below = self.value(f"fcmp olt double {whole}, {float_constant(float(high + 1), 'f64')}")
        inside = self.value(f"and i1 {above}, {below}")
        self.panic_if(self.value(f"xor i1 {inside}, true"), "conversion")

        operation = "fptosi" if target[0] == "i" else "fptoui"
        return self.value(f"{operation} double {whole} to {TYPES[target]}")

    def integer_to_integer(self, source, target, value):
        source_low, source_high = integer_limits(source)
        low, high = integer_limits(target)
        llvm = TYPES[source]
        prefix = "s" if source[0] == "i" else "u"

        if source_low < low:
            bad = self.value(f"icmp slt {llvm} {value}, {low}")
            self.panic_if(bad, "conversion")

        if source_high > high:
            bad = self.value(f"icmp {prefix}gt {llvm} {value}, {high}")
            self.panic_if(bad, "conversion")

        if INTS[source] == INTS[target]:
            return value

        if INTS[source] > INTS[target]:
            operation = "trunc"
        else:
            operation = "sext" if source[0] == "i" else "zext"

        return self.value(f"{operation} {llvm} {value} to {TYPES[target]}")

    def arithmetic(self, kind, var_type, left, right):
# esegue le operazioni intere controllando gli overflow
# 
# ------ en
#
# performs integer operations while checking for overflow
        llvm = TYPES[var_type]
        sign = "s" if var_type[0] == "i" else "u"
        pair = self.value(f"call {{{llvm}, i1}} @llvm.{sign}{ARITHMETIC[kind]}"
                          f".with.overflow.{llvm}({llvm} {left}, {llvm} {right})")
        self.panic_if(self.value(f"extractvalue {{{llvm}, i1}} {pair}, 1"), "overflow")

        return self.value(f"extractvalue {{{llvm}, i1}} {pair}, 0")

    def logic(self, kind, first, second, scope):
# implementa && e || con la valutazione corta-circuitof
# 
# ------ en
# implements && and || with short-circuit evaluation
        pointer = "%" + self.new("v")
        self.allocas.append(f"  {pointer} = alloca i1")
        left_type, left = self.expression(first, scope)

        self.check(left_type, "bool", kind)
        self.emit(f"store i1 {left}, ptr {pointer}")

        other, end = self.new("right"), self.new("end")
        targets = (other, end) if kind == "&&" else (end, other)

        self.emit(f"br i1 {left}, label %{targets[0]}, label %{targets[1]}")
        self.label(other)

        right_type, right = self.expression(second, scope)

        self.check(right_type, "bool", kind)
        self.emit(f"store i1 {right}, ptr {pointer}")
        self.emit(f"br label %{end}")
        self.label(end)

        return "bool", self.value(f"load i1, ptr {pointer}")

    def call(self, name, arguments, scope):

        if name not in self.functions:
            raise CompileError(t("bad_call", name=name))
        
        return_type, wanted = self.functions[name]

        if len(arguments) != len(wanted):
            raise CompileError(t("argument_count", name=name, count=len(wanted)))
        
        self.check_borrows(arguments, wanted, scope)
        values, lent = [], []

        for argument, wanted_type in zip(arguments, wanted):
            if wanted_type.startswith("&"):
                pointer = self.borrow(argument, wanted_type, name, scope)
                lent.append((pointer, argument[2]))
                values.append(f"ptr {pointer}")
                continue

            if argument[0] == "borrow":
                raise CompileError(t("unwanted_borrow", name=name, variable=argument[2]))

            if wanted_type == "str:0":
                values.append(f"ptr {self.owned_value(argument, scope, name)}")
                continue

            value_type, value = self.expression(argument, scope, wanted_type)
            self.check(value_type, wanted_type, t("argument_of", name=name))
            values.append(f"{TYPES[value_type]} {value}")

# un testo prestato non può essere spostato da un altro argomento della stessa chiamata
#
# ------ en
#
# a lent text cannot be moved by another argument of the same call
        for pointer, variable in lent:
            if pointer in self.moved:
                raise CompileError(t("borrow_conflict", name=variable))

        call = f"call {TYPES[return_type]} @rab_{name}({', '.join(values)})"

        return return_type, self.value(call)