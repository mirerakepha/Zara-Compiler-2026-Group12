from dataclasses import dataclass, field


@dataclass
class Symbol:
    name: str
    type: str                 # int, float, string, array<int>, stack<int>; for functions: return type
    kind: str = "var"         # var | param | func
    line: int = 0
    scope: int = 0
    size: int = None          # arrays only
    params: list = field(default_factory=list)   # functions only: parameter types
    value: object = None


class SymbolTable:
    def __init__(self):
        self.scopes = [{}]    # stack of dicts; index 0 = global scope
        self.history = []     # every symbol ever added (for dump())

    @property
    def level(self):
        return len(self.scopes) - 1

    def enter_scope(self):
        self.scopes.append({})

    def exit_scope(self):
        if self.level == 0:
            raise RuntimeError("cannot exit the global scope")
        self.scopes.pop()

    def add(self, sym):
        """Insert into the current scope. Returns False if already declared there."""
        sym.scope = self.level
        if sym.name in self.scopes[-1]:
            return False
        self.scopes[-1][sym.name] = sym
        self.history.append(sym)
        return True

    def retrieve(self, name, current_scope_only=False):
        """Return the Symbol (innermost scope first) or None."""
        scopes = self.scopes[-1:] if current_scope_only else reversed(self.scopes)
        for s in scopes:
            if name in s:
                return s[name]
        return None

    def search(self, name, current_scope_only=False):
        return self.retrieve(name, current_scope_only) is not None

    def update(self, name, **changes):
        sym = self.retrieve(name)
        if sym is None:
            return False
        for k, v in changes.items():
            if not hasattr(sym, k):
                raise AttributeError(k)
            setattr(sym, k, v)
        return True

    def dump(self):
        head = f"{'NAME':<12}{'TYPE':<14}{'KIND':<7}{'SCOPE':<7}{'LINE':<6}EXTRA"
        rows = [head, "-" * len(head)]
        for s in self.history:
            extra = ""
            if s.kind == "func":
                extra = "params=(" + ", ".join(s.params) + ")"
            elif s.size is not None:
                extra = f"size={s.size}"
            rows.append(f"{s.name:<12}{s.type:<14}{s.kind:<7}{s.scope:<7}{s.line:<6}{extra}")
        return "\n".join(rows)
