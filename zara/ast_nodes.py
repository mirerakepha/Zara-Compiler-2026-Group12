from dataclasses import field, make_dataclass, is_dataclass, fields


def _node(name, names):
    """Build a dataclass with the given fields plus a trailing `line`."""
    return make_dataclass(name, [*names.split(), ("line", int, field(default=0))])


Program  = _node("Program",  "items")
FuncDecl = _node("FuncDecl", "ret name params body")      # params: [(type, name)]
Block    = _node("Block",    "stmts")
VarDecl  = _node("VarDecl",  "type name init size")       # type e.g. "int", "array<int>"
Assign   = _node("Assign",   "target value")
If       = _node("If",       "cond then other")
DoWhile  = _node("DoWhile",  "body cond")
For      = _node("For",      "init cond step body")
Return   = _node("Return",   "value")
ExprStmt = _node("ExprStmt", "expr")
BinOp    = _node("BinOp",    "op left right")
UnaryOp  = _node("UnaryOp",  "op operand")
Literal  = _node("Literal",  "value type")
Var      = _node("Var",      "name")
Index    = _node("Index",    "name index")
Call     = _node("Call",     "name args")


def dump(node, depth=0):
    """Indented text view of the tree (for --ast)."""
    own = {f.name: getattr(node, f.name) for f in fields(node) if f.name != "line"}
    simple = {k: v for k, v in own.items()
              if not is_dataclass(v)
              and not (isinstance(v, list) and any(is_dataclass(i) for i in v))}
    out = ("  " * depth + type(node).__name__ + (f" {simple}" if simple else "")) + "\n"
    for v in own.values():
        for kid in (v if isinstance(v, list) else [v]):
            if is_dataclass(kid):
                out += dump(kid, depth + 1)
    return out
