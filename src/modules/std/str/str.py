# std::str: stringhe, unione con + e confronti.
#
# ------ en
#
# std::str: strings, joining with + and comparisons.

from rabc.common import (CompileError, FLOATS, INTS, MAX_ARRAY_BYTES, PRINT_INTEGER,
                         TYPES, string_constant, t)

TEXT_INTEGER = (PRINT_INTEGER
                .replace("@print_integer(i128 %value, i1 %negative)",
                         "@integer_text(i128 %value, i1 %negative, ptr %out)")
                .replace("call i32 @puts(ptr %text)",
                         "call ptr @strcpy(ptr %out, ptr %text)"))

CHARACTERS = r"""define internal i32 @characters(ptr %text) {
entry:
  br label %next
next:
  %here = phi ptr [ %text, %entry ], [ %after, %count ]
  %total = phi i32 [ 0, %entry ], [ %sum, %count ]
  %c = load i8, ptr %here
  %end = icmp eq i8 %c, 0
  br i1 %end, label %done, label %count
count:
  %top = and i8 %c, -64
  %starts = icmp ne i8 %top, -128
  %one = zext i1 %starts to i32
  %sum = add i32 %total, %one
  %after = getelementptr i8, ptr %here, i32 1
  br label %next
done:
  ret i32 %total
}"""


class StringModule:
    def literal(self, text):
        name = self.new("s")
        self.texts.append(string_constant(name, text))
        self.sizes["@" + name] = len(text.encode("utf-8"))
        return "@" + name

    def buffer(self, size):
        if size >= MAX_ARRAY_BYTES:
            raise CompileError(t("text_too_long"))

        pointer = "%" + self.new("b")
        self.allocas.append(f"  {pointer} = alloca [{size + 1} x i8]")
        self.sizes[pointer] = size
        return pointer

    def declare_string(self, node, scope):
        _, mode, var_type, name, expr = node

        if name in scope:
            raise CompileError(t("name_used", name=name))

        if expr is None:
            value = self.literal("")
        else:
            value_type, value = self.expression(expr, scope)
            self.check(value_type, "str", f"'{name}'")

        size = int(var_type[4:])
        pointer = self.buffer(size)
        self.copy_string(value, pointer, size)
        scope[name] = (var_type, mode, pointer)

    def copy_string(self, source, target, size):
        length = self.value(f"call i64 @strlen(ptr {source})")

        if self.sizes[source] > size:
            self.panic_if(self.value(f"icmp ugt i64 {length}, {size}"), "long")

        total = self.value(f"add i64 {length}, 1")
        self.value(f"call ptr @memmove(ptr {target}, ptr {source}, i64 {total})")

    def as_text(self, var_type, value):
# trasforma un numero o un bool in testo, per unirlo a una stringa
#
# ------ en
#
# turns a number or a bool into text, to join it to a string
        if var_type == "str":
            return value

        if var_type == "bool":
            pointer = self.value(f"select i1 {value}, ptr @word_true, ptr @word_false")
            self.sizes[pointer] = 5
            return pointer

        pointer = self.buffer(48)

        if var_type in FLOATS:
            if var_type != "f64":
                value = self.value(f"fpext {TYPES[var_type]} {value} to double")

            digits = FLOATS[var_type][2]
            self.value(f"call i32 (ptr, ptr, ...) @sprintf(ptr {pointer}, ptr "
                       f"{self.literal('%.*g')}, i32 {digits}, double {value})")
            return pointer

        signed = var_type[0] == "i"
        negative = "false"

        if INTS[var_type] < 128:
            extend = "sext" if signed else "zext"
            value = self.value(f"{extend} {TYPES[var_type]} {value} to i128")

        if signed:
            negative = self.value(f"icmp slt i128 {value}, 0")
            opposite = self.value(f"sub i128 0, {value}")
            value = self.value(f"select i1 {negative}, i128 {opposite}, i128 {value}")

        self.emit(f"call void @integer_text(i128 {value}, i1 {negative}, ptr {pointer})")
        return pointer

    def string_operation(self, kind, first, second):
        if kind == "+":
            parts = [self.as_text(*first), self.as_text(*second)]
            result = self.buffer(sum(self.sizes[part] for part in parts))
            self.emit(f"store i8 0, ptr {result}")

            for part in parts:
                self.value(f"call ptr @strcat(ptr {result}, ptr {part})")
            return "str", result

        if kind in ("==", "!="):
            self.check(second[0], first[0], kind)
            difference = self.value(f"call i32 @strcmp(ptr {first[1]}, ptr {second[1]})")
            operation = "eq" if kind == "==" else "ne"
            return "bool", self.value(f"icmp {operation} i32 {difference}, 0")

        raise CompileError(t("need_number", operator=kind, found="str"))
