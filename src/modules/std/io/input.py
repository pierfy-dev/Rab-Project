# std::io::input: legge quello che scrive l'utente.
#
# ------ en
#
# std::io::input: reads what the user types.

from rabc.common import (CompileError, FLOATS, INTS, TYPES, float_constant,
                         integer_limits, t)

# legge una riga: restituisce la lunghezza, -1 se è troppo lunga o non valida
#
# ------ en
#
# reads a line: returns its length, -1 if it is too long or invalid
READ_LINE = r"""define internal i32 @read_line(ptr %buffer, i32 %max) {
entry:
  %flushed = call i32 @fflush(ptr null)
  br label %next
next:
  %length = phi i32 [ 0, %entry ], [ %length, %skip ], [ %longer, %store ]
  %c = call i32 @getchar()
  %eof = icmp eq i32 %c, -1
  br i1 %eof, label %at_end, label %check
at_end:
  %nothing = icmp eq i32 %length, 0
  br i1 %nothing, label %bad, label %done
check:
  %newline = icmp eq i32 %c, 10
  br i1 %newline, label %done, label %other
other:
  %return = icmp eq i32 %c, 13
  br i1 %return, label %skip, label %zero
skip:
  br label %next
zero:
  %nul = icmp eq i32 %c, 0
  br i1 %nul, label %bad, label %room
room:
  %full = icmp sge i32 %length, %max
  br i1 %full, label %bad, label %store
store:
  %here = getelementptr i8, ptr %buffer, i32 %length
  %byte = trunc i32 %c to i8
  store i8 %byte, ptr %here
  %longer = add i32 %length, 1
  br label %next
done:
  %end = getelementptr i8, ptr %buffer, i32 %length
  store i8 0, ptr %end
  ret i32 %length
bad:
  ret i32 -1
}"""

PARSE_INTEGER = r"""define internal i1 @parse_integer(ptr %text, ptr %magnitude, ptr %negative) {
entry:
  %first = load i8, ptr %text
  %minus = icmp eq i8 %first, 45
  store i1 %minus, ptr %negative
  %offset = zext i1 %minus to i64
  %start = getelementptr i8, ptr %text, i64 %offset
  %head = load i8, ptr %start
  %empty = icmp eq i8 %head, 0
  br i1 %empty, label %bad, label %digits
digits:
  %here = phi ptr [ %start, %entry ], [ %next, %accept ]
  %total = phi i128 [ 0, %entry ], [ %sum, %accept ]
  %c = load i8, ptr %here
  %end = icmp eq i8 %c, 0
  br i1 %end, label %done, label %check
check:
  %digit = sub i8 %c, 48
  %valid = icmp ult i8 %digit, 10
  br i1 %valid, label %add, label %bad
add:
  %times = call {i128, i1} @llvm.umul.with.overflow.i128(i128 %total, i128 10)
  %product = extractvalue {i128, i1} %times, 0
  %over1 = extractvalue {i128, i1} %times, 1
  %wide = zext i8 %digit to i128
  %plus = call {i128, i1} @llvm.uadd.with.overflow.i128(i128 %product, i128 %wide)
  %sum = extractvalue {i128, i1} %plus, 0
  %over2 = extractvalue {i128, i1} %plus, 1
  %over = or i1 %over1, %over2
  br i1 %over, label %bad, label %accept
accept:
  %next = getelementptr i8, ptr %here, i32 1
  br label %digits
done:
  store i128 %total, ptr %magnitude
  ret i1 true
bad:
  ret i1 false
}"""

FLOAT_MAXIMUM = {"f16": 65504.0, "f32": 3.4028234663852886e38, "f64": 1.7976931348623157e308}


# legge una riga lunga quanto serve; restituisce null se non è valida
#
# ------ en
#
# reads a line of any length; returns null if it is not valid
READ_TEXT = r"""define internal ptr @read_text() {
entry:
  %flushed = call i32 @fflush(ptr null)
  %first = call ptr @malloc(i64 64)
  %none = icmp eq ptr %first, null
  br i1 %none, label %nomemory, label %next
next:
  %buffer = phi ptr [ %first, %entry ], [ %buffer, %skip ], [ %current, %store ]
  %size = phi i64 [ 64, %entry ], [ %size, %skip ], [ %room, %store ]
  %length = phi i64 [ 0, %entry ], [ %length, %skip ], [ %longer, %store ]
  %c = call i32 @getchar()
  %eof = icmp eq i32 %c, -1
  br i1 %eof, label %at_end, label %check
at_end:
  %nothing = icmp eq i64 %length, 0
  br i1 %nothing, label %bad, label %done
check:
  %newline = icmp eq i32 %c, 10
  br i1 %newline, label %done, label %other
other:
  %return = icmp eq i32 %c, 13
  br i1 %return, label %skip, label %zero
skip:
  br label %next
zero:
  %nul = icmp eq i32 %c, 0
  br i1 %nul, label %bad, label %fits
fits:
  %needed = add i64 %length, 2
  %full = icmp ugt i64 %needed, %size
  br i1 %full, label %grow, label %store
grow:
  %double = mul i64 %size, 2
  %bigger = call ptr @realloc(ptr %buffer, i64 %double)
  %failed = icmp eq ptr %bigger, null
  br i1 %failed, label %nomemory, label %store
store:
  %current = phi ptr [ %buffer, %fits ], [ %bigger, %grow ]
  %room = phi i64 [ %size, %fits ], [ %double, %grow ]
  %here = getelementptr i8, ptr %current, i64 %length
  %byte = trunc i32 %c to i8
  store i8 %byte, ptr %here
  %longer = add i64 %length, 1
  br label %next
done:
  %end = getelementptr i8, ptr %buffer, i64 %length
  store i8 0, ptr %end
  ret ptr %buffer
bad:
  call void @free(ptr %buffer)
  ret ptr null
nomemory:
  call i32 @puts(ptr @memory)
  call void @exit(i32 101)
  unreachable
}"""


