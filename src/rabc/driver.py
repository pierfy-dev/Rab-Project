# driver.py serve ad avviare la compilazione, gestire msg di errori
# localizzandoli e riceve i cmds rab dall'utente.
#
# ------ en
#
# driver.py starts compilation, handles localized error messages,
# and receives rab commands from the user.


import platform
import shutil
import subprocess
import sys
from pathlib import Path

from .compiler import Compiler, CompileError
from .i18n import set_language, t
from .lexer import LexError
from .parser import parse, ParseError


def build(source_path):
    source = Path(source_path).resolve()
    set_language(source.parent)
# controlla che l'estensione sia .rab
#
# ------ en
#
# check if the file extension end with .rab
    if source.suffix != ".rab":
        raise CompileError(t("not_rab"))
    
    ir = Compiler().compile(parse(source.read_text(encoding="utf-8-sig")))
    ir_path = source.with_suffix(".ll")
    ir_path.write_text(ir, encoding="ascii")
# controlla piattaforma builda l'exe se è un win, senno fa un .out
#
# ------ en
#
# checks the platform and builds an .exe on Windows, otherwise an .out
    exe = source.with_suffix(".exe" if sys.platform == "win32" else ".out")
    clang = shutil.which("clang")

    if clang is None:
        raise CompileError(t("no_clang"))
    
    command = [clang, str(ir_path), "-O2", "-Wno-override-module", "-o", str(exe)]

    if sys.platform == "win32":
        command.append("-llegacy_stdio_definitions")

    if platform.machine().lower() in ("x86_64", "amd64"):
        command.append("-mf16c")

    found = subprocess.run([clang, "--rtlib=compiler-rt", "-print-libgcc-file-name"],
                           capture_output=True, text=True).stdout.strip()
    
    if Path(found).is_file():
        command.append(found)

    if subprocess.run(command).returncode != 0:
        raise CompileError(t("clang_failed"))
    return exe


def main():
# gestisce i cmds rab [compile|run] e le varie
# exceptions con i codici di uscita
#
# ------ en
#
# handles rab [compile|run] commands and various 
# exceptions with exit codes
    args = sys.argv[1:]
    named = len(args) == 2
    path = Path(args[1] if named else "main.rab")
    set_language(path.resolve().parent)

    if len(args) not in (1, 2) or args[0] not in ("compile", "run"):
        sys.exit(t("usage"))

    if not path.is_file():
        sys.exit(t("error", detail=t("no_file", path=path)))
    try:
        exe = build(path)
    except (OSError, UnicodeError, LexError, ParseError, CompileError) as error:
        sys.exit(t("error", detail=error))
    except RecursionError:
        sys.exit(t("error", detail=t("too_deep")))

    if args[0] == "compile":
        print(t("created", path=exe))
    else:
        sys.exit(subprocess.run([str(exe)]).returncode)


if __name__ == "__main__":
    main()
