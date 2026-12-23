"""分别验收 DFA 表的生成和扫描器对固定表的使用。"""

from unittest import TestCase

from minic.lexer import LexerTable, generate_lexer, tokenize
from minic.model import EOF, LexRule, SourceError, Token


class LexerGenerationAcceptance(TestCase):
    """检查生成的表，直接观察状态最小化和规则优先级。"""

    def test_equivalent_states_merge(self) -> None:
        """ab 和 cb 的前缀只差首字母，后续行为相同，应合并前缀状态。"""
        word = LexRule("WORD", "ab|cb")
        table = generate_lexer((word,))

        after_a = table.transitions[table.start_state, "a"]
        after_c = table.transitions[table.start_state, "c"]
        self.assertEqual(after_a, after_c)
        self.assertNotIn(after_a, table.accepting)
        self.assertEqual(table.accepting[table.transitions[after_a, "b"]], word)

    def test_accepting_states_keep_rule_priority(self) -> None:
        """if 同时命中两条规则，按顺序归入关键字，ifx 仍可归为标识符。"""
        keyword = LexRule("IF", "if")
        identifier = LexRule("IDENT", "[a-z]+")
        table = generate_lexer((keyword, identifier))

        after_i = table.transitions[table.start_state, "i"]
        after_if = table.transitions[after_i, "f"]
        after_ifx = table.transitions[after_if, "x"]
        self.assertEqual(table.accepting[after_i], identifier)
        self.assertEqual(table.accepting[after_if], keyword)
        self.assertEqual(table.accepting[after_ifx], identifier)


class LexerScanningAcceptance(TestCase):
    """通过手工 DFA 隔离扫描行为，方便单独检查最长匹配和位置计算。"""

    def setUp(self) -> None:
        # 第一个等号就能接受，第二个等号可把匹配延长。空格和换行进入跳过态。
        self.table = LexerTable(
            start_state=0,
            transitions={
                (0, "="): 1,
                (1, "="): 2,
                (0, " "): 3,
                (0, "\n"): 3,
            },
            accepting={
                1: LexRule("ASSIGN", "="),
                2: LexRule("EQ", "=="),
                3: LexRule("WHITESPACE", "[ \\n]", skip=True),
            },
        )

    def test_longest_match_and_positions(self) -> None:
        """核对双字符运算符、空格与换行之后的列号，以及 EOF 位置。"""
        self.assertEqual(
            tokenize("== =\n=", self.table),
            (
                Token("EQ", "==", 1, 1),
                Token("ASSIGN", "=", 1, 4),
                Token("ASSIGN", "=", 2, 1),
                Token(EOF, "", 2, 2),
            ),
        )

    def test_illegal_character_after_newline(self) -> None:
        """跳过换行及空格后，错误位置应指向第二行第二列的 @。"""
        with self.assertRaisesRegex(SourceError, r"^2:2: 词法错误"):
            tokenize("=\n @", self.table)

    def test_returns_to_last_accept_after_reading_a_nonaccepting_prefix(self) -> None:
        """只接受 = 和 === 的表读到 == 时，回退到第一个等号并继续扫描。"""
        table = LexerTable(
            start_state=0,
            transitions={(0, "="): 1, (1, "="): 2, (2, "="): 3},
            accepting={1: LexRule("ASSIGN", "="), 3: LexRule("TRIPLE_EQ", "===")},
        )

        self.assertEqual(
            tokenize("==", table),
            (
                Token("ASSIGN", "=", 1, 1),
                Token("ASSIGN", "=", 1, 2),
                Token(EOF, "", 1, 3),
            ),
        )
