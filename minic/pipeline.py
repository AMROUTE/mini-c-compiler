"""连接词法、语法和中间代码阶段，供命令行与测试共用。"""

from dataclasses import dataclass

from .ir import generate_ir
from .lexer import LexerTable, generate_lexer, tokenize
from .model import AstNode, Grammar, LexRule, Token
from .parser import ParserTable, generate_parser, parse


@dataclass(frozen=True)
class Compilation:
    """一次编译的三个阶段产物，文件写出由输出模块负责。"""

    tokens: tuple[Token, ...]
    ast: AstNode
    instructions: tuple[str, ...]


def generate_tables(lex_rules: tuple[LexRule, ...], grammar: Grammar) -> tuple[LexerTable, ParserTable]:
    """用同一套输入规则为分析表导出命令和编译命令生成表。"""
    return generate_lexer(lex_rules), generate_parser(grammar)


def compile_source(source: str, lex_rules: tuple[LexRule, ...], grammar: Grammar) -> Compilation:
    """从规则构建分析表，再依次得到 Token、AST 和三地址代码。"""
    lexer_table, parser_table = generate_tables(lex_rules, grammar)
    tokens = tokenize(source, lexer_table)
    ast = parse(tokens, grammar, parser_table)
    return Compilation(tokens, ast, generate_ir(ast))
