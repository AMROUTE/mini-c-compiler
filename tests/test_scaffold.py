"""核对规则加载、命令行分派和各类产物的写出。"""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from minic.__main__ import RULES_DIR, main
from minic.lexer import LexerTable
from minic.model import AstNode, Token
from minic.parser import ParserTable
from minic.rules import load_rules


class ScaffoldTests(TestCase):
    """以最小规则和固定阶段结果测试编译器的接口。"""

    def test_rules_keep_priority_and_epsilon(self) -> None:
        """词法规则顺序保留优先级，语法右部空数组保留 ε 产生式。"""
        rules, grammar = load_rules(RULES_DIR / "lexer.json", RULES_DIR / "grammar.json")
        kinds = [rule.kind for rule in rules]
        self.assertLess(kinds.index("WRITE"), kinds.index("IDENT"))
        self.assertEqual(grammar.start, "Program")
        self.assertTrue(any(production.body == () for production in grammar.productions))

    def test_rejects_an_unknown_grammar_symbol(self) -> None:
        """加载阶段能发现产生式引用的未知符号。"""
        with TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text(
                json.dumps({"start": "Program", "productions": [
                    {"head": "Program", "body": ["UNDEFINED"]},
                ]}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "UNDEFINED"):
                load_rules(RULES_DIR / "lexer.json", path)

    def test_check_inputs_command(self) -> None:
        """检查命令通过标准输出报告成功，并返回零状态。"""
        output = StringIO()
        with patch.object(sys, "argv", ["minic", "check-inputs"]), redirect_stdout(output):
            self.assertEqual(main(), 0)
        self.assertIn("规则可读取", output.getvalue())

    def test_compile_command_writes_outputs_from_stubbed_stages(self) -> None:
        """用固定结果替代核心阶段，验证分派、阶段传参和四种产物的写出。"""
        lexer_table = LexerTable(0, {}, {})
        parser_table = ParserTable(0, {}, {})
        tokens = (Token("IDENT", "x", 1, 1),)
        ast = AstNode("Program", children=(AstNode("Identifier", "<x>"),))
        scanner = Mock(return_value=tokens)
        parser = Mock(return_value=ast)
        ir_generator = Mock(return_value=("write x",))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "test.mc"
            source.write_text("x", encoding="utf-8")
            output = root / "out"
            args = ["minic", "compile", str(source), "--out-dir", str(output)]
            with (
                patch.object(sys, "argv", args),
                redirect_stdout(StringIO()),
                patch.multiple(
                    "minic.pipeline",
                    generate_lexer=Mock(return_value=lexer_table),
                    generate_parser=Mock(return_value=parser_table),
                    tokenize=scanner,
                    parse=parser,
                    generate_ir=ir_generator,
                ),
            ):
                self.assertEqual(main(), 0)

            _, grammar = load_rules(RULES_DIR / "lexer.json", RULES_DIR / "grammar.json")
            scanner.assert_called_once_with("x", lexer_table)
            parser.assert_called_once_with(tokens, grammar, parser_table)
            ir_generator.assert_called_once_with(ast)
            token_data = json.loads((output / "tokens.json").read_text(encoding="utf-8"))
            self.assertEqual(token_data[0], {"kind": "IDENT", "lexeme": "x", "line": 1, "column": 1})
            ast_data = json.loads((output / "ast.json").read_text(encoding="utf-8"))
            self.assertEqual(ast_data["children"][0]["value"], "<x>")
            # 数据文件保留原始字符，网页则把同一节点的尖括号转义。
            self.assertIn("&lt;x&gt;", (output / "ast.html").read_text(encoding="utf-8"))
            self.assertEqual((output / "ir.txt").read_text(encoding="utf-8"), "write x\n")
