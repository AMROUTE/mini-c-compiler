from dataclasses import dataclass

from .ir import generate_ir
from .lexer import generate_lexer, tokenize
from .model import AstNode, Grammar, LexRule, Token
from .parser import generate_parser, parse


@dataclass(frozen=True)
class Compilation:
    tokens: tuple[Token, ...]
    ast: AstNode
    instructions: tuple[str, ...]


def compile_source(source: str, lex_rules: tuple[LexRule, ...], grammar: Grammar) -> Compilation:
    lexer_table = generate_lexer(lex_rules)
    parser_table = generate_parser(grammar)
    tokens = tokenize(source, lexer_table)
    ast = parse(tokens, grammar, parser_table)
    return Compilation(tokens, ast, generate_ir(ast))
