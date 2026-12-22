from dataclasses import dataclass

from .model import EOF, LexRule, SourceError, Token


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
    tokens: list[Token] = []
    start, line, column = 0, 1, 1
    while start < len(source):
        state, cursor = table.start_state, start
        end = start
        accepted_rule = None
        while cursor < len(source):
            target = table.transitions.get((state, source[cursor]))
            if target is None:
                break
            state = target
            cursor += 1
            rule = table.accepting.get(state)
            if rule is not None:
                end, accepted_rule = cursor, rule

        if accepted_rule is None:
            raise SourceError("词法", line, column, f"无法识别字符 {source[start]!r}")

        lexeme = source[start:end]
        if not accepted_rule.skip:
            tokens.append(Token(accepted_rule.kind, lexeme, line, column))

        for offset in range(start, end):
            character = source[offset]
            if character == "\r":
                line, column = line + 1, 1
            elif character == "\n":
                if offset == 0 or source[offset - 1] != "\r":
                    line += 1
                column = 1
            else:
                column += 1
        start = end

    tokens.append(Token(EOF, "", line, column))
    return tuple(tokens)
