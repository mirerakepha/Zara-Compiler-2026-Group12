from .ast_nodes import *
from .symbol_table import Symbol, SymbolTable

ERR = "<error>"          # type of a broken expression; stops cascading errors
NUMERIC = ("int", "float")
STACK_FUNCS = {"push": 2, "pop": 1, "peek": 1, "empty": 1}


def compatible(dst, src):
    return ERR in (dst, src) or dst == src or (dst == "float" and src == "int")


def elem(t):
    return t[t.index("<") + 1:-1]


def always_returns(s):
    if isinstance(s, Return):
        return True
    if isinstance(s, Block):
        return any(always_returns(x) for x in s.stmts)
    if isinstance(s, If):
        return s.other is not None and always_returns(s.then) and always_returns(s.other)
    if isinstance(s, DoWhile):
        return always_returns(s.body)
    return False


class SemanticAnalyzer:
    def __init__(self):
        self.symtab, self.errors, self.ret = SymbolTable(), [], None

    def error(self, msg, node):
        self.errors.append(f"Semantic error at line {node.line}: {msg}")

    def analyze(self, prog):
        for it in prog.items:                    # pass 1: declare functions (allows recursion/forward calls)
            if isinstance(it, FuncDecl):
                self.declare_func(it)
        for it in prog.items:                    # pass 2: check everything
            self.visit(it)
        return self.errors

    def visit(self, n):
        return getattr(self, "visit_" + type(n).__name__)(n)

    def declare_func(self, f):
        if f.name in STACK_FUNCS:
            self.error(f"'{f.name}' is a built-in and cannot be redefined", f)
            return
        sym = Symbol(f.name, f.ret, "func", f.line, params=[t for t, _ in f.params])
        if not self.symtab.add(sym):
            self.error(f"function '{f.name}' is already declared", f)

    def body(self, s):                           # loop/if bodies get their own scope
        if isinstance(s, Block):
            self.visit(s)
        else:
            self.symtab.enter_scope()
            self.visit(s)
            self.symtab.exit_scope()

    def cond(self, e, what):
        t = self.visit(e)
        if t not in ("int", ERR):
            self.error(f"{what} condition must be int, found {t}", e)

    # ---- declarations / statements ----
    def visit_FuncDecl(self, f):
        self.symtab.enter_scope()
        self.ret = f.ret
        for t, name in f.params:
            if not self.symtab.add(Symbol(name, t, "param", f.line)):
                self.error(f"duplicate parameter '{name}'", f)
        for s in f.body.stmts:                   # same scope as params: no shadowing them
            self.visit(s)
        if f.ret != "void" and not always_returns(f.body):
            self.error(f"function '{f.name}' may finish without returning a value", f)
        self.symtab.exit_scope()
        self.ret = None

    def visit_Block(self, b):
        self.symtab.enter_scope()
        for s in b.stmts:
            self.visit(s)
        self.symtab.exit_scope()

    def visit_VarDecl(self, d):
        if "void" in d.type:
            self.error("a variable cannot have type void", d)
        if d.size is not None and d.size <= 0:
            self.error(f"array '{d.name}' must have a positive size", d)
        if d.init is not None:                   # evaluate init BEFORE declaring (so int x = x; fails)
            t = self.visit(d.init)
            if not compatible(d.type, t):
                self.error(f"cannot initialise {d.type} '{d.name}' with {t}", d)
        if not self.symtab.add(Symbol(d.name, d.type, "var", d.line, size=d.size)):
            self.error(f"'{d.name}' is already declared in this scope", d)

    def visit_Assign(self, a):
        tt, vt = self.visit(a.target), self.visit(a.value)
        if not compatible(tt, vt):
            self.error(f"cannot assign {vt} to {tt}", a)

    def visit_If(self, n):
        self.cond(n.cond, "if")
        self.body(n.then)
        if n.other is not None:
            self.body(n.other)

    def visit_DoWhile(self, n):
        self.body(n.body)
        self.cond(n.cond, "do-while")

    def visit_For(self, n):
        self.symtab.enter_scope()
        self.visit(n.init)
        self.cond(n.cond, "for")
        self.visit(n.step)
        self.body(n.body)
        self.symtab.exit_scope()

    def visit_Return(self, n):
        if self.ret is None:
            self.error("'return' outside a function", n)
        elif n.value is None:
            if self.ret != "void":
                self.error(f"function must return a value of type {self.ret}", n)
        else:
            t = self.visit(n.value)
            if self.ret == "void":
                self.error("void function cannot return a value", n)
            elif not compatible(self.ret, t):
                self.error(f"cannot return {t} from a function declared {self.ret}", n)

    def visit_ExprStmt(self, n):
        self.visit(n.expr)

    # ---- expressions: each returns the expression's type ----
    def visit_Literal(self, n):
        return n.type

    def visit_Var(self, n):
        s = self.symtab.retrieve(n.name)
        if s is None:
            self.error(f"'{n.name}' is not declared", n)
            return ERR
        if s.kind == "func":
            self.error(f"'{n.name}' is a function, not a variable", n)
            return ERR
        return s.type

    def visit_Index(self, n):
        s = self.symtab.retrieve(n.name)
        it = self.visit(n.index)
        if s is None:
            self.error(f"'{n.name}' is not declared", n)
            return ERR
        if not s.type.startswith("array<"):
            self.error(f"'{n.name}' is not an array", n)
            return ERR
        if it not in ("int", ERR):
            self.error(f"array index must be int, found {it}", n)
        return elem(s.type)

    def visit_UnaryOp(self, n):
        t = self.visit(n.operand)
        if t in NUMERIC or t == ERR:
            return t
        self.error(f"unary '-' cannot be applied to {t}", n)
        return ERR

    def visit_BinOp(self, n):
        l, r = self.visit(n.left), self.visit(n.right)
        if ERR in (l, r):
            return ERR
        if n.op == "/" and isinstance(n.right, Literal) and n.right.value == 0:
            self.error("division by zero", n)
        if n.op in ("*", "/", "-"):
            if l in NUMERIC and r in NUMERIC:
                return "float" if "float" in (l, r) else "int"
        elif n.op == ">":
            if l in NUMERIC and r in NUMERIC:
                return "int"
        elif n.op == "==":
            if (l in NUMERIC and r in NUMERIC) or l == r == "string":
                return "int"
        self.error(f"operator '{n.op}' cannot be applied to {l} and {r}", n)
        return ERR

    def visit_Call(self, n):
        args = [self.visit(a) for a in n.args]
        if n.name in STACK_FUNCS:
            return self.stack_call(n, args)
        s = self.symtab.retrieve(n.name)
        if s is None:
            self.error(f"function '{n.name}' is not declared", n)
            return ERR
        if s.kind != "func":
            self.error(f"'{n.name}' is not a function", n)
            return ERR
        if len(args) != len(s.params):
            self.error(f"'{n.name}' expects {len(s.params)} argument(s) but got {len(args)}", n)
        else:
            for i, (p, a) in enumerate(zip(s.params, args), 1):
                if not compatible(p, a):
                    self.error(f"argument {i} of '{n.name}' expects {p} but got {a}", n)
        return s.type

    def stack_call(self, n, args):
        if len(args) != STACK_FUNCS[n.name]:
            self.error(f"'{n.name}' expects {STACK_FUNCS[n.name]} argument(s) but got {len(args)}", n)
            return ERR
        st = args[0]
        if st == ERR:
            return ERR
        if not st.startswith("stack<"):
            self.error(f"'{n.name}' needs a stack as its first argument, found {st}", n)
            return ERR
        t = elem(st)
        if n.name == "push":
            if not compatible(t, args[1]):
                self.error(f"cannot push {args[1]} onto a stack of {t}", n)
            return "void"
        return "int" if n.name == "empty" else t
