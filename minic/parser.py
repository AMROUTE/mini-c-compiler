"""构造规范 LR(1) 分析表，并用状态栈和语义值栈分析 Token 序列。"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from .ast_builder import SemanticValue, make_node, reduce_production
from .model import EOF, AstNode, Grammar, Production, SourceError, Token


# ACTION 的参数分别是移进目标状态、归约产生式下标或接受时的 None。
type Action = tuple[Literal["shift", "reduce", "accept"], int | None]
# LR(1) 项目由产生式下标、圆点位置和向前看终结符组成。
type Item = tuple[int, int, str]


@dataclass(frozen=True)
class ParserTable:
    """ACTION 用当前状态和终结符查动作，GOTO 用状态和非终结符查目标状态。"""

    start_state: int
    actions: dict[tuple[int, str], Action]
    gotos: dict[tuple[int, str], int]


def generate_parser(grammar: Grammar) -> ParserTable:
    """根据文法构造 LR(1) 的 ACTION 和 GOTO 表。"""
    # 把扩充产生式 S' → S 放到最后，保留原文法中的归约编号。
    symbols = {symbol for rule in grammar.productions for symbol in (rule.head, *rule.body)}
    augmented = grammar.start + "'"
    while augmented in symbols:
        augmented += "'"
    productions = (*grammar.productions, Production(augmented, (grammar.start,)))
    augmented_index = len(grammar.productions)
    by_head: dict[str, list[int]] = defaultdict(list)
    for index, rule in enumerate(productions):
        by_head[rule.head].append(index)

    # 反复传播 FIRST，直到所有非终结符的集合稳定。用 None 记录可推出 ε。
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
    # 从初始闭包出发，按完整项目集去重。向前看符号是项目集身份的一部分。
    for state, items in enumerate(states):
        moves: dict[str, set[Item]] = defaultdict(set)
        for index, dot, lookahead in items:
            body = productions[index].body
            if dot < len(body):
                moves[body[dot]].add((index, dot + 1, lookahead))
            elif index == augmented_index:
                candidates[state, EOF].add(("accept", None))
            else:
                # 圆点到达末尾时，归约只填写该项目对应的向前看符号。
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

    # 收集完同一表项的候选动作后统一处理冲突，避免遍历顺序影响结果。
    actions = {
        key: select_action(*key, choices, productions, states[key[0]])
        for key, choices in sorted(candidates.items())
    }
    return ParserTable(0, actions, gotos)


def first_of_sequence(
    symbols: tuple[str, ...], first: dict[str, set[str | None]]
) -> set[str | None]:
    """求符号串的 FIRST，只有整个符号串都可为空时才含 None。"""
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
    """补齐圆点后非终结符的项目，直到找不到新的可推导项目。"""
    items = set(kernel)
    pending = list(kernel)
    while pending:
        index, dot, lookahead = pending.pop()
        body = productions[index].body
        if dot == len(body) or body[dot] not in by_head:
            continue
        # 对 [A → α·Bβ, a]，B 的新项目分别取 FIRST(βa) 中的终结符。
        # 当 β 可为空时，外层的向前看符号 a 会继续传入。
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
    """选定一个 ACTION 表项，并给出带状态和符号的冲突诊断。"""
    if len(choices) == 1:
        return next(iter(choices))

    # 只处理 mini-C 中短 if 的归约与长 if 的 else 移进冲突。
    # 选择移进会继续正在分析的内层 if，使 else 绑定最近的未匹配分支。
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

    # 初始状态常驻栈底。其余每个状态都对应一个已读符号的语义值。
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

        # 归约取出产生式右部的状态和语义值，再用左部查 GOTO。当前 Token 继续参与查表。
        production = grammar.productions[target]
        count = len(production.body)
        # Python 的 [-0:] 会切到整个列表，ε 产生式需要单独处理。
        rhs_values = values[-count:] if count else []
        if count:
            del state_stack[-count:]
            del values[-count:]
        values.append(reduce_production(production, rhs_values))
        state_stack.append(table.gotos[state_stack[-1], production.head])
