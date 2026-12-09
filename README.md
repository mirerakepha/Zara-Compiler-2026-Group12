# Zara-Compiler-2026-Group12

A compiler for **Zara**, a small statically typed language, built for
**CCS 3207 Compiler Construction (2026)**, BSc Computer Science, Year 3.
Zara source files use the **`.zr`** extension.

> Current status: **Weeks 1-7 complete** (symbol table, lexer, recursive descent
> parser, SLR(1) parser, semantic analysis, syntax-directed translation, three-address code).
> Weeks 8-11 (optimization, OO code, machine code, error recovery) are in progress.

## Group members

| # | Name | Reg. No. | Responsibilities |
|---|------|----------|------------------|
| 1 | Kepha Mirera | C026-01-0822/2024 | README |
| 2 | Loren Deklerk | C026-01-0823/2024 |  |
| 3 | Andrew Biko | C026-01-2468/2024 |  |
| 4 | Stephen Ongoma | C026-01-2829/2024 |  |
| 5 | Lewis Ngacha | C026-01-0740/2024 |  |


## Requirements

- **Python 3.10 or newer** (check with `python --version`)
- Git, for cloning

## Installation

```bash
git clone https://github.com/mirerakepha/Zara-Compiler-2026-Group12.git
cd Zara-Compiler-2026-Group12
python --version
```

There is nothing to build or install. On Linux/macOS use `python3` if `python`
points to an older version.

## Usage

```bash
python zarac.py <file.zr> [options]
```

| Option      | Phase shown | What it prints |
|-------------|-------------|----------------|
| `--tokens`  | Week 2      | The token stream (kind, value, line, column) |
| `--ast`     | Week 3      | The syntax tree as an indented outline |
| `--symbols` | Weeks 1, 5  | The symbol table (name, type, kind, scope, line) |
| `--lr`      | Week 4      | SLR(1) conflicts and the shift/reduce trace (see note below) |
| `--tac`     | Weeks 6-7   | Three-address code (this is the default) |
| `--quads`   | Week 7      | Three-address code as a quadruple table |

With no option, the compiler runs every phase and prints the TAC.
The compiler stops at the first phase that reports errors:
lexical errors, then syntax errors, then semantic errors.

### Examples

```bash
python zarac.py samples/demo.zr # full pipeline -> TAC
python zarac.py samples/demo.zr --tokens # lexical analysis
python zarac.py samples/demo.zr --ast # recursive descent parser output
python zarac.py samples/demo.zr --symbols # symbol table
python zarac.py samples/lr_demo.zr --lr # bottom-up parser trace
python zarac.py samples/demo.zr --quads # TAC as quadruples

python zarac.py samples/errors_lex.zr  # lexical errors
python zarac.py samples/errors_syntax.zr # syntax error
python zarac.py samples/errors_semantic.zr  # semantic errors
```

Exit codes: `0` success, `1` the program has lexical/syntax/semantic errors,
`2` internal error (generated TAC failed its own verification).

> **Note on `--lr`:** the bottom-up parser covers the core of Zara (declarations,
> assignments, expressions, `if-else`, `do-while`, `for`, blocks). It does not
> cover functions, arrays or calls, so use `samples/lr_demo.zr` with it.
> The recursive descent parser is the one used by the rest of the compiler.

### Running the tests

```bash
python -m unittest discover tests -v
```

## Supported Zara features

**Data types:** `int`, `float`, `string`, `array`, `stack` (plus `void` for return types)

**Operators** (lowest to highest precedence):

| Operator | Meaning | Associativity |
|----------|---------|---------------|
| `=`      | assignment (statement, not an expression) | |
| `==`     | equality | left |
| `>`      | greater than | left |
| `-`      | subtraction | left |
| `*` `/`  | multiplication, division | left |
| `-x`     | unary minus | right |

Zara has no `+` operator, as specified. Comparisons produce `int` (1 or 0).
`int` converts to `float` implicitly. `float` to `int` is a semantic error.

**Control structures:** `if-else`, `do-while`, `for`

**Subprograms:** functions (`func`). Classes, objects and inheritance arrive in Week 9.

**Comments:** `// line` and `/* block */`

### Syntax reference

