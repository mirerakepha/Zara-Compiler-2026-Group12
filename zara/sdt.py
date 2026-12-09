from .ast_nodes import *
from .tac import Instr

STACK_OPS = {"push", "pop", "peek", "empty"}


class Translator:
    """Syntax-directed translation. Every expression method returns its synthesized
    attribute `place` (the name/temp/constant holding its value) and appends its
    `code` to self.code. Control statements create labels (the `next`/`true`/`false`
    attributes) and wrap the code of their children between them."""

    def __init__(self):
        self.code, self.ntemp, self.nlabel, self.rets = [], 0, 0, {}

    def temp(self):
        self.ntemp += 1
        return f"$t{self.ntemp}"

    def label(self):
        self.nlabel += 1
        return f"L{self.nlabel}"

    def emit(self, op, a=None, b=None, r=None):
        self.code.append(Instr(op, a, b, r))

    def mark(self, lab):
        self.emit("label", r=lab)

    def translate(self, prog):
        self.rets = {i.name: i.ret for i in prog.items if isinstance(i, FuncDecl)}
        for it in prog.items:
            if isinstance(it, FuncDecl):
                self.stmt(it)
        self.emit("func", None, "", "main")             # top-level statements form `main`
        for it in prog.items:
            if not isinstance(it, FuncDecl):
                self.stmt(it)
        self.emit("ret")
        self.emit("endfunc")
        return self.code

    def stmt(self, n):
        getattr(self, "s_" + type(n).__name__)(n)

    def expr(self, n):
        return getattr(self, "e_" + type(n).__name__)(n)

    def store(self, name, p):
        """name = p; if p is a fresh temp from the previous instruction, retarget it instead."""
        last = self.code[-1] if self.code else None
        if isinstance(p, str) and p.startswith("$t") and last is not None and last.r == p:
            last.r = name
        else:
            self.emit("=", p, None, name)

    # ---- statements ----
    def s_FuncDecl(self, f):
        self.emit("func", None, ", ".join(n for _, n in f.params), f.name)
        for s in f.body.stmts:
            self.stmt(s)
        if f.ret == "void":
            self.emit("ret")
        self.emit("endfunc")

    def s_Block(self, b):
        for s in b.stmts:
            self.stmt(s)

    def s_VarDecl(self, d):
        if d.type.startswith("array"):
            self.emit("array", d.size, None, d.name)
        elif d.type.startswith("stack"):
            self.emit("stack", None, None, d.name)
        elif d.init is not None:
            self.store(d.name, self.expr(d.init))

    def s_Assign(self, a):
        if isinstance(a.target, Var):
            self.store(a.target.name, self.expr(a.value))
        else:
            i = self.expr(a.target.index)
            v = self.expr(a.value)
            self.emit("astore", i, v, a.target.name)

    def s_ExprStmt(self, n):
        self.expr(n.expr)

    def s_Return(self, n):
        self.emit("ret", None if n.value is None else self.expr(n.value))

    def s_If(self, n):
        p = self.expr(n.cond)
        l_else = self.label()
        self.emit("iffalse", p, None, l_else)
        self.stmt(n.then)
        if n.other is not None:
            l_end = self.label()
            self.emit("goto", None, None, l_end)
            self.mark(l_else)
            self.stmt(n.other)
            self.mark(l_end)
        else:
            self.mark(l_else)

    def s_DoWhile(self, n):
        l_body = self.label()
        self.mark(l_body)
        self.stmt(n.body)
        self.emit("iftrue", self.expr(n.cond), None, l_body)

    def s_For(self, n):
        self.stmt(n.init)
        l_test, l_end = self.label(), self.label()
        self.mark(l_test)
        self.emit("iffalse", self.expr(n.cond), None, l_end)
        self.stmt(n.body)
        self.stmt(n.step)
        self.emit("goto", None, None, l_test)
        self.mark(l_end)

    # ---- expressions: return `place` ----
    def e_Literal(self, n):
        return f'"{n.value}"' if n.type == "string" else str(n.value)

    def e_Var(self, n):
        return n.name

    def e_BinOp(self, n):
        l, r = self.expr(n.left), self.expr(n.right)
        t = self.temp()
        self.emit(n.op, l, r, t)
        return t

    def e_UnaryOp(self, n):
        p = self.expr(n.operand)
        t = self.temp()
        self.emit("uminus", p, None, t)
        return t

    def e_Index(self, n):
        i = self.expr(n.index)
        t = self.temp()
        self.emit("aload", n.name, i, t)
        return t

    def e_Call(self, n):
        args = [self.expr(a) for a in n.args]            # evaluate all arguments first
        if n.name in STACK_OPS:
            if n.name == "push":
                self.emit("push", args[1], None, args[0])
                return None
            t = self.temp()
            self.emit(n.name, args[0], None, t)
            return t
        for a in args:
            self.emit("param", a)
        if self.rets.get(n.name) == "void":
            self.emit("call", n.name, len(args))
            return None
        t = self.temp()
        self.emit("call", n.name, len(args), t)
        return t
