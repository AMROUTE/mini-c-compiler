from collections import defaultdict
from dataclasses import dataclass

from .model import EOF, LexRule, SourceError, Token
from .regex_nfa import Nfa, ThompsonCompiler, regular_grammar_fragment


@dataclass(frozen=True)
class LexerTable:
    start_state: int
    transitions: dict[tuple[int, str], int]
    accepting: dict[int, LexRule]


def generate_lexer(rules: tuple[LexRule, ...]) -> LexerTable:
    """从有序词法规则构造最小 DFA，接受态保留获胜的规则。"""
    nfa = Nfa()
    start = nfa.new_state()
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
    empty_rules = initial & rule_by_state.keys()
    if empty_rules:
        kinds = ", ".join(rules[index].kind for index in sorted(rule_by_state[state] for state in empty_rules))
        raise ValueError(f"词法规则不能接受空串：{kinds}")

    subsets = [initial]
    subset_ids = {initial: 0}
    transitions: dict[tuple[int, str], int] = {}
    accepting: dict[int, int] = {}
    for state, subset in enumerate(subsets):
        priorities = [rule_by_state[item] for item in subset if item in rule_by_state]
        if priorities:
            accepting[state] = min(priorities)

        moves: dict[str, set[int]] = defaultdict(set)
        for item in subset:
            for characters, target in nfa.edges[item]:
                if characters is not None:
                    for character in characters:
                        moves[character].add(target)
        for character, destinations in sorted(moves.items()):
            target_subset = epsilon_closure(nfa, destinations)
            if target_subset not in subset_ids:
                subset_ids[target_subset] = len(subsets)
                subsets.append(target_subset)
            transitions[state, character] = subset_ids[target_subset]

    return minimize_dfa(len(subsets), transitions, accepting, rules)


def epsilon_closure(nfa: Nfa, states: set[int]) -> frozenset[int]:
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
    # Consider missing transitions equivalent to moving to a common rejecting state.
    sink = state_count
    alphabet = sorted({character for _, character in transitions})
    states = range(state_count + 1)
    groups = [accepting.get(state, -1) for state in states]
    while True:
        signatures: dict[tuple[int, ...], int] = {}
        refined = []
        for state in states:
            destinations = (groups[transitions.get((state, character), sink)] for character in alphabet)
            signature = (groups[state], *destinations)
            refined.append(signatures.setdefault(signature, len(signatures)))
        if groups == refined:
            break
        groups = refined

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
