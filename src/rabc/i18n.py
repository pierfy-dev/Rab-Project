# i18n.py gestisce le traduzioni e la lingua usata dai messaggi del proj.
# contiene tutte le traduzioni supportate e permette di individuarne una automaticamente.
#
# ------ en
#
# i18n.py manages translations and the language used for project messages.
# it contains all supported translations and allows them to be selected automatically.
#



import locale
import os
import re
import sys
from pathlib import Path

from modules.std.io.messages import MESSAGES as IO_MESSAGES
from modules.std.str.messages import MESSAGES as STR_MESSAGES

ROOT = Path(__file__).resolve().parents[2]
LANGUAGES = ("en", "it")
_current = "en"

MESSAGES = {
    "error": ("error: {detail}", "errore: {detail}"),
    "at": ("line {line}, column {column}", "riga {line}, colonna {column}"),
    "bad_character": ("{at}: invalid character or number: {character!r}",
                      "{at}: carattere o numero non valido: {character!r}"),
    "expected": ("{at}: expected {expected}, found '{found}'",
                 "{at}: mi aspettavo {expected}, ho trovato '{found}'"),
    "end_of_file": ("end of file", "fine del file"),
    "a_name": ("a name", "un nome"),
    "a_type": ("a type (for example i32, u8, f64 or bool)",
               "un tipo (per esempio i32, u8, f64 o bool)"),
    "or_call": ("'=' or '('", "'=' oppure '('"),
    "a_step": ("a step like 'i = i + 1', not a declaration",
               "un passo come 'i = i + 1', non una dichiarazione"),
    "a_value": ("a value", "un valore"),
    "too_deep": ("code is nested too deeply", "codice annidato troppo in profondità"),
    "float_too_big": ("decimal number too large for {type}",
                      "numero decimale troppo grande per {type}"),
    "out_of_range": ("number out of range for {type}: {number}",
                     "numero fuori dai limiti di {type}: {number}"),
    "bad_function_name": ("function name not available: '{name}'",
                          "nome di funzione non disponibile: '{name}'"),
    "no_main": ("an 'i32 main()' function with no parameters is required",
                "serve una funzione 'i32 main()' senza parametri"),
    "missing_return": ("'{name}': not every path has a 'return'",
                       "'{name}': non tutti i percorsi hanno un 'return'"),
    "repeated_parameter": ("'{name}': repeated parameter '{parameter}'",
                           "'{name}': parametro ripetuto '{parameter}'"),
    "undeclared": ("undeclared variable: '{name}'", "variabile non dichiarata: '{name}'"),
    "mismatch": ("{where}: expected {wanted}, found {found}",
                 "{where}: serve {wanted}, ho trovato {found}"),
    "name_used": ("name already used: '{name}'", "nome già usato: '{name}'"),
    "is_locked": ("'{name}' is locked: it cannot be changed",
                  "'{name}' è locked: non si può modificare"),
    "condition": ("condition", "condizione"),
    "argument_of": ("argument of '{name}'", "argomento di '{name}'"),
    "print_one": ("print takes exactly one value", "print vuole un solo valore"),
    "no_negation": ("cannot negate a {type}", "non si può cambiare segno a un {type}"),
    "need_number": ("{operator}: expected a number, found {found}",
                    "{operator}: serve un numero, ho trovato {found}"),
    "bad_call": ("function cannot be used here: '{name}'",
                 "funzione non utilizzabile qui: '{name}'"),
    "argument_count": ("'{name}' takes {count} arguments", "'{name}' vuole {count} argomenti"),
    "run_overflow": ("error: overflow", "errore: overflow"),
    "run_division": ("error: invalid division", "errore: divisione non valida"),
    "run_conversion": ("error: value does not fit the type",
                       "errore: il valore non sta nel tipo"),
    "needs_include": ("add 'include std::{module};' at the top of the file",
                      "aggiungi 'include std::{module};' in cima al file"),
    "not_in_module": ("'{name}' is not in std::{module}", "'{name}' non esiste in std::{module}"),
    "locked_without_value": ("'{name}' is locked and needs a value",
                             "'{name}' è locked e ha bisogno di un valore"),
    "run_index": ("error: index out of bounds", "errore: indice fuori dai limiti"),
    "run_full": ("error: the array is full", "errore: l'array è pieno"),
    "run_empty": ("error: the array is empty", "errore: l'array è vuoto"),
    "a_size": ("the array size (a number)", "la dimensione dell'array (un numero)"),
    "bad_size": ("array size {size} not allowed: it must be between 1 and {limit}",
                 "dimensione {size} non valida: deve essere tra 1 e {limit}"),
    "too_many": ("{count} values for an array of size {size}",
                 "{count} valori per un array di dimensione {size}"),
    "not_array": ("'{name}' is not an array", "'{name}' non è un array"),
    "array_as_value": ("'{name}' is an array: use an index or a method",
                       "'{name}' è un array: usa un indice o un metodo"),
    "bad_conversion": ("cannot convert {found} to {wanted}",
                       "non si può convertire {found} in {wanted}"),
    "not_rab": ("the file name must end with .rab", "il file deve finire con .rab"),
    "no_clang": ("clang not found: install LLVM and add it to PATH",
                 "clang non trovato: installa LLVM e aggiungilo al PATH"),
    "clang_failed": ("clang could not build the program",
                     "clang non è riuscito a creare il programma"),
    "no_file": ("file not found: {path}", "file non trovato: {path}"),
    "created": ("created: {path}", "creato: {path}"),
    "bad_lang": ("unknown lang '{lang}' in config.yaml, using English",
                 "lang '{lang}' sconosciuta in config.yaml, uso l'inglese"),
    "usage": ("""usage:
  rab compile [file.rab]   build the program
  rab run [file.rab]       build and run it
Without a file, main.rab in the current folder is used.""",
              """uso:
  rab compile [file.rab]   crea il programma
  rab run [file.rab]       compila ed esegue
Senza file usa main.rab nella cartella corrente."""),
}

MESSAGES.update(IO_MESSAGES)
MESSAGES.update(STR_MESSAGES)


def t(key, **values):
    text = MESSAGES[key][LANGUAGES.index(_current)]
    return text.format(**values) if values else text


def position(line, column):
    return t("at", line=line, column=column)


def system_language():
    if sys.platform == "win32":

        import ctypes
        primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF

        return "it" if primary == 0x10 else "en"
    
    name = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES")
            or os.environ.get("LANG") or locale.getlocale()[0] or "")
    
    return "it" if name.lower().startswith("it") else "en"


def configured_language(folder):
    folder = Path(folder).resolve()

    for candidate in (folder, *folder.parents, ROOT):
        try:
            text = (candidate / "config.yaml").read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            continue

        found = re.search(r"""^lang:[ \t]*["']?([A-Za-z]+)""", text, re.MULTILINE)

        if found:
            return found.group(1).lower()
    return "en"


def set_language(folder):
    global _current
    wanted = configured_language(folder)
    
    if wanted == "auto":
        wanted = system_language()

    _current = wanted if wanted in LANGUAGES else "en"

    if wanted not in LANGUAGES:
        print(t("bad_lang", lang=wanted), file=sys.stderr)
