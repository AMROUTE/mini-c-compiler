from dataclasses import dataclass

from .ir import generate_ir
from .lexer import LexerTable, generate_lexer, tokenize
from .model import AstNode, Grammar, LexRule, Token
from .parser import ParserTable, generate_parser, parse


@dataclass(frozen=True)
class Compilation:
    tokens: tuple[Token, ...]
    ast: AstNode
    instructions: tuple[str, ...]


def generate_tables(lex_rules: tuple[LexRule, ...], grammar: Grammar) -> tuple[LexerTable, ParserTable]:
    return generate_lexer(lex_rules), generate_parser(grammar)


def compile_source(source: str, lex_rules: tuple[LexRule, ...], grammar: Grammar) -> Compilation:
    lexer_table, parser_table = generate_tables(lex_rules, grammar)
    tokens = tokenize(source, lexer_table)
    ast = parse(tokens, grammar, parser_table)
    return Compilation(tokens, ast, generate_ir(ast))
