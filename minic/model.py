from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


EOF = "EOF"


@dataclass(frozen=True)
class LexRule:
    kind: str
    pattern: str
    skip: bool = False


@dataclass(frozen=True)
class Production:
    head: str
    body: tuple[str, ...]


@dataclass(frozen=True)
class Grammar:
    start: str
    productions: tuple[Production, ...]


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    line: int
    column: int


@dataclass(frozen=True)
class AstNode:
    kind: str
    value: str | int | None = None
    children: tuple[AstNode, ...] = ()


class SourceError(Exception):
    def __init__(
        self, stage: Literal["词法", "语法"], line: int, column: int, message: str
    ) -> None:
        super().__init__(f"{line}:{column}: {stage}错误：{message}")
