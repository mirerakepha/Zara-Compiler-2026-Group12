GRAMMAR = """
Stmts -> Stmts Stmt | Stmt
Stmt -> type id = E ; | type id ; | id = E ; | E ;
Stmt -> if ( E ) Stmt | if ( E ) Stmt else Stmt
Stmt -> do Stmt while ( E ) ;
Stmt -> for ( id = E ; E ; id = E ) Stmt
Stmt -> { Stmts } | { }
E -> E == E | E > E | E - E | E * E | E / E | - E | ( E ) | id | num | str
"""

# token -> (level, associativity); higher level binds tighter (like yacc %left)
PREC = {"==": (1, "left"), ">": (2, "left"), "-": (3, "left"),
        "*": (4, "left"), "/": (4, "left"), "UMINUS": (5, "right")}


class LRParseError(Exception):
    pass


def terminal_of(tok):
    """Map a lexer Token to a terminal symbol of the grammar."""
    k = tok.kind
    if k == "ID":                 return "id"
    if k in ("INT", "FLOAT"):     return "num"
    if k == "STRING":             return "str"
    if k == "TYPE":               return "type"
    if k == "EOF":                return "$"
    return tok.value


class SLRParser:
    def __init__(self, text=GRAMMAR):
        self.rules = [("S'", ("Stmts",))]                       # augmented start rule
        for line in text.strip().splitlines():
            lhs, rhs = (p.strip() for p in line.split("->", 1))
            for alt in rhs.split(" | "):
                self.rules.append((lhs, tuple(alt.split())))
        self.nts = {l for l, _ in self.rules}
        self.conflicts = []
        self._first_follow()
        self._build_states()
        self._build_tables()

    def _fmt(self, r):
        lhs, rhs = self.rules[r]
        return f"{lhs} -> {' '.join(rhs)}"

    def _first_follow(self):
        nts, rules = self.nts, self.rules
        first = {n: set() for n in nts}
        f = lambda s: first[s] if s in nts else {s}
        changed = True
        while changed:                       # (grammar has no empty rules)
            changed = False
            for lhs, rhs in rules:
                new = f(rhs[0]) - first[lhs]
                if new:
                    first[lhs] |= new
                    changed = True
        follow = {n: set() for n in nts}
        follow["S'"].add("$")
        changed = True
        while changed:
            changed = False
            for lhs, rhs in rules:
                for i, s in enumerate(rhs):
                    if s in nts:
                        add = f(rhs[i + 1]) if i + 1 < len(rhs) else follow[lhs]
                        new = add - follow[s]
                        if new:
                            follow[s] |= new
                            changed = True
        self.follow = follow

    def _closure(self, items):
        items, work = set(items), list(items)
        while work:
            r, d = work.pop()
            rhs = self.rules[r][1]
            if d < len(rhs) and rhs[d] in self.nts:
                for j, (l, _) in enumerate(self.rules):
                    if l == rhs[d] and (j, 0) not in items:
                        items.add((j, 0))
                        work.append((j, 0))
        return frozenset(items)

    def _goto(self, items, sym):
        return self._closure({(r, d + 1) for r, d in items
                              if d < len(self.rules[r][1]) and self.rules[r][1][d] == sym})

    def _build_states(self):
        start = self._closure({(0, 0)})
        self.states, index, self.trans = [start], {start: 0}, {}
        i = 0
        while i < len(self.states):
            I = self.states[i]
            for X in sorted({self.rules[r][1][d] for r, d in I if d < len(self.rules[r][1])}):
                J = self._goto(I, X)
                if J not in index:
                    index[J] = len(self.states)
                    self.states.append(J)
                self.trans[(i, X)] = index[J]
            i += 1

    def _rule_prec(self, r):
        lhs, rhs = self.rules[r]
        if lhs == "E" and rhs == ("-", "E"):
            return PREC["UMINUS"]
        for s in reversed(rhs):
            if s in PREC:
                return PREC[s]
        return None

    def _put(self, state, t, new):
        old = self.action.get((state, t))
        if old is None or old == new:
            self.action[(state, t)] = new
            return
        if old[0] == "r" and new[0] == "r":
            keep = min(old, new, key=lambda a: a[1])
            self.conflicts.append(f"state {state}, lookahead '{t}': reduce/reduce between "
                                  f"[{self._fmt(old[1])}] and [{self._fmt(new[1])}] -> kept the earlier rule")
            self.action[(state, t)] = keep
            return
        shift, red = (old, new) if old[0] == "s" else (new, old)
        rp, tp = self._rule_prec(red[1]), PREC.get(t)
        if rp and tp:
            take_reduce = rp[0] > tp[0] or (rp[0] == tp[0] and tp[1] == "left")
            why = (f"rule precedence {rp[0]} vs '{t}' precedence {tp[0]} ({tp[1]}-assoc)")
        else:
            take_reduce = False
            why = "no precedence declared, default rule: prefer shift (binds 'else' to nearest 'if')"
        self.action[(state, t)] = red if take_reduce else shift
        self.conflicts.append(f"state {state}, lookahead '{t}': shift/reduce on [{self._fmt(red[1])}] "
                              f"-> {'reduce' if take_reduce else 'shift'}  ({why})")

    def _build_tables(self):
        self.action, self.goto = {}, {}
        for i, I in enumerate(self.states):
            for r, d in I:
                lhs, rhs = self.rules[r]
                if d < len(rhs):
                    a = rhs[d]
                    if a not in self.nts:
                        self._put(i, a, ("s", self.trans[(i, a)]))
                elif lhs == "S'":
                    self._put(i, "$", ("acc",))
                else:
                    for t in self.follow[lhs]:
                        self._put(i, t, ("r", r))
        self.goto = {(i, X): j for (i, X), j in self.trans.items() if X in self.nts}

    def parse(self, tokens):
        """Shift-reduce driver. Returns a trace [(stack, remaining input, action)]."""
        stack, syms, steps, pos = [0], [], [], 0
        inp = [terminal_of(t) for t in tokens]
        while True:
            state, a = stack[-1], inp[pos]
            act = self.action.get((state, a))
            row = (" ".join(syms), " ".join(inp[pos:]))
            if act is None:
                expected = sorted(t for (s, t) in self.action if s == state)
                raise LRParseError(f"line {tokens[pos].line}: unexpected '{a}', "
                                   f"expected one of: {' '.join(expected)}")
            if act[0] == "s":
                steps.append(row + (f"shift {act[1]}",))
                syms.append(a)
                stack.append(act[1])
                pos += 1
            elif act[0] == "r":
                lhs, rhs = self.rules[act[1]]
                steps.append(row + (f"reduce {self._fmt(act[1])}",))
                del stack[-len(rhs):]
                del syms[-len(rhs):]
                syms.append(lhs)
                stack.append(self.goto[(stack[-1], lhs)])
            else:
                steps.append(row + ("accept",))
                return steps
