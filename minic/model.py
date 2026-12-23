"""定义规则、Token、AST 及编译各阶段共用的源程序诊断。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


# 扫描器追加 EOF，语法分析器以它作为文件结束的向前看符号。
EOF = "EOF"


@dataclass(frozen=True)
class RegularProduction:
    """表示 head → text target，省略 target 表示消耗 text 后接受。"""

    head: str
    text: str
    target: str | None = None


@dataclass(frozen=True)
class RegularGrammar:
    """描述某一 Token 的右线性文法，起始符号和转移目标必须有定义。"""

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
    """将模式与 Token 类别关联，skip 表示只消耗字符并更新位置。"""

    kind: str
    pattern: str | RegularGrammar
    skip: bool = False


@dataclass(frozen=True)
class Production:
    """上下文无关产生式，body 为空元组时表示 ε 产生式。"""

    head: str
    body: tuple[str, ...]


@dataclass(frozen=True)
class Grammar:
    """语法规则集，productions 的顺序决定 ACTION 中的归约下标。"""

    start: str
    productions: tuple[Production, ...]


@dataclass(frozen=True)
class Token:
    """一个词法单元，line 和 column 从 1 开始，指向词素首字符。"""

    kind: str
    lexeme: str
    line: int
    column: int


@dataclass(frozen=True)
class AstNode:
    """抽象语法树节点，value 可保存变量名、整数值或运算符。"""

    kind: str
    value: str | int | None = None
    children: tuple[AstNode, ...] = ()


class SourceError(Exception):
    """携带阶段及源程序位置的错误，由命令行补充文件路径。"""

    def __init__(
        self, stage: Literal["词法", "语法"], line: int, column: int, message: str
    ) -> None:
        super().__init__(f"{line}:{column}: {stage}错误：{message}")
