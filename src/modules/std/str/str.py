# std::str: stringhe, unione con + e confronti.
#
# ------ en
#
# std::str: strings, joining with + and comparisons.

import math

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


# copia un testo in memoria nuova
#
# ------ en
#
# copies a text into new memory
COPY_TEXT = r"""define internal ptr @copy_text(ptr %source) {
entry:
  %length = call i64 @strlen(ptr %source)
  %size = add i64 %length, 1
  %memory = call ptr @malloc(i64 %size)
  %failed = icmp eq ptr %memory, null
  br i1 %failed, label %bad, label %good
bad:
  call i32 @puts(ptr @memory)
  call void @exit(i32 101)
  unreachable
good:
  call ptr @memmove(ptr %memory, ptr %source, i64 %size)
  ret ptr %memory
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

    def copy_text(self, source):
        copy = self.value(f"call ptr @copy_text(ptr {source})")
        self.sizes[copy] = math.inf
        self.heap.add(copy)
        return copy

    def release(self, value):
# libera un testo temporaneo dopo che è stato usato
#
# ------ en
#
# frees a temporary text after it has been used
        if value in self.heap:
            self.heap.discard(value)
            self.emit(f"call void @free(ptr {value})")

    def text_of(self, name, scope):
        var_type, _, pointer = self.lookup(scope, name)

        if var_type != "str:0":
            self.sizes[pointer] = int(var_type[4:])
            return pointer

        if pointer in self.moved:
            raise CompileError(t("was_moved", name=name))

        text = self.value(f"load ptr, ptr {pointer}")
        self.sizes[text] = math.inf
        return text

    def owned_value(self, expr, scope, target):
# restituisce un testo che la variabile potrà possedere.
# b = a sposta il testo: a non lo possiede più
#
# ------ en
#
# returns a text the variable can own.
# b = a moves the text: a does not own it any more
        if expr is not None and expr[0] == "variable":
            var_type, _, source = self.lookup(scope, expr[1])

            if var_type == "str:0":
                if source in self.borrowed:
                    raise CompileError(t("move_borrowed", name=expr[1]))

                text = self.text_of(expr[1], scope)
                self.emit(f"store ptr null, ptr {source}")
                self.moved.add(source)
                return text

        if expr is None:
            value = self.literal("")
        else:
            value_type, value = self.expression(expr, scope)
            self.check(value_type, "str", f"'{target}'")

        if value not in self.heap:
            value = self.copy_text(value)

        self.heap.discard(value)
        return value

    def assign_string(self, node, scope):
        _, name, expr = node
        var_type, _, pointer = self.lookup(scope, name)

        if var_type != "str:0":
            value_type, value = self.expression(expr, scope)
            self.check(value_type, "str", f"'{name}'")
            self.copy_string(value, pointer, int(var_type[4:]))
            self.release(value)
            return

        if expr[0] == "variable" and self.lookup(scope, expr[1])[2] == pointer:
            self.text_of(name, scope)
            return

        value = self.owned_value(expr, scope, name)
        self.replace_text(pointer, value)

    def replace_text(self, pointer, value):
        old = self.value(f"load ptr, ptr {pointer}")
        self.emit(f"call void @free(ptr {old})")
        self.emit(f"store ptr {value}, ptr {pointer}")
        self.moved.discard(pointer)

    def free_strings(self, scope, outer):
        for name, (var_type, _, pointer) in scope.items():
            if name not in outer and var_type == "str:0" and pointer not in self.borrowed:
                text = self.value(f"load ptr, ptr {pointer}")
                self.emit(f"call void @free(ptr {text})")

    def check_loop_moves(self, scope, before):
        for name, (_, _, pointer) in scope.items():
            if pointer in self.moved and pointer not in before:
                raise CompileError(t("moved_in_loop", name=name))

    def string_parameter(self, scope, name, kind, argument):
# senza & la funzione diventa proprietaria del testo e lo libera.
# Con & riceve l'indirizzo della variabile di chi chiama, e non lo libera
#
# ------ en
#
# without & the function owns the text and frees it.
# With & it gets the address of the caller's variable, and does not free it
        if kind.startswith("&"):
            mode = "open" if kind.startswith("&open ") else "locked"
            self.borrowed.add(argument)
            scope[name] = ("str:0", mode, argument)
            return

        pointer = "%" + self.new("v")
        self.allocas.append(f"  {pointer} = alloca ptr")
        self.emit(f"store ptr {argument}, ptr {pointer}")
        scope[name] = ("str:0", "locked", pointer)

    def check_borrows(self, arguments, wanted, scope):
# nella stessa chiamata: tanti lettori insieme, oppure un solo che modifica.
# Non si può prestare e spostare lo stesso testo
#
# ------ en
#
# in the same call: many readers together, or one single writer.
# The same text cannot be both lent and moved
        used = {}

        for argument, wanted_type in zip(arguments, wanted):
            if argument[0] == "borrow":
                name, how = argument[2], "write" if argument[1] else "read"
            elif argument[0] == "variable" and wanted_type == "str:0":
                name, how = argument[1], "move"
            else:
                continue

            var_type, _, pointer = self.lookup(scope, name)

            if var_type != "str:0":
                continue

            if pointer in used and (how != "read" or used[pointer] != "read"):
                raise CompileError(t("borrow_conflict", name=name))
            used[pointer] = how

    def borrow(self, argument, wanted, function, scope):
# controlla il prestito e restituisce l'indirizzo della variabile prestata
#
# ------ en
#
# checks the borrow and returns the address of the lent variable
        mutable = wanted.startswith("&open ")

        if argument[0] != "borrow" or argument[1] != mutable:
            mark = "&open" if mutable else "&"
            raise CompileError(t("needs_borrow", name=function, mark=mark))

        name = argument[2]
        var_type, mode, pointer = self.lookup(scope, name)

        if var_type != "str:0":
            raise CompileError(t("only_str_params"))

        if mutable and mode != "open":
            raise CompileError(t("borrow_locked", name=name))

        if pointer in self.moved:
            raise CompileError(t("was_moved", name=name))
        return pointer

    def declare_string(self, node, scope):
        _, mode, var_type, name, expr = node

        if name in scope:
            raise CompileError(t("name_used", name=name))

        size = int(var_type[4:])

        if size == 0:
            value = self.owned_value(expr, scope, name)
            pointer = "%" + self.new("v")
            self.allocas.append(f"  {pointer} = alloca ptr")
            self.emit(f"store ptr {value}, ptr {pointer}")
        else:
            if expr is None:
                value = self.literal("")
            else:
                value_type, value = self.expression(expr, scope)
                self.check(value_type, "str", f"'{name}'")

            pointer = self.buffer(size)
            self.copy_string(value, pointer, size)
            self.release(value)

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

    def heap_buffer(self, parts):
        total = "1"

        for part in parts:
            length = self.value(f"call i64 @strlen(ptr {part})")
            total = self.value(f"add i64 {total}, {length}")

        memory = self.value(f"call ptr @malloc(i64 {total})")
        self.panic_if(self.value(f"icmp eq ptr {memory}, null"), "memory")
        self.sizes[memory] = math.inf
        self.heap.add(memory)
        return memory

    def string_operation(self, kind, first, second):
        if kind == "+":
            parts = [self.as_text(*first), self.as_text(*second)]
            size = sum(self.sizes[part] for part in parts)

            if size == math.inf:
                result = self.heap_buffer(parts)
            else:
                result = self.buffer(size)
            self.emit(f"store i8 0, ptr {result}")

            for part in parts:
                self.value(f"call ptr @strcat(ptr {result}, ptr {part})")

            for part in parts:
                self.release(part)
            return "str", result

        if kind in ("==", "!="):
            self.check(second[0], first[0], kind)
            difference = self.value(f"call i32 @strcmp(ptr {first[1]}, ptr {second[1]})")
            operation = "eq" if kind == "==" else "ne"
            self.release(first[1])
            self.release(second[1])
            return "bool", self.value(f"icmp {operation} i32 {difference}, 0")

        raise CompileError(t("need_number", operator=kind, found="str"))