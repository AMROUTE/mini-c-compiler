"""通过真实命令行验收最小流程。运行命令为 python3.12 -m unittest -v tests.acceptance。"""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "minimal.mc"
FIXTURES = ROOT / "tests" / "fixtures"


class MinimalFlowAcceptance(TestCase):
    """每个用例启动独立编译进程，核对产物或诊断。"""

    def setUp(self) -> None:
        # 每个用例都有自己的输出目录，避免旧产物影响结果或错误断言。
        temp = self.enterContext(TemporaryDirectory())
        self.workdir = Path(temp)
        self.output = self.workdir / "out"

    def compile_example(self, source: Path, *options: str) -> subprocess.CompletedProcess[str]:
        """用运行测试的 Python 启动 CLI，收集退出状态和错误信息。"""
        return subprocess.run(
            [sys.executable, "-m", "minic", "compile", str(source), "--out-dir", str(self.output), *options],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_minimal_program_produces_tokens_ast_and_ir(self) -> None:
        """同时验证语句顺序、Token 的位置、AST 两种产物和中间代码。"""
        result = self.compile_example(EXAMPLE)
        self.assertEqual(result.returncode, 0, result.stderr)
        tokens = json.loads((self.output / "tokens.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [token["kind"] for token in tokens],
            ["INT", "IDENT", "ASSIGN", "NUMBER", "SEMI", "WRITE", "LPAREN", "IDENT", "RPAREN", "SEMI", "EOF"],
        )
        self.assertEqual(tokens[5], {"kind": "WRITE", "lexeme": "write", "line": 2, "column": 1})
        ast = json.loads((self.output / "ast.json").read_text(encoding="utf-8"))
        self.assertEqual(ast["kind"], "Program")
        declaration, write = ast["children"]
        self.assertEqual((declaration["kind"], declaration["value"]), ("VarDecl", "x"))
        self.assertEqual(declaration["children"][0]["value"], 1)
        self.assertEqual(write["kind"], "Write")
        self.assertEqual(write["children"][0]["value"], "x")
        self.assertIn("Program", (self.output / "ast.html").read_text(encoding="utf-8"))
        self.assertEqual((self.output / "ir.txt").read_text(encoding="utf-8"), "x = 1\nwrite x\n")

    def test_lexical_error_reports_the_illegal_character_position(self) -> None:
        """非法字符需要给出它自身的行列号，编译失败时输出目录仍不存在。"""
        result = self.compile_example(FIXTURES / "invalid_character.mc")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(":1:9: 词法错误", result.stderr)
        self.assertFalse(self.output.exists())

    def test_syntax_error_reports_the_next_unexpected_token(self) -> None:
        """缺分号时，报告语法分析器发现异常的下一个 Token 位置。"""
        result = self.compile_example(FIXTURES / "missing_semicolon.mc")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(":2:1: 语法错误", result.stderr)
        self.assertFalse(self.output.exists())

    def test_changing_the_lexer_rules_changes_the_recognized_keyword(self) -> None:
        """改写输出关键字的词法模式，沿用 WRITE 类别和原语法。"""
        rules = json.loads((ROOT / "rules" / "lexer.json").read_text(encoding="utf-8"))
        next(rule for rule in rules if rule["kind"] == "WRITE")["pattern"] = "print"
        lex_file = self.workdir / "lexer.json"
        lex_file.write_text(json.dumps(rules), encoding="utf-8")
        source = self.workdir / "print.mc"
        source.write_text("int x = 1;\nprint(x);\n", encoding="utf-8")

        result = self.compile_example(source, "--lex-rules", str(lex_file))
        self.assertEqual(result.returncode, 0, result.stderr)
        tokens = json.loads((self.output / "tokens.json").read_text(encoding="utf-8"))
        self.assertEqual((tokens[5]["kind"], tokens[5]["lexeme"]), ("WRITE", "print"))

    def test_removing_a_production_changes_what_the_parser_accepts(self) -> None:
        """只删除输出语句入口，确认重建的语法分析器拒绝原来的 write 语句。"""
        grammar = json.loads((ROOT / "rules" / "grammar.json").read_text(encoding="utf-8"))
        grammar["productions"].remove({"head": "Statement", "body": ["WriteStmt"]})
        grammar_file = self.workdir / "grammar.json"
        grammar_file.write_text(json.dumps(grammar), encoding="utf-8")

        result = self.compile_example(EXAMPLE, "--grammar", str(grammar_file))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(":2:1: 语法错误", result.stderr)

    def test_right_linear_lexer_rule_compiles_the_same_program(self) -> None:
        """用右线性文法识别 x 后跟任意多个 0，验证它能接入完整流程。"""
        rules = json.loads((ROOT / "rules" / "lexer.json").read_text(encoding="utf-8"))
        ident = next(rule for rule in rules if rule["kind"] == "IDENT")
        del ident["pattern"]
        ident["grammar"] = {
            "start": "Name",
            "productions": [
                {"head": "Name", "text": "x", "target": "Digits"},
                {"head": "Digits", "text": "0", "target": "Digits"},
                {"head": "Digits", "text": ""},
            ],
        }
        lex_file = self.workdir / "lexer.json"
        lex_file.write_text(json.dumps(rules), encoding="utf-8")
        source = self.workdir / "right-linear.mc"
        source.write_text("int x00 = 1;\nwrite(x00);\n", encoding="utf-8")

        result = self.compile_example(source, "--lex-rules", str(lex_file))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.output / "ir.txt").read_text(encoding="utf-8"), "x00 = 1\nwrite x00\n")
