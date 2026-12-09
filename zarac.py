import argparse
import sys

from zara.lexer import tokenize
from zara.parser import Parser, ParseError
from zara.ast_nodes import dump
from zara.semantic import SemanticAnalyzer
from zara.sdt import Translator
from zara.tac import format_tac, format_quads, verify


def main():
    ap = argparse.ArgumentParser(description="Zara compiler (front end + three-address code)")
    ap.add_argument("file", help="source file, must end in .zr")
    ap.add_argument("--tokens", action="store_true", help="print the token stream")
    ap.add_argument("--ast", action="store_true", help="print the syntax tree")
    ap.add_argument("--symbols", action="store_true", help="print the symbol table")
    ap.add_argument("--lr", action="store_true", help="run the SLR(1) parser and show its trace")
    ap.add_argument("--tac", action="store_true", help="print three-address code (default)")
    ap.add_argument("--quads", action="store_true", help="print TAC as a quadruple table")
    args = ap.parse_args()

    if not args.file.endswith(".zr"):
        sys.exit("error: Zara source files must end in .zr")
    with open(args.file, encoding="utf-8") as fh:
        src = fh.read()

    tokens, lex_errors = tokenize(src)
    if args.tokens:
        for t in tokens:
            print(t)
    if lex_errors:
        print("\n".join(lex_errors))
        sys.exit(1)

    if args.lr:
        from zara.lr_parser import SLRParser, LRParseError
        lr = SLRParser()
        print(f"SLR(1) table: {len(lr.states)} states, {len(lr.conflicts)} conflicts resolved")
        for c in lr.conflicts:
            print("  " + c)
        try:
            steps = lr.parse(tokens)
        except LRParseError as e:
            print("Syntax error (LR):", e)
            sys.exit(1)
        print(f"\n{'STACK':<45} {'INPUT':<45} ACTION")
        for stack, rest, act in steps:
            print(f"{stack:<45.45} {rest:<45.45} {act}")
        return

    try:
        tree = Parser(tokens).parse()
    except ParseError as e:
        print(e)
        sys.exit(1)
    if args.ast:
        print(dump(tree))

    sa = SemanticAnalyzer()
    errors = sa.analyze(tree)
    if args.symbols:
        print(sa.symtab.dump())
    if errors:
        print("\n".join(errors))
        sys.exit(1)

    code = Translator().translate(tree)
    problems = verify(code)
    if problems:
        print("INTERNAL ERROR in generated code:\n" + "\n".join(problems))
        sys.exit(2)
    only_default = not (args.tokens or args.ast or args.symbols or args.quads)
    if args.quads:
        print(format_quads(code))
    if args.tac or only_default:
        print(format_tac(code))


if __name__ == "__main__":
    main()
