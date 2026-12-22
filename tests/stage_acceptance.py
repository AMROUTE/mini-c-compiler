"""Isolated parser and IR acceptance before end-to-end integration."""

from pathlib import Path
from unittest import TestCase

from minic.ir import generate_ir
from minic.model import EOF, AstNode, Grammar, Production, Token
from minic.parser import generate_parser, parse
from minic.rules import load_rules


RULES = Path(__file__).resolve().parents[1] / "rules"


class ParserAcceptance(TestCase):
    def test_builds_lr1_table_for_a_grammar_that_is_not_slr(self) -> None:
        grammar = Grammar("S", (
            Production("S", ("L", "ASSIGN", "R")),
            Production("S", ("R",)),
            Production("L", ("STAR", "R")),
            Production("L", ("IDENT",)),
            Production("R", ("L",)),
        ))

        table = generate_parser(grammar)
        after_l = table.gotos[table.start_state, "L"]
        self.assertEqual(table.actions[after_l, "ASSIGN"][0], "shift")
        self.assertEqual(table.actions[after_l, EOF], ("reduce", 4))

    def test_parses_fixed_tokens_without_the_lexer(self) -> None:
        _, grammar = load_rules(RULES / "lexer.json", RULES / "grammar.json")
        tokens = (
            Token("WRITE", "write", 1, 1),
            Token("LPAREN", "(", 1, 6),
            Token("NUMBER", "5", 1, 7),
            Token("RPAREN", ")", 1, 8),
            Token("SEMI", ";", 1, 9),
            Token(EOF, "", 1, 10),
        )

        result = parse(tokens, grammar, generate_parser(grammar))
        self.assertEqual(result.kind, "Program")
        self.assertEqual(result.children, (AstNode("Write", children=(AstNode("Integer", 5),)),))


class IrAcceptance(TestCase):
    def test_lowers_a_fixed_ast_without_the_front_end(self) -> None:
        declaration = AstNode("VarDecl", "x", (AstNode("Integer", 1),))
        write = AstNode("Write", children=(AstNode("Identifier", "x"),))

        instructions = generate_ir(AstNode("Program", children=(declaration, write)))
        self.assertEqual(instructions, ("x = 1", "write x"))
