import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from zara.symbol_table import Symbol, SymbolTable
from zara.lexer import tokenize
from zara.parser import Parser, ParseError
from zara.semantic import SemanticAnalyzer
from zara.sdt import Translator
from zara.tac import verify
from zara.lr_parser import SLRParser

SAMPLES = ROOT / "samples"


def read(name):
    return (SAMPLES / name).read_text(encoding="utf-8")


def analyze(src):
    toks, lex = tokenize(src)
    assert not lex, lex
    tree = Parser(toks).parse()
    return tree, SemanticAnalyzer().analyze(tree)


class SymbolTableTests(unittest.TestCase):
    def test_add_search_retrieve_update(self):
        st = SymbolTable()
        self.assertTrue(st.add(Symbol("x", "int", line=1)))
        self.assertFalse(st.add(Symbol("x", "float", line=2)))      # duplicate, same scope
        self.assertTrue(st.search("x"))
        self.assertEqual(st.retrieve("x").type, "int")
        self.assertTrue(st.update("x", type="float"))
        self.assertEqual(st.retrieve("x").type, "float")
        self.assertFalse(st.search("nope"))

    def test_scopes_and_shadowing(self):
        st = SymbolTable()
        st.add(Symbol("x", "int"))
        st.enter_scope()
        self.assertTrue(st.add(Symbol("x", "string")))
        self.assertEqual(st.retrieve("x").type, "string")
        st.exit_scope()
        self.assertEqual(st.retrieve("x").type, "int")


class LexerTests(unittest.TestCase):
    def test_token_kinds(self):
        toks, errs = tokenize("int x = 3.5; // note")
        self.assertEqual([t.kind for t in toks], ["TYPE", "ID", "OP", "FLOAT", "DELIM", "EOF"])
        self.assertEqual(errs, [])

    def test_lexical_errors(self):
        _, errs = tokenize('int x = 5 @ 2; string s = "abc')
        self.assertEqual(len(errs), 2)


class PipelineTests(unittest.TestCase):
    def test_demo_compiles_and_tac_verifies(self):
        tree, errs = analyze(read("demo.zr"))
        self.assertEqual(errs, [])
        self.assertEqual(verify(Translator().translate(tree)), [])

    def test_semantic_errors_found(self):
        _, errs = analyze(read("errors_semantic.zr"))
        self.assertGreaterEqual(len(errs), 8)

    def test_syntax_error(self):
        with self.assertRaises(ParseError):
            Parser(tokenize("int x = ;")[0]).parse()

    def test_lr_parser_accepts_demo(self):
        steps = SLRParser().parse(tokenize(read("lr_demo.zr"))[0])
        self.assertEqual(steps[-1][2], "accept")


if __name__ == "__main__":
    unittest.main()
