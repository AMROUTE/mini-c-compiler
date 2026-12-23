"""由词法规则生成最小 DFA，再用该表扫描源文本。"""

from collections import defaultdict
from dataclasses import dataclass

from .model import EOF, LexRule, SourceError, Token
from .regex_nfa import Nfa, ThompsonCompiler, regular_grammar_fragment


@dataclass(frozen=True)
class LexerTable:
    """扫描器使用的稀疏转移表，缺失的转移表示当前匹配无法继续。"""

    start_state: int
    transitions: dict[tuple[int, str], int]
    accepting: dict[int, LexRule]


def generate_lexer(rules: tuple[LexRule, ...]) -> LexerTable:
    """先构造合并 NFA，再用子集法确定化，最后按 Token 类别最小化。"""
    nfa = Nfa()
    start = nfa.new_state()
    # 每条规则保留独立接受态，由统一起点沿 ε 边进入各个片段。
    # 序号越小，规则优先级越高。
    rule_by_state = {}
    for priority, rule in enumerate(rules):
        try:
            if isinstance(rule.pattern, str):
                fragment = ThompsonCompiler(rule.pattern, nfa).compile()
            else:
                fragment = regular_grammar_fragment(rule.pattern, nfa)
        except ValueError as error:
            raise ValueError(f"词法规则 {rule.kind}：{error}") from error
        nfa.connect(start, fragment.start)
        rule_by_state[fragment.end] = priority

    initial = epsilon_closure(nfa, {start})
    # 起始闭包可直接到达某个接受态时，该规则会匹配空串，扫描会失去前进保证。
    empty_rules = initial & rule_by_state.keys()
    if empty_rules:
        kinds = ", ".join(rules[index].kind for index in sorted(rule_by_state[state] for state in empty_rules))
        raise ValueError(f"词法规则不能接受空串：{kinds}")

    subsets = [initial]
    subset_ids = {initial: 0}
    transitions: dict[tuple[int, str], int] = {}
    accepting: dict[int, int] = {}
    # 一个 DFA 状态对应一组 NFA 状态。用原地增长的列表依次处理新发现的子集。
    for state, subset in enumerate(subsets):
        priorities = [rule_by_state[item] for item in subset if item in rule_by_state]
        if priorities:
            # 能到达多个规则终点说明它们匹配了同一段输入，按原规则顺序决定类别。
            accepting[state] = min(priorities)

        moves: dict[str, set[int]] = defaultdict(set)
        for item in subset:
            for characters, target in nfa.edges[item]:
                if characters is not None:
                    for character in characters:
                        moves[character].add(target)
        for character, destinations in sorted(moves.items()):
            # 先消耗一个字符，再补上从目标状态出发的所有 ε 转移。
            target_subset = epsilon_closure(nfa, destinations)
            if target_subset not in subset_ids:
                subset_ids[target_subset] = len(subsets)
                subsets.append(target_subset)
            transitions[state, character] = subset_ids[target_subset]

    return minimize_dfa(len(subsets), transitions, accepting, rules)


def epsilon_closure(nfa: Nfa, states: set[int]) -> frozenset[int]:
    """求零次或多次 ε 转移可到达的状态，用不可变集合标识 DFA 子集。"""
    closure = set(states)
    pending = list(states)
    while pending:
        for characters, target in nfa.edges[pending.pop()]:
            if characters is None and target not in closure:
                closure.add(target)
                pending.append(target)
    return frozenset(closure)


def minimize_dfa(
    state_count: int,
    transitions: dict[tuple[int, str], int],
    accepting: dict[int, int],
    rules: tuple[LexRule, ...],
) -> LexerTable:
    """细分等价状态分组，直到每组在各字符上的去向一致。"""
    # 将缺失的边暂时视为通往同一个拒绝状态，便于在完整字母表上比较各组。
    sink = state_count
    alphabet = sorted({character for _, character in transitions})
    states = range(state_count + 1)
    # 非接受态先放在同一组。接受态按获胜规则分组，以保留 Token 类别和跳过行为。
    groups = [accepting.get(state, -1) for state in states]
    while True:
        signatures: dict[tuple[int, ...], int] = {}
        refined = []
        for state in states:
            destinations = (groups[transitions.get((state, character), sink)] for character in alphabet)
            # 签名包含当前组，可在组内继续拆分，保留前面已分离的状态。
            signature = (groups[state], *destinations)
            refined.append(signatures.setdefault(signature, len(signatures)))
        if groups == refined:
            break
        groups = refined

    # 扫描器以缺失转移判断匹配结束，导出时省略进入拒绝状态的边。
    return LexerTable(
        start_state=groups[0],
        transitions={
            (groups[source], character): groups[target]
            for (source, character), target in transitions.items()
            if groups[target] != groups[sink]
        },
        accepting={groups[state]: rules[priority] for state, priority in accepting.items()},
    )


def tokenize(source: str, table: LexerTable) -> tuple[Token, ...]:
    """按最长匹配输出 Token，保留词素起点的位置，并在末尾追加 EOF。"""
    tokens: list[Token] = []
    start, line, column = 0, 1, 1
    while start < len(source):
        # cursor 用于试探，end 记录最近一次进入接受态之后的位置。
        # 试探进入非接受态后仍可能得到更长的 Token。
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

        # 试探失败时回到最后一个接受位置，多试探的字符留给下一轮。
        lexeme = source[start:end]
        if not accepted_rule.skip:
            tokens.append(Token(accepted_rule.kind, lexeme, line, column))

        # 只更新已接纳的字符。被跳过的空白也占位置，CRLF 合计一次换行。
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
