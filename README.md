# Rab

[Italiano](#italiano) · [English](#english) — [Changelog](CHANGELOG.md)

## Italiano

Rab è un linguaggio di programmazione sperimentale, compilato in codice nativo tramite LLVM. Ha una sintassi vicina al C++ e punta a velocità e sicurezza. Il compilatore è scritto in Python.

> **Stato:** beta 0.6.0-beta.1. La sintassi può cambiare e non ci sono garanzie di sicurezza. Non usarlo per software importante.

### Requisiti

- [Python 3](https://www.python.org/downloads/)
- [LLVM](https://llvm.org/) 15 o successivo, con `clang` nel PATH (`winget install LLVM.LLVM`)
- Solo Windows: Visual Studio Build Tools con "Sviluppo di applicazioni desktop con C++"

### Installazione (Windows)

Aggiungi la cartella `bin` al PATH (cambia il percorso), poi riapri il terminale:

```powershell
$bin = "C:\path\to\rab\bin"
$p = [Environment]::GetEnvironmentVariable("Path", "User")
if ($p -notlike "*$bin*") {
    [Environment]::SetEnvironmentVariable("Path", "$p;$bin", "User")
}
```

Su Linux e macOS usa `python3 main.py` al posto di `rab`.

### Uso

| Comando | Cosa fa |
|---|---|
| `rab run file.rab` | compila ed esegue |
| `rab compile file.rab` | crea solo l'eseguibile |
| `rab run` / `rab compile` | usa `main.rab` della cartella corrente |

### Primo programma

```cpp
i32 sum(i32 a, i32 b) {
    return a + b;
};

i32 main() {
    open i32 total = 0;                 // modificabile
    locked i32 limit = 5;               // non modificabile

    for (open i32 i = 1; i < limit; i = i + 1) {
        total = sum(total, i);
    };

    if (total > 5 && total % 2 == 0) {
        print(total);                   // 10
    } else {
        print(0);
    };
    return 0;
};
```

### Il linguaggio

**Regole di base**

- Il programma parte da `i32 main()`, senza parametri.
- Ogni istruzione e ogni blocco finiscono con `;`.
- Il tipo si scrive prima del nome. I commenti iniziano con `//`.
- Le variabili sono `locked` di default; `open` le rende modificabili.
- I parametri delle funzioni sono `locked`.
- Ogni funzione restituisce un valore, con un `return` su tutti i percorsi.
- Un nome già in uso non si può ridichiarare, nemmeno in un blocco interno.

**Tipi**

| Tipo | Descrizione |
|---|---|
| `i8` `i16` `i32` `i64` `i128` | numeri interi |
| `u8` `u16` `u32` `u64` `u128` | numeri naturali (da zero in su) |
| `f16` `f32` `f64` | numeri decimali |
| `bool` | `true` o `false` |

I tipi non si mescolano. Un decimale si scrive con il punto (`2.0`).

**Array**

```cpp
open i32[6] numbers = [1, 2, 3, 4, 5];

numbers.push(6);
numbers[0] = 10;
print(length(numbers));   // 6
print(numbers.length());  // 6
print(numbers.pop());     // 6
```

Il numero tra quadre è la capacità massima. Il programma si ferma se l'indice è fuori dai limiti, se si fa `push` su un array pieno o `pop` su uno vuoto. Un array `locked` non si può modificare. Limite: 64 KB per array; non si possono ancora passare alle funzioni.

**Stringhe e input**

```cpp
include std::io;     // oppure: include [input] from std::io;
include std::str;

i32 main() {
    open std::str name;
    std::io::input <- name;
    print("Ciao " + name + "!");
    return 0;
};
```

`std::str[N]` contiene fino a N byte (massimo 4096). Con `+` si uniscono testi, numeri e `bool`; con `==` e `!=` si confrontano. Un input non valido o un testo troppo lungo fermano il programma. Una variabile `open` senza valore vale `0`, `false`, `""` o un array vuoto. Su Windows le lettere accentate scritte dall'utente possono non essere lette correttamente.

**Ownership**

Ogni `std::str` ha un solo proprietario. `b = a` sposta il testo, `a.clone()` ne fa una copia, e la memoria viene liberata quando il proprietario esce dal blocco. `std::str` è illimitata; `std::str[N]` resta a dimensione fissa e si copia.

```cpp
std::str a = "ciao";
std::str b = a;           // a passa il testo a b
print(a);                 // errore: a non lo possiede più
std::str c = b.clone();   // due testi separati
```

**Borrowing**

Una funzione può prendere un testo in prestito: `&std::str` lo legge soltanto, `&open std::str` può anche cambiarlo (la variabile deve essere `open`). Chi chiama scrive `&nome` oppure `&open nome`. Senza `&` il testo viene spostato nella funzione, come con `b = a`.

```cpp
i32 show(&std::str text) {            // prende in prestito, solo lettura
    print(text);
    return 0;
};

i32 add_mark(&open std::str text) {   // in prestito, può modificare
    text = text + "!";
    return 0;
};

i32 main() {
    open std::str name = "Rab";
    show(&name);
    add_mark(&open name);
    print(name);                      // Rab!  (è ancora tua)
    return 0;
};
```

Nella stessa chiamata una variabile può essere letta da più prestiti, ma se è prestata con `&open` (o spostata) non può comparire altre volte. Per ora si prestano solo le `std::str` senza dimensione, e le funzioni non possono ancora restituire stringhe.

**Operatori**, dalla priorità più bassa: `||`, poi `&&`, `== !=`, `< > <= >=`, `+ -`, `* / %`, infine `!` e `-` davanti a un valore.

**Istruzioni:** `if` / `else if` / `else`, `while`, `for (inizio; condizione; passo)`, `return`, `print(valore)`.

**Scorciatoie:** `x += y;`, `x -= y;`, `x++;`.

**Conversioni:** `f64(x)`, `i32(y)` e così via, solo tra numeri. Da decimale a intero si scartano i decimali. Se il valore non sta nel tipo intero, il programma si ferma.

**Sicurezza:** con i numeri interi, overflow e divisione per zero fermano il programma (codice di uscita 101). I decimali danno invece `inf` o `nan`.

### Configurazione

In cima a `config.yaml`:

```yaml
lang: en    # en, it oppure auto (segue il sistema)
```

La lingua vale per errori, messaggi e hover. Gli errori di `clang` restano in inglese. Sotto `hovers:` puoi modificare i testi di VS Code, per ogni lingua.

### VS Code

L'estensione colora i file `.rab` e mostra gli hover. Serve Node.js per crearla:

```
cd editor/vscode
npm install
npx @vscode/vsce package --allow-missing-repository --skip-license -o ../rab.vsix
code --install-extension ../rab.vsix --force
```

### Test

```
python -m unittest
```

### Struttura

```
rab/
├── main.py            punto di ingresso
├── config.yaml        lingua e hover
├── bin/rab.cmd        comando rab per Windows
├── src/
│   ├── rabc/          il compilatore
│   └── modules/std/   la libreria standard
│       ├── io/
│       └── str/
├── tests/
├── examples/
└── editor/vscode/     estensione VS Code
```

### Limiti attuali

- Mancano `struct` e moduli propri.
- La ricorsione troppo profonda non è controllata.

### Licenza

MIT License — vedi LICENSE.

---

## English

Rab is an experimental programming language, compiled to native code through LLVM. Its syntax is close to C++ and it aims for speed and safety. The compiler is written in Python.

> **Status:** beta 0.6.0-beta.1. The syntax may change and there are no safety guarantees. Do not use it for important software.

### Requirements

- [Python 3](https://www.python.org/downloads/)
- [LLVM](https://llvm.org/) 15 or later, with `clang` in PATH (`winget install LLVM.LLVM`)
- Windows only: Visual Studio Build Tools with "Desktop development with C++"

### Installation (Windows)

Add the `bin` folder to PATH (change the path), then reopen the terminal:

```powershell
$bin = "C:\path\to\rab\bin"
$p = [Environment]::GetEnvironmentVariable("Path", "User")
if ($p -notlike "*$bin*") {
    [Environment]::SetEnvironmentVariable("Path", "$p;$bin", "User")
}
```

On Linux and macOS use `python3 main.py` instead of `rab`.

### Usage

| Command | What it does |
|---|---|
| `rab run file.rab` | build and run |
| `rab compile file.rab` | only build the executable |
| `rab run` / `rab compile` | use `main.rab` in the current folder |

### First program

```cpp
i32 sum(i32 a, i32 b) {
    return a + b;
};

i32 main() {
    open i32 total = 0;                 // can be changed
    locked i32 limit = 5;               // cannot be changed

    for (open i32 i = 1; i < limit; i = i + 1) {
        total = sum(total, i);
    };

    if (total > 5 && total % 2 == 0) {
        print(total);                   // 10
    } else {
        print(0);
    };
    return 0;
};
```

### The language

**Basic rules**

- The program starts at `i32 main()`, which takes no parameters.
- Every statement and every block ends with `;`.
- The type comes before the name. Comments start with `//`.
- Variables are `locked` by default; `open` makes them changeable.
- Function parameters are `locked`.
- Every function returns a value, with a `return` on every path.
- A name in use cannot be declared again, not even in an inner block.

**Types**

| Type | Description |
|---|---|
| `i8` `i16` `i32` `i64` `i128` | integers |
| `u8` `u16` `u32` `u64` `u128` | natural numbers (from zero up) |
| `f16` `f32` `f64` | decimal numbers |
| `bool` | `true` or `false` |

Types do not mix. A decimal number needs a point (`2.0`).

**Arrays**

```cpp
open i32[6] numbers = [1, 2, 3, 4, 5];

numbers.push(6);
numbers[0] = 10;
print(length(numbers));   // 6
print(numbers.length());  // 6
print(numbers.pop());     // 6
```

The number in brackets is the maximum capacity. The program stops on an index out of bounds, on `push` to a full array or `pop` from an empty one. A `locked` array cannot be changed. Limit: 64 KB per array; arrays cannot be passed to functions yet.

**Strings and input**

```cpp
include std::io;     // or: include [input] from std::io;
include std::str;

i32 main() {
    open std::str name;
    std::io::input <- name;
    print("Hello " + name + "!");
    return 0;
};
```

`std::str[N]` holds up to N bytes (at most 4096). `+` joins text, numbers and `bool`; `==` and `!=` compare. Invalid input or text that is too long stops the program. An `open` variable without a value is `0`, `false`, `""` or an empty array. On Windows, accented letters typed by the user may not be read correctly.

**Ownership**

Every `std::str` has exactly one owner. `b = a` moves the text, `a.clone()` copies it, and the memory is freed when the owner leaves its block. `std::str` is unlimited; `std::str[N]` keeps a fixed size and is copied.

```cpp
std::str a = "hello";
std::str b = a;           // a gives its text to b
print(a);                 // error: a does not own it any more
std::str c = b.clone();   // two separate texts
```

**Borrowing**

A function can borrow a text: `&std::str` only reads it, `&open std::str` can also change it (the variable must be `open`). The caller writes `&name` or `&open name`. Without `&` the text is moved into the function, as with `b = a`.

```cpp
i32 show(&std::str text) {            // borrows, read only
    print(text);
    return 0;
};

i32 add_mark(&open std::str text) {   // borrows, can change it
    text = text + "!";
    return 0;
};

i32 main() {
    open std::str name = "Rab";
    show(&name);
    add_mark(&open name);
    print(name);                      // Rab!  (still yours)
    return 0;
};
```

In one call a variable can be read through several borrows, but if it is lent with `&open` (or moved) it cannot appear again. For now only `std::str` without a size can be borrowed, and functions cannot return strings yet.

**Operators**, from lowest precedence: `||`, then `&&`, `== !=`, `< > <= >=`, `+ -`, `* / %`, and finally `!` and `-` in front of a value.

**Statements:** `if` / `else if` / `else`, `while`, `for (start; condition; step)`, `return`, `print(value)`.

**Shortcuts:** `x += y;`, `x -= y;`, `x++;`.

**Conversions:** `f64(x)`, `i32(y)` and so on, between numbers only. Decimal to integer drops the decimals. If the value does not fit the integer type, the program stops.

**Safety:** with integers, overflow and division by zero stop the program (exit code 101). Decimal numbers give `inf` or `nan` instead.

### Configuration

At the top of `config.yaml`:

```yaml
lang: en    # en, it or auto (follow the system)
```

The language applies to errors, messages and hovers. `clang` errors stay in English. Under `hovers:` you can edit the VS Code texts for each language.

### VS Code

The extension highlights `.rab` files and shows hovers. You need Node.js to build it:

```
cd editor/vscode
npm install
npx @vscode/vsce package --allow-missing-repository --skip-license -o ../rab.vsix
code --install-extension ../rab.vsix --force
```

### Tests

```
python -m unittest
```

### Layout

```
rab/
├── main.py            entry point
├── config.yaml        language and hovers
├── bin/rab.cmd        the rab command for Windows
├── src/
│   ├── rabc/          the compiler
│   └── modules/std/   the standard library
│       ├── io/
│       └── str/
├── tests/
├── examples/
└── editor/vscode/     VS Code extension
```

### Current limitations

- No `struct` or user modules yet.
- Very deep recursion is not checked.

### License

MIT License — see LICENSE.