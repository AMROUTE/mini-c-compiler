from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from .ast_builder import SemanticValue, make_node, reduce_production
from .model import EOF, AstNode, Grammar, Production, SourceError, Token


type Action = tuple[Literal["shift", "reduce", "accept"], int | None]
type Item = tuple[int, int, str]


@dataclass(frozen=True)
class ParserTable:
    start_state: int
    actions: dict[tuple[int, str], Action]
    gotos: dict[tuple[int, str], int]


def generate_parser(grammar: Grammar) -> ParserTable:
    """根据文法构造 LR(1) 的 ACTION 和 GOTO 表。"""
    symbols = {symbol for rule in grammar.productions for symbol in (rule.head, *rule.body)}
    augmented = grammar.start + "'"
    while augmented in symbols:
        augmented += "'"
    productions = (*grammar.productions, Production(augmented, (grammar.start,)))
    augmented_index = len(grammar.productions)
    by_head: dict[str, list[int]] = defaultdict(list)
    for index, rule in enumerate(productions):
        by_head[rule.head].append(index)

    first = {head: set() for head in by_head}
    changed = True
    while changed:
        changed = False
        for rule in productions:
            possible = first_of_sequence(rule.body, first)
            if not possible <= first[rule.head]:
                first[rule.head].update(possible)
                changed = True

    initial = closure({(augmented_index, 0, EOF)}, productions, by_head, first)
    states = [initial]
    state_ids = {initial: 0}
    candidates: dict[tuple[int, str], set[Action]] = defaultdict(set)
    gotos: dict[tuple[int, str], int] = {}
    for state, items in enumerate(states):
        moves: dict[str, set[Item]] = defaultdict(set)
        for index, dot, lookahead in items:
            body = productions[index].body
            if dot < len(body):
                moves[body[dot]].add((index, dot + 1, lookahead))
            elif index == augmented_index:
                candidates[state, EOF].add(("accept", None))
            else:
                candidates[state, lookahead].add(("reduce", index))

        for symbol, shifted in sorted(moves.items()):
            target_items = closure(shifted, productions, by_head, first)
            if target_items not in state_ids:
                state_ids[target_items] = len(states)
                states.append(target_items)
            target = state_ids[target_items]
            if symbol in by_head:
                gotos[state, symbol] = target
            else:
                candidates[state, symbol].add(("shift", target))

    actions = {
        key: select_action(*key, choices, productions, states[key[0]])
        for key, choices in sorted(candidates.items())
    }
    return ParserTable(0, actions, gotos)


def first_of_sequence(
    symbols: tuple[str, ...], first: dict[str, set[str | None]]
) -> set[str | None]:
    result: set[str | None] = set()
    for symbol in symbols:
        current = first.get(symbol, {symbol})
        result.update(current - {None})
        if None not in current:
            return result
    result.add(None)
    return result


def closure(
    kernel: set[Item],
    productions: tuple[Production, ...],
    by_head: dict[str, list[int]],
    first: dict[str, set[str | None]],
) -> frozenset[Item]:
    items = set(kernel)
    pending = list(kernel)
    while pending:
        index, dot, lookahead = pending.pop()
        body = productions[index].body
        if dot == len(body) or body[dot] not in by_head:
            continue
        next_symbols = first_of_sequence((*body[dot + 1:], lookahead), first)
        for next_index in by_head[body[dot]]:
            for terminal in next_symbols:
                assert terminal is not None
                item = (next_index, 0, terminal)
                if item not in items:
                    items.add(item)
                    pending.append(item)
    return frozenset(items)


def select_action(
    state: int,
    symbol: str,
    choices: set[Action],
    productions: tuple[Production, ...],
    items: frozenset[Item],
) -> Action:
    if len(choices) == 1:
        return next(iter(choices))

    short_if = ("IF", "LPAREN", "Expr", "RPAREN", "Statement")
    if symbol == "ELSE" and len(choices) == 2:
        reduction = next((index for action, index in choices if action == "reduce"), None)
        shift = next((choice for choice in choices if choice[0] == "shift"), None)
        if reduction is not None and shift is not None and productions[reduction] == Production("IfStmt", short_if):
            long_if = Production("IfStmt", (*short_if, "ELSE", "Statement"))
            if any(dot == len(short_if) and productions[index] == long_if for index, dot, _ in items):
                return shift

    alternatives = ", ".join(f"{action} {index}" for action, index in sorted(choices))
    raise ValueError(f"LR(1) 建表冲突，状态 {state}，向前看符号 {symbol}：{alternatives}")


def parse(tokens: tuple[Token, ...], grammar: Grammar, table: ParserTable) -> AstNode:
    """运行 LR 分析，用归约动作构造 AST。"""
    if not tokens or tokens[-1].kind != EOF:
        raise ValueError("Token 序列需要以 EOF 结束")

    state_stack = [table.start_state]
    values: list[SemanticValue] = []
    cursor = 0
    while True:
        token = tokens[cursor]
        state = state_stack[-1]
        entry = table.actions.get((state, token.kind))
        if entry is None:
            expected = sorted(symbol for item_state, symbol in table.actions if item_state == state)
            found = repr(token.lexeme) if token.kind != EOF else "文件结束"
            hint = f"，期望 {', '.join(expected)}" if expected else ""
            raise SourceError("语法", token.line, token.column, f"遇到 {found}{hint}")

        action, target = entry
        if action == "accept":
            return make_node(values[-1])
        assert target is not None
        if action == "shift":
            state_stack.append(target)
            values.append(token)
            cursor += 1
            continue

        production = grammar.productions[target]
        count = len(production.body)
        rhs_values = values[-count:] if count else []
        if count:
            del state_stack[-count:]
            del values[-count:]
        values.append(reduce_production(production, rhs_values))
        state_stack.append(table.gotos[state_stack[-1], production.head])
