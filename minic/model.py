from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


EOF = "EOF"


@dataclass(frozen=True)
class RegularProduction:
    head: str
    text: str
    target: str | None = None


@dataclass(frozen=True)
class RegularGrammar:
    start: str
    productions: tuple[RegularProduction, ...]

    def __post_init__(self) -> None:
        defined = {rule.head for rule in self.productions}
        references = {rule.target for rule in self.productions if rule.target is not None}
        undefined = (references | {self.start}) - defined
        if undefined:
            raise ValueError(f"右线性文法含未定义的非终结符：{', '.join(sorted(undefined))}")


@dataclass(frozen=True)
class LexRule:
    kind: str
    pattern: str | RegularGrammar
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
