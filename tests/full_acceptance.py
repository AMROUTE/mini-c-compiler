"""Run directly with python3.12 -m unittest -v tests.full_acceptance."""

from pathlib import Path
from unittest import TestCase

from minic.model import SourceError
from minic.pipeline import compile_source
from minic.rules import load_rules


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


class FullLanguageAcceptance(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rules, cls.grammar = load_rules(
            ROOT / "rules" / "full_lexer.json", ROOT / "rules" / "full_grammar.json"
        )

    def test_demo_covers_all_statement_families(self) -> None:
        source = (ROOT / "examples" / "full_demo.mc").read_text(encoding="utf-8")
        result = compile_source(source, self.rules, self.grammar)
        self.assertEqual(result.ast.kind, "Program")
        self.assertEqual([token.lexeme for token in result.tokens].count("<="), 1)
        self.assertEqual(
            [statement.kind for statement in result.ast.children],
            ["VarDecl", "VarDecl", "Read", "While", "Write"],
        )
        block = result.ast.children[3].children[1]
        self.assertEqual(block.kind, "Block")
        self.assertEqual([statement.kind for statement in block.children], ["If", "Assign"])
        self.assertTrue(result.instructions)

    def test_arithmetic_precedence_and_left_associativity(self) -> None:
        result = compile_source("write(9 - 3 - 2 * 2);", self.rules, self.grammar)
        [write] = result.ast.children
        [expression] = write.children
        left, right = expression.children
        self.assertEqual((expression.kind, expression.value), ("Binary", "-"))
        self.assertEqual((left.kind, left.value), ("Binary", "-"))
        self.assertEqual((right.kind, right.value), ("Binary", "*"))
        self.assertEqual([operand.value for operand in left.children], [9, 3])
        self.assertEqual([operand.value for operand in right.children], [2, 2])

    def test_else_binds_to_the_inner_if_inside_while(self) -> None:
        source = (FIXTURES / "dangling_else.mc").read_text(encoding="utf-8")
        result = compile_source(source, self.rules, self.grammar)
        [outer_if] = result.ast.children
        _, loop = outer_if.children
        _, inner_if = loop.children
        self.assertEqual((outer_if.kind, loop.kind, inner_if.kind), ("If", "While", "If"))
        self.assertEqual([child.kind for child in inner_if.children], ["Integer", "Write", "Write"])

    def test_chained_comparison_is_rejected_at_second_operator(self) -> None:
        source = (FIXTURES / "chained_comparison.mc").read_text(encoding="utf-8")
        with self.assertRaisesRegex(SourceError, r"^1:13: 语法错误"):
            compile_source(source, self.rules, self.grammar)
