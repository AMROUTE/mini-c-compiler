"""Run explicitly with python3.12 -m unittest -v tests.acceptance."""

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
    def setUp(self) -> None:
        temp = self.enterContext(TemporaryDirectory())
        self.workdir = Path(temp)
        self.output = self.workdir / "out"

    def compile_example(self, source: Path, *options: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "minic", "compile", str(source), "--out-dir", str(self.output), *options],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_minimal_program_produces_tokens_ast_and_ir(self) -> None:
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
        result = self.compile_example(FIXTURES / "invalid_character.mc")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(":1:9: 词法错误", result.stderr)
        self.assertFalse(self.output.exists())

    def test_syntax_error_reports_the_next_unexpected_token(self) -> None:
        result = self.compile_example(FIXTURES / "missing_semicolon.mc")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(":2:1: 语法错误", result.stderr)
        self.assertFalse(self.output.exists())

    def test_changing_the_lexer_rules_changes_the_recognized_keyword(self) -> None:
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
        grammar = json.loads((ROOT / "rules" / "grammar.json").read_text(encoding="utf-8"))
        grammar["productions"].remove({"head": "Statement", "body": ["WriteStmt"]})
        grammar_file = self.workdir / "grammar.json"
        grammar_file.write_text(json.dumps(grammar), encoding="utf-8")

        result = self.compile_example(EXAMPLE, "--grammar", str(grammar_file))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(":2:1: 语法错误", result.stderr)

    def test_right_linear_lexer_rule_compiles_the_same_program(self) -> None:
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
