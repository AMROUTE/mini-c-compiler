"""Run directly with python3.12 -m unittest -v tests.lexer_acceptance."""

from unittest import TestCase

from minic.lexer import LexerTable, generate_lexer, tokenize
from minic.model import EOF, LexRule, SourceError, Token


class LexerGenerationAcceptance(TestCase):
    def test_equivalent_states_merge(self) -> None:
        word = LexRule("WORD", "ab|cb")
        table = generate_lexer((word,))

        after_a = table.transitions[table.start_state, "a"]
        after_c = table.transitions[table.start_state, "c"]
        self.assertEqual(after_a, after_c)
        self.assertNotIn(after_a, table.accepting)
        self.assertEqual(table.accepting[table.transitions[after_a, "b"]], word)

    def test_accepting_states_keep_rule_priority(self) -> None:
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
    def setUp(self) -> None:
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
        with self.assertRaisesRegex(SourceError, r"^2:2: 词法错误"):
            tokenize("=\n @", self.table)

    def test_returns_to_last_accept_after_reading_a_nonaccepting_prefix(self) -> None:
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