class InputModule:
    def read_input(self, name, scope):
        var_type, mode, pointer = self.lookup(scope, name)

        if "[" in var_type:
            raise CompileError(t("array_as_value", name=name))

        if mode == "locked":
            raise CompileError(t("is_locked", name=name))

        if var_type == "str:0":
            text = self.value("call ptr @read_text()")
            self.panic_if(self.value(f"icmp eq ptr {text}, null"), "input")
            self.replace_text(pointer, text)
            return

        is_string = var_type.startswith("str:")
        size = int(var_type[4:]) if is_string else 255
        line = self.buffer(size)
        length = self.value(f"call i32 @read_line(ptr {line}, i32 {size})")
        failed = self.value(f"icmp slt i32 {length}, 0")
        self.panic_if(failed, "long" if is_string else "input")

        if is_string:
            self.copy_string(line, pointer, size)
            return

        if var_type == "bool":
            yes = self.value(f"call i32 @strcmp(ptr {line}, ptr @word_true)")
            no = self.value(f"call i32 @strcmp(ptr {line}, ptr @word_false)")
            is_true = self.value(f"icmp eq i32 {yes}, 0")
            is_false = self.value(f"icmp eq i32 {no}, 0")
            known = self.value(f"or i1 {is_true}, {is_false}")
            self.panic_if(self.value(f"xor i1 {known}, true"), "input")
            value = is_true

        elif var_type in FLOATS:
            value = self.read_float(var_type, line, length)

        else:
            value = self.read_integer(var_type, line)

        self.emit(f"store {TYPES[var_type]} {value}, ptr {pointer}")

    def read_float(self, var_type, line, length):
        end = "%" + self.new("e")
        self.allocas.append(f"  {end} = alloca ptr")
        number = self.value(f"call double @strtod(ptr {line}, ptr {end})")

        reached = self.value(f"load ptr, ptr {end}")
        expected = self.value(f"getelementptr i8, ptr {line}, i32 {length}")
        complete = self.value(f"icmp eq ptr {reached}, {expected}")
        written = self.value(f"icmp sgt i32 {length}, 0")
        size = self.value(f"call double @llvm.fabs.f64(double {number})")
        limit = float_constant(FLOAT_MAXIMUM[var_type], "f64")
        fits = self.value(f"fcmp ole double {size}, {limit}")
        good = self.value(f"and i1 {complete}, {written}")
        good = self.value(f"and i1 {good}, {fits}")
        self.panic_if(self.value(f"xor i1 {good}, true"), "input")

        if var_type == "f64":
            return number
        return self.value(f"fptrunc double {number} to {TYPES[var_type]}")

    def read_integer(self, var_type, line):
        magnitude, negative = "%" + self.new("m"), "%" + self.new("g")
        self.allocas.append(f"  {magnitude} = alloca i128")
        self.allocas.append(f"  {negative} = alloca i1")

        parsed = self.value(f"call i1 @parse_integer(ptr {line}, ptr {magnitude}, ptr {negative})")
        self.panic_if(self.value(f"xor i1 {parsed}, true"), "input")

        number = self.value(f"load i128, ptr {magnitude}")
        minus = self.value(f"load i1, ptr {negative}")
        low, high = integer_limits(var_type)
        limit = self.value(f"select i1 {minus}, i128 {-low}, i128 {high}")
        self.panic_if(self.value(f"icmp ugt i128 {number}, {limit}"), "input")

        opposite = self.value(f"sub i128 0, {number}")
        number = self.value(f"select i1 {minus}, i128 {opposite}, i128 {number}")

        if INTS[var_type] == 128:
            return number
        return self.value(f"trunc i128 {number} to {TYPES[var_type]}")