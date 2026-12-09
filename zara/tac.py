import re
from dataclasses import dataclass

BINOPS = {"*", "/", "-", ">", "=="}
TEMP = re.compile(r"\$t\d+")


@dataclass
class Instr:
    """A quadruple: (op, a, b, r)."""
    op: str
    a: object = None
    b: object = None
    r: object = None

    def __str__(self):
        o, a, b, r = self.op, self.a, self.b, self.r
        if o in BINOPS:            return f"{r} = {a} {o} {b}"
        if o == "uminus":          return f"{r} = -{a}"
        if o == "=":               return f"{r} = {a}"
        if o == "aload":           return f"{r} = {a}[{b}]"
        if o == "astore":          return f"{r}[{a}] = {b}"
        if o == "label":           return f"{r}:"
        if o == "goto":            return f"goto {r}"
        if o == "iffalse":         return f"ifFalse {a} goto {r}"
        if o == "iftrue":          return f"if {a} goto {r}"
        if o == "param":           return f"param {a}"
        if o == "call":            return f"{r} = call {a}, {b}" if r else f"call {a}, {b}"
        if o == "ret":             return "return" + (f" {a}" if a is not None else "")
        if o == "func":            return f"func {r}({b}):"
        if o == "endfunc":         return "endfunc"
        if o == "array":           return f"array {r}[{a}]"
        if o == "stack":           return f"stack {r}"
        if o == "push":            return f"push {r}, {a}"
        if o in ("pop", "peek", "empty"):
            return f"{r} = {o} {a}"
        return f"?? {o}"


def format_tac(code):
    out = []
    for i in code:
        indent = "" if i.op in ("func", "endfunc") else "  " if i.op == "label" else "    "
        out.append(indent + str(i))
    return "\n".join(out)


def format_quads(code):
    dash = lambda x: "-" if x is None else str(x)
    rows = [f"{'#':<4}{'op':<9}{'arg1':<10}{'arg2':<10}result"]
    for n, i in enumerate(code):
        rows.append(f"{n:<4}{i.op:<9}{dash(i.a):<10}{dash(i.b):<10}{dash(i.r)}")
    return "\n".join(rows)


def verify(code):
    """Sanity-check generated TAC. Returns a list of problems (empty = OK)."""
    problems, labels = [], {}
    for n, i in enumerate(code):
        if i.op == "label":
            if i.r in labels:
                problems.append(f"#{n}: label {i.r} defined twice")
            labels[i.r] = n
    defined, depth, pending = set(), 0, 0
    for n, i in enumerate(code):
        if i.op in ("goto", "iffalse", "iftrue") and i.r not in labels:
            problems.append(f"#{n}: jump to undefined label {i.r}")
        for x in (i.a, i.b):
            if isinstance(x, str) and TEMP.fullmatch(x) and x not in defined:
                problems.append(f"#{n}: temporary {x} used before it is defined")
        if isinstance(i.r, str) and TEMP.fullmatch(i.r):
            defined.add(i.r)
        if i.op == "param":
            pending += 1
        elif i.op == "call":
            if pending != i.b:
                problems.append(f"#{n}: call {i.a} declares {i.b} args but {pending} 'param' lines precede it")
            pending = 0
        elif i.op == "func":
            depth += 1
        elif i.op == "endfunc":
            depth -= 1
    if depth != 0:
        problems.append("unbalanced func/endfunc")
    return problems
