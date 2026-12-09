from .ast_nodes import *

TYPE_START = ("int", "float", "string", "void", "array", "stack")
SYNTAX_KINDS = ("KEYWORD", "TYPE", "OP", "DELIM")


class ParseError(Exception):
    def __init__(self, msg, tok):
        super().__init__(f"Syntax error at line {tok.line}, col {tok.col}: {msg}")


class Parser:
    def __init__(self, tokens):
        self.toks, self.pos = tokens, 0

    # ---- token helpers ----
    @property
    def cur(self):
        return self.toks[self.pos]

    def advance(self):
        tok = self.cur
        if tok.kind != "EOF":
            self.pos += 1
        return tok

    def check(self, *vals):
        return self.cur.kind in SYNTAX_KINDS and self.cur.value in vals

    def match(self, *vals):
        return self.advance() if self.check(*vals) else None

    def found(self):
        return "end of file" if self.cur.kind == "EOF" else f"'{self.cur.value}'"

    def expect(self, val):
        if self.check(val):
            return self.advance()
        raise ParseError(f"expected '{val}' but found {self.found()}", self.cur)

    def expect_kind(self, kind, what):
        if self.cur.kind == kind:
            return self.advance()
        raise ParseError(f"expected {what} but found {self.found()}", self.cur)

    # ---- program / declarations ----
    def parse(self):
        items = []
        while self.cur.kind != "EOF":
            items.append(self.func_decl() if self.check("func") else self.statement())
        return Program(items)

    def type_spec(self):
        if self.match("array"):
            return "array<" + self.expect_kind("TYPE", "element type").value + ">"
        if self.match("stack"):
            return "stack<" + self.expect_kind("TYPE", "element type").value + ">"
        return self.expect_kind("TYPE", "a type").value

    def func_decl(self):
        line = self.expect("func").line
        ret = self.expect_kind("TYPE", "return type").value
        name = self.expect_kind("ID", "function name").value
        self.expect("(")
        params = []
        if not self.check(")"):
            while True:
                ptype = self.type_spec()
                params.append((ptype, self.expect_kind("ID", "parameter name").value))
                if not self.match(","):
                    break
        self.expect(")")
        return FuncDecl(ret, name, params, self.block(), line)

    def var_decl(self):
        line = self.cur.line
        t = self.type_spec()
        name = self.expect_kind("ID", "variable name").value
        size = init = None
        if t.startswith("array"):
            self.expect("[")
            size = int(self.expect_kind("INT", "array size").value)
            self.expect("]")
        elif self.match("="):
            init = self.expr()
        self.expect(";")
        return VarDecl(t, name, init, size, line)

    # ---- statements ----
    def block(self):
        line = self.expect("{").line
        stmts = []
        while not self.check("}"):
            if self.cur.kind == "EOF":
                raise ParseError("missing '}' before end of file", self.cur)
            stmts.append(self.statement())
        self.expect("}")
        return Block(stmts, line)

    def statement(self):
        if self.check(*TYPE_START):
            return self.var_decl()
        if self.check("{"):
            return self.block()
        if self.check("if"):
            line = self.advance().line
            self.expect("(")
            cond = self.expr()
            self.expect(")")
            then = self.statement()
            other = self.statement() if self.match("else") else None   # else binds to nearest if
            return If(cond, then, other, line)
        if self.check("do"):
            line = self.advance().line
            body = self.statement()
            self.expect("while")
            self.expect("(")
            cond = self.expr()
            self.expect(")")
            self.expect(";")
            return DoWhile(body, cond, line)
        if self.check("for"):
            return self.for_stmt()
        if self.check("return"):
            line = self.advance().line
            value = None if self.check(";") else self.expr()
            self.expect(";")
            return Return(value, line)
        s = self.simple_stmt()
        self.expect(";")
        return s

    def for_stmt(self):
        line = self.expect("for").line
        self.expect("(")
        if self.check(*TYPE_START):
            init = self.var_decl()                 # consumes its own ';'
        else:
            init = self.simple_stmt()
            self.expect(";")
        cond = self.expr()
        self.expect(";")
        step = self.simple_stmt()
        self.expect(")")
        return For(init, cond, step, self.statement(), line)

    def simple_stmt(self):
        """assignment or expression statement (no trailing ';')"""
        line = self.cur.line
        e = self.expr()
        if self.match("="):
            if not isinstance(e, (Var, Index)):
                raise ParseError("invalid assignment target", self.toks[self.pos - 1])
            return Assign(e, self.expr(), line)
        return ExprStmt(e, line)

    # ---- expressions (one method per precedence level, lowest first) ----
    def expr(self):
        return self.equality()

    def _binary(self, sub, ops):
        left = sub()
        while self.check(*ops):
            op = self.advance()
            left = BinOp(op.value, left, sub(), op.line)
        return left

    def equality(self):   return self._binary(self.comparison, ("==",))
    def comparison(self): return self._binary(self.additive, (">",))
    def additive(self):   return self._binary(self.term, ("-",))
    def term(self):       return self._binary(self.unary, ("*", "/"))

    def unary(self):
        if self.check("-"):
            tok = self.advance()
            return UnaryOp("-", self.unary(), tok.line)
        return self.primary()

    def primary(self):
        t = self.cur
        if t.kind == "INT":
            self.advance(); return Literal(int(t.value), "int", t.line)
        if t.kind == "FLOAT":
            self.advance(); return Literal(float(t.value), "float", t.line)
        if t.kind == "STRING":
            self.advance(); return Literal(t.value[1:-1], "string", t.line)
        if t.kind == "ID":
            self.advance()
            if self.match("("):
                args = []
                if not self.check(")"):
                    while True:
                        args.append(self.expr())
                        if not self.match(","):
                            break
                self.expect(")")
                return Call(t.value, args, t.line)
            if self.match("["):
                idx = self.expr()
                self.expect("]")
                return Index(t.value, idx, t.line)
            return Var(t.value, t.line)
        if self.match("("):
            e = self.expr()
            self.expect(")")
            return e
        raise ParseError(f"unexpected {self.found()} in expression", t)