```
// variables
int x = 5;
float f = 2.5;
string s = "hello";

// arrays: fixed size, zero-based
array int a[10];
a[0] = 42;

// stacks and their built-in operations
stack int st;
push(st, 7);
int top  = peek(st);
int last = pop(st);
int none = empty(st);     // 1 if empty, else 0

// functions
func int fact(int n) {
    if (n > 1) { return n * fact(n - 1); } else { return 1; }
}

// loops
for (int i = 5; i > 0; i = i - 1) { x = x * 2; }
do { x = x - 1; } while (x > 0);
```

## Compiler architecture

```
 source (.zr)
      |
      v
 +-----------+   tokens    +-------------------+    AST    +-------------------+
 |  Lexer    | ----------> | Recursive descent | --------> | Semantic analyzer |
 | lexer.py  |             | parser.py         |           | semantic.py       |
 +-----------+             +-------------------+           +---------+---------+
      |                    (lr_parser.py: separate                    |  uses
      |                     SLR(1) demo parser)                       v
      |                                                     +-------------------+
      |                                                     |   Symbol table    |
      |                                                     | symbol_table.py   |
      |                                                     +-------------------+
      v                                                               |
 lexical errors                                                  checked AST
                                                                      v
                                          +--------------------------------------+
                                          | Syntax-directed translation (sdt.py) |
                                          | emits quadruples (tac.py)            |
                                          +--------------------------------------+
                                                                      |
                                                                      v
                                                          three-address code + verify()
```

## Project structure

```
Zara-Compiler-2026-Group12/
├── README.md
├── zarac.py              compiler driver (command line)
├── zara/
│   ├── __init__.py
│   ├── symbol_table.py   Week 1  scoped symbol table
│   ├── lexer.py          Week 2  regex-based lexical analyzer
│   ├── ast_nodes.py      Week 3  AST node definitions
│   ├── parser.py         Week 3  recursive descent parser
│   ├── lr_parser.py      Week 4  SLR(1) table generator + shift-reduce parser
│   ├── semantic.py       Week 5  type checking, scopes, function checks
│   ├── sdt.py            Weeks 6-7  syntax-directed translation to TAC
│   └── tac.py            Week 7  quadruples, printers, TAC verifier
├── samples/
│   ├── demo.zr             valid program (symbol table, TAC)
│   ├── lr_demo.zr          program for the bottom-up parser
│   ├── errors_lex.zr       lexical errors
│   ├── errors_syntax.zr    syntax error
│   └── errors_semantic.zr  semantic errors
└── tests/
    └── test_zara.py
```

## Weekly progress

| Week | Topic | Files | Status |
|------|-------|-------|--------|
| 1 | Symbol table | `symbol_table.py` | Done |
| 2 | Lexical analysis | `lexer.py` | Done |
| 3 | Top-down parsing | `parser.py`, `ast_nodes.py` | Done |
| 4 | Bottom-up parsing | `lr_parser.py` | Done |
| 5 | Semantic analysis | `semantic.py` | Done |
| 6 | Syntax-directed translation | `sdt.py` | Done |
| 7 | Intermediate representation (TAC) | `sdt.py`, `tac.py` | Done |
| 8 | Code optimization | |  |
| 9 | Object-oriented code | |  |
| 10 | Machine code generation | |  |
| 11 | Error handling and recovery | |  |

## Error reporting

| Phase | Example message |
|-------|-----------------|
| Lexical  | `Lexical error at line 1, col 11: illegal character '@'` |
| Syntax   | `Syntax error at line 1, col 9: unexpected ';' in expression` |
| Semantic | `Semantic error at line 4: operator '*' cannot be applied to string and int` |

Lexical and semantic errors are collected and reported together. Syntax analysis
currently stops at the first error (recovery is planned for Week 11).

## Known limitations

- `int` to `float` conversion is not yet explicit in the TAC (planned for the code generation week).
- The bottom-up parser covers a subset of Zara (no functions, arrays or calls).
- Syntax analysis stops at the first syntax error.

## Git workflow

- `main` is protected: all changes go through pull requests.
- One branch per task, named `week<N>-<feature>-<member>` (e.g. `week2-lexer-alice`).
- Every pull request is reviewed by at least one other member before merging.
- Weekly progress is recorded in the pull requests and commit history.
