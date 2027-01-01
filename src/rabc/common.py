# common.py contiene le definizioni usate dal compilatore e dai moduli.
#
# ------ en
#
# common.py holds the definitions shared by the compiler and the modules.

import math
import struct

from .i18n import position, t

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
