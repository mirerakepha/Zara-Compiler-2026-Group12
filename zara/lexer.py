import re
from dataclasses import dataclass

KEYWORDS = {"func", "if", "else", "do", "while", "for", "return", "array", "stack"}
TYPES = {"int", "float", "string", "void"}

# Order matters: the first alternative that matches wins.
SPEC = [
    ("COMMENT",    r"//[^\n]*|/\*.*?\*/"),
    ("BADCOMMENT", r"/\*.*"),                 # /* with no closing */
    ("NEWLINE",    r"\n"),
    ("SKIP",       r"[ \t\r]+"),
    ("FLOAT",      r"\d+\.\d+"),
    ("INT",        r"\d+"),
    ("STRING",     r'"[^"\n]*"'),
    ("BADSTRING",  r'"[^\n]*'),              # opening quote, no closing quote
    ("ID",         r"[A-Za-z_]\w*"),
    ("OP",         r"==|=|\*|/|-|>"),
    ("DELIM",      r"[(){}\[\];,]"),
    ("MISMATCH",   r"."),                    # anything else = lexical error
]
MASTER = re.compile("|".join(f"(?P<{k}>{v})" for k, v in SPEC), re.DOTALL)


@dataclass
class Token:
    kind: str
    value: str
    line: int
    col: int

    def __str__(self):
        return f"{self.kind:<8} {self.value!r:<14} (line {self.line}, col {self.col})"


def tokenize(src):
    """Return (tokens, errors). Errors are collected, not raised, so one run reports them all."""
    tokens, errors = [], []
    line, line_start = 1, 0
    for m in MASTER.finditer(src):
        kind, text = m.lastgroup, m.group()
        col = m.start() - line_start + 1
        if kind == "NEWLINE":
            line += 1
            line_start = m.end()
        elif kind in ("COMMENT", "BADCOMMENT"):
            if kind == "BADCOMMENT":
                errors.append(f"Lexical error at line {line}, col {col}: unterminated comment")
            if "\n" in text:
                line += text.count("\n")
                line_start = m.start() + text.rfind("\n") + 1
        elif kind == "SKIP":
            pass
        elif kind == "BADSTRING":
            errors.append(f"Lexical error at line {line}, col {col}: unterminated string literal")
        elif kind == "MISMATCH":
            errors.append(f"Lexical error at line {line}, col {col}: illegal character {text!r}")
        else:
            if kind == "ID":
                kind = "KEYWORD" if text in KEYWORDS else "TYPE" if text in TYPES else "ID"
            tokens.append(Token(kind, text, line, col))
    tokens.append(Token("EOF", "", line, len(src) - line_start + 1))
    return tokens, errors
