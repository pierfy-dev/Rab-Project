# Changelog

[Italiano](#italiano) · [English](#english)

## Italiano

### 0.6.0-beta.1 - 02/01/2027

#### Aggiunto

- Borrowing per `std::str`: `&std::str` (solo lettura) e `&open std::str` (modifica).
- Le stringhe si possono passare alle funzioni (senza `&` vengono spostate).

#### Corretto

- Una stringa spostata nella condizione di `while` o `for` ora dà errore di compilazione.

### 0.5.0-beta.1 - 01/01/2027

#### Aggiunto

- Ownership per `std::str`: spostamento, `clone()` e liberazione automatica della memoria.
- Errore di compilazione se si usa una stringa già spostata.

#### Cambiato

- `std::str` ora è illimitata (prima 255 byte).

### 0.4.0-beta.1 - 31/12/2026

#### Aggiunto

- Libreria standard con `include std::nome;` e `include [nome] from std::modulo;`.
- Stringhe `std::str` e `std::str[N]`, unione con `+` e confronto con `==` e `!=`.
- Input con `std::io::input <- variabile;`.
- Variabili `open` senza valore iniziale.
- Codice riorganizzato in `src/rabc` e `src/modules/std`.

### 0.3.0-beta.1 - 31/12/2026

#### Aggiunto

- Array a capacità fissa: `open i32[6] numbers = [1, 2, 3];`
- Lettura e modifica degli elementi: `numbers[0]`, `=`, `+=`, `-=`, `++`.
- Metodi `push` e `pop`.
- Lunghezza con `length(numbers)` oppure `numbers.length()`.
- Il programma si ferma se l'indice è fuori dai limiti, se l'array è pieno o se è vuoto.
- VS Code: colori, parentesi quadre automatiche e hover per le nuove funzioni.

#### Limiti

- Gli array non si possono passare alle funzioni.
- Ogni array può occupare al massimo 64 KB.

### 0.2.0-beta.1 - 31/12/2026

#### Aggiunto

- Riga e colonna negli errori su tipi e variabili.
- Conversioni tra numeri, per esempio `f64(x)` e `i32(y)`.
- Operatori `<=`, `>=`, `+=`, `-=`, `++`.
- VS Code: hover per i nuovi operatori.

### 0.1.0-beta.1 - 31/12/2026

Prima versione beta pubblica.

#### Linguaggio

- Funzioni, con `i32 main()` come punto di ingresso.
- Variabili `open` (modificabili) e `locked` (non modificabili, predefinite).
- Numeri interi (`i8`-`i128`), naturali (`u8`-`u128`), decimali (`f16`, `f32`, `f64`) e `bool`.
- `if`, `else if`, `else`, `while`, `for`, `return`, `print`.
- Operatori aritmetici, di confronto e logici.
- Controllo di overflow e divisione non valida sugli interi.

#### Strumenti

- Compilatore in Python che genera codice nativo tramite LLVM.
- Comandi `rab run` e `rab compile`.
- Messaggi in inglese e italiano, scelti con `lang` in `config.yaml`.
- Estensione VS Code con colori e hover personalizzabili.
- Test automatici.

---

## English

### 0.6.0-beta.1 - 2027-01-02

#### Added

- Borrowing for `std::str`: `&std::str` (read only) and `&open std::str` (can change).
- Strings can be passed to functions (without `&` they are moved).

#### Fixed

- A string moved inside a `while` or `for` condition is now a compile error.

### 0.5.0-beta.1 - 2027-01-01

#### Added

- Ownership for `std::str`: moves, `clone()` and automatic memory release.
- Compile error when a moved string is used.

#### Changed

- `std::str` is now unlimited (it was 255 bytes).

### 0.4.0-beta.1 - 2026-12-31

#### Added

- Standard library with `include std::name;` and `include [name] from std::module;`.
- `std::str` and `std::str[N]` strings, joining with `+` and comparing with `==` and `!=`.
- Input with `std::io::input <- variable;`.
- `open` variables without an initial value.
- Code reorganized into `src/rabc` and `src/modules/std`.

### 0.3.0-beta.1 - 2026-12-31

#### Added

- Fixed capacity arrays: `open i32[6] numbers = [1, 2, 3];`
- Reading and changing elements: `numbers[0]`, `=`, `+=`, `-=`, `++`.
- `push` and `pop` methods.
- Length with `length(numbers)` or `numbers.length()`.
- The program stops on an index out of bounds, a full array or an empty one.
- VS Code: highlighting, automatic square brackets and hovers for the new features.

#### Limitations

- Arrays cannot be passed to functions.
- Each array can take at most 64 KB.

### 0.2.0-beta.1 - 2026-12-31

#### Added

- Line and column in errors about types and variables.
- Conversions between numbers, for example `f64(x)` and `i32(y)`.
- `<=`, `>=`, `+=`, `-=`, `++` operators.
- VS Code: hovers for the new operators.

### 0.1.0-beta.1 - 2026-12-31

First public beta version.

#### Language

- Functions, with `i32 main()` as the entry point.
- `open` (changeable) and `locked` (unchangeable, the default) variables.
- Integers (`i8`-`i128`), natural numbers (`u8`-`u128`), decimals (`f16`, `f32`, `f64`) and `bool`.
- `if`, `else if`, `else`, `while`, `for`, `return`, `print`.
- Arithmetic, comparison and logical operators.
- Overflow and invalid division checks on integers.

#### Tools

- Compiler written in Python that produces native code through LLVM.
- `rab run` and `rab compile` commands.
- English and Italian messages, selected with `lang` in `config.yaml`.
- VS Code extension with highlighting and customizable hovers.
- Automatic tests.