from dataclasses import dataclass
from typing import Literal

from .model import AstNode, Grammar, Token


type Action = tuple[Literal["shift", "reduce", "accept"], int | None]


@dataclass(frozen=True)
class ParserTable:
    start_state: int
    actions: dict[tuple[int, str], Action]
    gotos: dict[tuple[int, str], int]


def generate_parser(grammar: Grammar) -> ParserTable:
    """根据文法构造 LR(1) 的 ACTION 和 GOTO 表。"""
    raise NotImplementedError("请实现 minic/parser.py 的 generate_parser")


def parse(tokens: tuple[Token, ...], grammar: Grammar, table: ParserTable) -> AstNode:
    """运行 LR 分析，用归约动作构造 AST。"""
    raise NotImplementedError("请实现 minic/parser.py 的 parse")
