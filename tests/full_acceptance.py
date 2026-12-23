"""验收完整 mini-C 文法、表达式优先级和控制流边界。"""

from pathlib import Path
from unittest import TestCase

from minic.model import SourceError
from minic.pipeline import compile_source
from minic.rules import load_rules


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


class FullLanguageAcceptance(TestCase):
    """用完整规则编译输入，在 AST 层核对语句和运算的结构。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.rules, cls.grammar = load_rules(
            ROOT / "rules" / "full_lexer.json", ROOT / "rules" / "full_grammar.json"
        )

    def test_demo_covers_all_statement_families(self) -> None:
        """完整样例同时覆盖语句种类、双字符关系运算符和嵌套块。"""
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
        """树的形状应对应 (9 - 3) - (2 * 2)。"""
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
        """检查隔着 while 的嵌套 if，内层节点应同时包含真、假分支。"""
        source = (FIXTURES / "dangling_else.mc").read_text(encoding="utf-8")
        result = compile_source(source, self.rules, self.grammar)
        [outer_if] = result.ast.children
        _, loop = outer_if.children
        _, inner_if = loop.children
        self.assertEqual((outer_if.kind, loop.kind, inner_if.kind), ("If", "While", "If"))
        self.assertEqual([child.kind for child in inner_if.children], ["Integer", "Write", "Write"])

    def test_chained_comparison_is_rejected_at_second_operator(self) -> None:
        """文法允许一次比较，第二个小于号的位置应进入诊断。"""
        source = (FIXTURES / "chained_comparison.mc").read_text(encoding="utf-8")
        with self.assertRaisesRegex(SourceError, r"^1:13: 语法错误"):
            compile_source(source, self.rules, self.grammar)
