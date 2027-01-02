# lexer.py trasforma il source rab in una lista ordinata di token
# riconosce parole chiave, numeri, nomi, simboli e reporta i char non validi.
#
# ------ en
#
# lexer.py transforms Rab source code into an ordered list of tokens.
# It recognizes keywords, numbers, names and symbols, and reports invalid characters.


import os
import re
import sys
from dataclasses import dataclass

from .i18n import position, set_language, t

KEYWORDS = {"open", "locked", "i8", "i16", "i32", "i64", "i128",
            "u8", "u16", "u32", "u64", "u128",
            "f16", "f32", "f64", "bool", "if", "else", "while",
            "return", "true", "false", "for"}

# separa spazi, commenti, numeri, nomi e simboli durante l'analisi
# 
# ------ en
#
# separates spaces, comments, numbers, names and symbols during analysis
TOKEN_RE = re.compile(r"""
    (?P<SKIP>[ \t\r]+|//[^\n]*)
  | (?P<NEWLINE>\n)
  | (?P<STRING>"(?:[^"\\\n\x00]|\\[nt"\\])*")
  | (?P<FLOAT>[0-9]+\.[0-9]+(?![A-Za-z0-9_.]))
  | (?P<NUMBER>[0-9]+(?![A-Za-z0-9_]))
  | (?P<NAME>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<SYMBOL>::|==|!=|<=|>=|\+\+|\+=|-=|&&|&|\|\||[-+*/%<>=!(){},;.\[\]])
""", re.VERBOSE)


@dataclass
class Token:
    kind: str # KEYWORD, NAME, NUMBER, STRING, SYMBOL, EOF
    text: str
    line: int
    column: int


class LexError(Exception):
    pass


def tokenize(source):
# scanna il source, crea i token e registra riga e colonna di ogni elemento
# 
# ------ en#
# scans the source, creates tokens and records the line and column of each element
    tokens = []

    pos, line, line_start = 0, 1, 0

    while pos < len(source):
        column = pos - line_start + 1
        match = TOKEN_RE.match(source, pos)

        if match is None:
            raise LexError(t("bad_character", at=position(line, column),
                             character=source[pos]))
        
        kind, text = match.lastgroup, match.group()
        pos = match.end()

        if kind == "NEWLINE":
            line, line_start = line + 1, pos
        elif kind != "SKIP":
            if kind == "NAME" and text in KEYWORDS:
                kind = "KEYWORD"
            tokens.append(Token(kind, text, line, column))

    tokens.append(Token("EOF", "", line, pos - line_start + 1))
    return tokens


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python -m rabc.lexer file.rab")

    set_language(os.path.dirname(os.path.abspath(sys.argv[1])))

    try:
        with open(sys.argv[1], encoding="utf-8-sig") as f:
            for token in tokenize(f.read()):
                print(f"{token.line}:{token.column}\t{token.kind}\t{token.text}")

    except (OSError, UnicodeError, LexError) as error:
        sys.exit(t("error", detail=error))


if __name__ == "__main__":
    main()