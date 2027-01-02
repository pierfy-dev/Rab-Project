# Requisiti - Rab

## Requisiti minimi

### Software

- Windows 10/11, Linux o macOS.
- Python 3.8 o versione successiva.
- LLVM/Clang disponibile nel `PATH`.
- Visual Studio Build Tools su Windows, con supporto C/C++.
- Node.js e npm per sviluppare o pacchettizzare l'estensione VS Code.

### Python

Il progetto non usa ancora librerie esterne da installare tramite pip.
`config.yaml` viene letto con il modulo standard di Python.

### Comandi essenziali

```powershell
rab run examples/main.rab
rab compile examples/main.rab
python main.py run examples/main.rab
python -m unittest
```

## Estensione VS Code

L'estensione si trova nella cartella `editor/vscode`.

Dipendenza JavaScript:

- `js-yaml` versione `^4.1.0`

Installazione delle dipendenze:

```powershell
cd editor/vscode
npm install
```

## Struttura richiesta

- `main.py`: punto di ingresso da Python.
- `bin/rab.cmd`: launcher di Windows.
- `src/rabc/lexer.py`: analisi lessicale.
- `src/rabc/parser.py`: analisi sintattica.
- `src/rabc/compiler.py`: generazione LLVM IR.
- `src/rabc/driver.py`: comandi compile/run e compilazione finale.
- `src/rabc/i18n.py`: messaggi in italiano e inglese.
- `examples/main.rab`: esempio principale del linguaggio.
- `tests/test_parser.py`: test del parser.
- `tests/test_compiler.py`: test del compilatore.
- `config.yaml`: lingua e configurazione degli hovers.

## Risorse attualmente supportate

- Tipi interi: `i8`, `i16`, `i32`, `i64`, `i128`.
- Tipi naturali: `u8`, `u16`, `u32`, `u64`, `u128`.
- Tipi decimali: `f16`, `f32`, `f64`.
- Tipo booleano: `bool`.
- Modificatori: `open`, `locked`.
- Funzioni con parametri e valore di ritorno.
- Istruzioni `if`, `else`, `while`, `for`, `return`.
- Operazioni aritmetiche, confronto e logica.
- Output tramite `print`.
- `std::str` e `std::io::input`.
- Ownership e borrowing per `std::str`.
- Array a capacità fissa con `push`, `pop` e `length` (`length(a)` oppure `a.length()`).
- Operatori `<=`, `>=`, `+=`, `-=`, `++`.
- Conversioni tra tipi numerici.
- Errori di compilazione con riga e colonna.
- Messaggi in italiano e inglese.

## Limitazioni conosciute

- Le funzioni non possono ancora restituire stringhe.
- Non sono presenti strutture dati definite dall'utente o puntatori.
- Gli array non si possono passare alle funzioni.
- Non sono presenti moduli o package.
- Non è presente una libreria standard estesa.
- Non è presente ancora un sistema di eccezioni.
- Non è presente un debugger integrato.
- Il controllo dei conflitti tra nomi e i semantici è ancora limitato.
- Linux e macOS non sono stati verificati completamente.
- Le estensioni e le API possono cambiare durante la fase beta.

# ------ en

# Requirements - Rab

## Minimum requirements

### Software

- Windows 10/11, Linux or macOS.
- Python 3.8 or later.
- LLVM/Clang available in `PATH`.
- Visual Studio Build Tools on Windows, with C/C++ support.
- Node.js and npm to develop or package the VS Code extension.

### Python

The project does not currently use any external packages that require pip.
`config.yaml` is read using Python's standard library.

### Essential commands

```powershell
rab run examples/main.rab
rab compile examples/main.rab
python main.py run examples/main.rab
python -m unittest
```

## VS Code extension

The extension is located in the `editor/vscode` folder.

JavaScript dependency:

- `js-yaml` version `^4.1.0`

Install its dependencies:

```powershell
cd editor/vscode
npm install
```

## Required structure

- `main.py`: Python entry point.
- `bin/rab.cmd`: Windows launcher.
- `src/rabc/lexer.py`: lexical analysis.
- `src/rabc/parser.py`: syntactic analysis.
- `src/rabc/compiler.py`: LLVM IR generation.
- `src/rabc/driver.py`: compile/run commands and final compilation.
- `src/rabc/i18n.py`: Italian and English messages.
- `examples/main.rab`: main language example.
- `tests/test_parser.py`: parser tests.
- `tests/test_compiler.py`: compiler tests.
- `config.yaml`: language and hover configuration.

## Currently supported features

- Signed integer types: `i8`, `i16`, `i32`, `i64`, `i128`.
- Unsigned integer types: `u8`, `u16`, `u32`, `u64`, `u128`.
- Decimal types: `f16`, `f32`, `f64`.
- Boolean type: `bool`.
- Modifiers: `open`, `locked`.
- Functions with parameters and return values.
- `if`, `else`, `while`, `for` and `return` statements.
- Arithmetic, comparison and logical operations.
- Output through `print`.
- `std::str` and `std::io::input`.
- Ownership and borrowing for `std::str`.
- Fixed capacity arrays with `push`, `pop` and `length` (`length(a)` or `a.length()`).
- `<=`, `>=`, `+=`, `-=`, `++` operators.
- Conversions between numeric types.
- Compile errors with line and column.
- Italian and English messages.

## Known limitations

- Functions cannot return strings yet.
- User-defined data structures and pointers are not supported.
- Arrays cannot be passed to functions.
- Modules and packages are not supported.
- There is no extensive standard library.
- There is no exception system.
- There is no integrated debugger.
- Name conflict and semantic checking are still limited.
- Linux and macOS have not been fully verified.
- Syntax and APIs may change during the beta.