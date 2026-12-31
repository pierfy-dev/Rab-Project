# compiler.py controlla l'albero sintattico di Rab e lo traduce in LLVM IR.
# Verifica tipi, variabili, funzioni e operazioni, gestendo anche gli errori.
#
# ------ en
#
# compiler.py checks Rab's syntax tree and translates it into LLVM IR.
# It validates types, variables, functions and operations, including errors.
#

import math
import struct

from .i18n import position, t
from .parser import Node

INTS = {f"{sign}{bits}": bits for sign in "iu" for bits in (8, 16, 32, 64, 128)}

FLOATS = {"f16": ("half", "e", 5),
          "f32": ("float", "f", 7), 
          "f64": ("double", "d", 15)}

TYPES = {"bool": "i1",
         **{name: f"i{bits}" for name, bits in INTS.items()},
         **{name: info[0] for name, info in FLOATS.items()}}
FLOAT_OPERATIONS = {"+": "fadd", 
                    "-": "fsub", 
                    "*": "fmul", 
                    "/": "fdiv", 
                    "%": "frem"}

COMPARISONS = {"==": "oeq", 
               "!=": "une", 
               "<": "olt", 
               ">": "ogt",
               "<=": "ole",
               ">=": "oge"}

ARITHMETIC = {"+": "add", 
              "-": "sub", 
              "*": "mul"}

PRINT_INTEGER = r"""define internal void @print_integer(i128 %value, i1 %negative) {
entry:
  %buffer = alloca [41 x i8]
  %last = getelementptr [41 x i8], ptr %buffer, i32 0, i32 40
  store i8 0, ptr %last
  br label %digits
digits:
  %n = phi i128 [ %value, %entry ], [ %rest, %digits ]
  %i = phi i32 [ 40, %entry ], [ %next, %digits ]
  %next = sub i32 %i, 1
  %digit = urem i128 %n, 10
  %rest = udiv i128 %n, 10
  %small = trunc i128 %digit to i8
  %char = add i8 %small, 48
  %here = getelementptr [41 x i8], ptr %buffer, i32 0, i32 %next
  store i8 %char, ptr %here
  %more = icmp ne i128 %rest, 0
  br i1 %more, label %digits, label %sign
sign:
  br i1 %negative, label %minus, label %done
minus:
  %before = sub i32 %next, 1
  %there = getelementptr [41 x i8], ptr %buffer, i32 0, i32 %before
  store i8 45, ptr %there
  br label %done
done:
  %start = phi i32 [ %next, %sign ], [ %before, %minus ]
  %text = getelementptr [41 x i8], ptr %buffer, i32 0, i32 %start
  call i32 @puts(ptr %text)
  ret void
}"""


class CompileError(Exception):
    located = False


def add_position(error, node):
# aggiunge riga e colonna all'errore, una volta sola
#
# ------ en
#
# adds line and column to the error, only once
    line = getattr(node, "line", None)

    if error.located or line is None:
        return error

    located = CompileError(f"{position(line, node.column)}: {error}")
    located.located = True
    return located


MAX_ARRAY_BYTES = 65536


def integer_limits(var_type):
    bits = INTS[var_type]

    if var_type[0] == "i":
        return -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
    return 0, 2 ** bits - 1


def string_constant(name, text):
    data = text.encode("utf-8") + b"\0"
    body = "".join(f"\\{byte:02X}" for byte in data)
    return f'@{name} = private constant [{len(data)} x i8] c"{body}"'


def is_literal(node):
    if node[0] in ("number", "float"):
        return True
    if node[0] == "neg":
        return is_literal(node[1])
    return node[0] in FLOAT_OPERATIONS and is_literal(node[1]) and is_literal(node[2])


def float_constant(value, var_type):
    code = FLOATS[var_type][1]

    try:
        value = struct.unpack(code, struct.pack(code, value))[0]
    except OverflowError:
        value = math.inf
    if math.isinf(value):
        raise CompileError(t("float_too_big", type=var_type))
    return "0x" + struct.pack(">d", value).hex().upper()


def always_returns(block):
    for node in block:
        if node[0] == "return":
            return True
        if node[0] == "if" and always_returns(node[2]) and always_returns(node[3]):
            return True
    return False


class Compiler:
    def __init__(self):
        self.functions = {}
        self.counter = 0
        self.arrays = {}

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
            'declare double @llvm.trunc.f64(double)',
        ]
        for bits in (8, 16, 32, 64, 128):
            for name in ARITHMETIC.values():
                for sign in "su":
                    out.append(f"declare {{i{bits}, i1}} "
                               f"@llvm.{sign}{name}.with.overflow.i{bits}(i{bits}, i{bits})")
        out.append(PRINT_INTEGER)

        for function in functions:
            try:
                out.extend(self.function(function))
            except CompileError as error:
                raise add_position(error, function)

        out += ["define i32 @main() {",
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
        scope, arguments = {}, []

        for var_type, param in params:
            if param in scope:
                raise CompileError(t("repeated_parameter", name=name, parameter=param))
            
            argument = "%" + self.new("a")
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
            
            value_type, value = self.expression(expr, scope, var_type)
            self.check(value_type, var_type, f"'{name}'")
            self.variable(scope, name, var_type, mode, value)

        elif kind == "assign":
            var_type, mode, pointer = self.lookup(scope, node[1])

            if "[" in var_type:
                raise CompileError(t("array_as_value", name=node[1]))

            if mode == "locked":
                raise CompileError(t("is_locked", name=node[1]))
            
            value_type, value = self.expression(node[2], scope, var_type)
            self.check(value_type, var_type, f"'{node[1]}'")
            self.emit(f"store {TYPES[var_type]} {value}, ptr {pointer}")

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
            self.emit(f"ret {TYPES[value_type]} {value}")
            self.label(self.new("after"))

        elif kind == "call" and node[1] == "print":
            self.print_value(node[2], scope)

        elif kind == "call":
            self.expression(node, scope)

        elif kind == "if":
            then, other, end = self.new("then"), self.new("else"), self.new("end")
            self.branch(node[1], scope, then, other)

            for label, inner in ((then, node[2]), (other, node[3])):
                self.label(label)
                self.statements(inner, scope)
                self.emit(f"br label %{end}")
            self.label(end)

        elif kind == "while":
            test, loop, end = self.new("test"), self.new("loop"), self.new("end")
            self.emit(f"br label %{test}")
            self.label(test)
            self.branch(node[1], scope, loop, end)
            self.label(loop)
            self.statements(node[2], scope)
            self.emit(f"br label %{test}")
            self.label(end)

        elif kind == "for":
            _, start, condition, step, inner = node
            local = dict(scope)
            self.statement(start, local)
            test, loop, end = self.new("test"), self.new("loop"), self.new("end")
            self.emit(f"br label %{test}")
            self.label(test)
            self.branch(condition, local, loop, end)
            self.label(loop)
            self.statements(inner, local)
            self.statement(step, local)
            self.emit(f"br label %{test}")
            self.label(end)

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

        if value_type in INTS:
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
            right_type, right = self.expression(node[2], scope, left_type)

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
        
        values = []

        for argument, wanted_type in zip(arguments, wanted):
            value_type, value = self.expression(argument, scope, wanted_type)
            self.check(value_type, wanted_type, t("argument_of", name=name))
            values.append(f"{TYPES[value_type]} {value}")

        call = f"call {TYPES[return_type]} @rab_{name}({', '.join(values)})"

        return return_type, self.value(call)