from dataclasses import dataclass

from .model import LexRule, Token


@dataclass(frozen=True)
class LexerTable:
    start_state: int
    transitions: dict[tuple[int, str], int]
    accepting: dict[int, LexRule]


def generate_lexer(rules: tuple[LexRule, ...]) -> LexerTable:
    """从有序词法规则构造最小 DFA，接受态保留获胜的规则。"""
    raise NotImplementedError("请实现 minic/lexer.py 的 generate_lexer")


def tokenize(source: str, table: LexerTable) -> tuple[Token, ...]:
    """用 DFA 扫描源代码，记录位置并在末尾追加 EOF。"""
    raise NotImplementedError("请实现 minic/lexer.py 的 tokenize")
