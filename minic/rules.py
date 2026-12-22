import json
from pathlib import Path

from .model import EOF, Grammar, LexRule, Production, RegularGrammar, RegularProduction


def load_rules(lex_path: Path, grammar_path: Path) -> tuple[tuple[LexRule, ...], Grammar]:
    lexer_data = json.loads(lex_path.read_text(encoding="utf-8"))
    if not isinstance(lexer_data, list) or not lexer_data:
        raise ValueError(f"{lex_path}：词法规则必须是非空 JSON 数组")

    lex_rules = []
    kinds = {EOF}
    for index, entry in enumerate(lexer_data, start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"{lex_path}：第 {index} 条词法规则必须是对象")
        kind = entry.get("kind")
        skip = entry.get("skip", False)
        if not isinstance(kind, str) or not kind or kind in kinds:
            raise ValueError(f"{lex_path}：第 {index} 条规则的 Token 类别为空、重复或保留")
        try:
            pattern = load_lex_pattern(entry)
            if not isinstance(skip, bool):
                raise ValueError("skip 应为布尔值")
        except ValueError as error:
            raise ValueError(f"{lex_path}：词法规则 {kind}：{error}") from error
        kinds.add(kind)
        lex_rules.append(LexRule(kind, pattern, skip))

    grammar_data = json.loads(grammar_path.read_text(encoding="utf-8"))
    if not isinstance(grammar_data, dict):
        raise ValueError(f"{grammar_path}：语法规则必须是 JSON 对象")
    start = grammar_data.get("start")
    entries = grammar_data.get("productions")
    if not isinstance(start, str) or not isinstance(entries, list) or not entries:
        raise ValueError(f"{grammar_path}：需要 start 和非空的 productions 数组")

    productions = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"{grammar_path}：第 {index} 条产生式必须是对象")
        head = entry.get("head")
        body = entry.get("body")
        if (
            not isinstance(head, str)
            or not head
            or not isinstance(body, list)
            or any(not isinstance(symbol, str) or not symbol for symbol in body)
        ):
            raise ValueError(f"{grammar_path}：第 {index} 条产生式需要 head 和符号数组 body")
        productions.append(Production(head, tuple(body)))

    nonterminals = {production.head for production in productions}
    if start not in nonterminals:
        raise ValueError(f"{grammar_path}：未定义开始符号 {start!r}")
    collisions = nonterminals & kinds
    if collisions:
        names = ", ".join(sorted(collisions))
        raise ValueError(f"{grammar_path}：非终结符与 Token 类别重名：{names}")
    terminals = {rule.kind for rule in lex_rules if not rule.skip}
    for production in productions:
        unknown = set(production.body) - nonterminals - terminals
        if unknown:
            names = ", ".join(sorted(unknown))
            raise ValueError(f"{grammar_path}：{production.head} 使用了未定义或不可见的符号：{names}")

    return tuple(lex_rules), Grammar(start, tuple(productions))


def load_lex_pattern(entry: dict[str, object]) -> str | RegularGrammar:
    if ("pattern" in entry) == ("grammar" in entry):
        raise ValueError("需要提供 pattern 或 grammar 中的一项")
    if "pattern" in entry:
        pattern = entry["pattern"]
        if not isinstance(pattern, str) or not pattern:
            raise ValueError("pattern 必须是非空正则字符串")
        return pattern

    grammar = entry["grammar"]
    if not isinstance(grammar, dict):
        raise ValueError("grammar 必须是 JSON 对象")
    start = grammar.get("start")
    entries = grammar.get("productions")
    if not isinstance(start, str) or not start or not isinstance(entries, list) or not entries:
        raise ValueError("grammar 需要非空的 start 和 productions")

    productions = []
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("右线性产生式必须是 JSON 对象")
        head, text, target = item.get("head"), item.get("text"), item.get("target")
        if not isinstance(head, str) or not head or not isinstance(text, str):
            raise ValueError("右线性产生式需要 head 和字符串 text")
        if target is not None and (not isinstance(target, str) or not target):
            raise ValueError("target 必须是非空的非终结符名称")
        productions.append(RegularProduction(head, text, target))
    return RegularGrammar(start, tuple(productions))
