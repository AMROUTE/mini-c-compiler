from dataclasses import dataclass, field

from .model import RegularGrammar


type Edge = tuple[frozenset[str] | None, int]


@dataclass
class Nfa:
    edges: list[list[Edge]] = field(default_factory=list)

    def new_state(self) -> int:
        self.edges.append([])
        return len(self.edges) - 1

    def connect(self, source: int, target: int, characters: frozenset[str] | None = None) -> None:
        self.edges[source].append((characters, target))


@dataclass(frozen=True)
class Fragment:
    start: int
    end: int


def regular_grammar_fragment(grammar: RegularGrammar, nfa: Nfa) -> Fragment:
    """Convert each right-linear production to a chain ending at its target."""
    states = {name: nfa.new_state() for name in dict.fromkeys(rule.head for rule in grammar.productions)}
    end = nfa.new_state()
    for rule in grammar.productions:
        source = states[rule.head]
        target = end if rule.target is None else states[rule.target]
        for character in rule.text[:-1]:
            next_state = nfa.new_state()
            nfa.connect(source, next_state, frozenset({character}))
            source = next_state
        final_character = frozenset({rule.text[-1]}) if rule.text else None
        nfa.connect(source, target, final_character)
    return Fragment(states[grammar.start], end)


class ThompsonCompiler:
    """Read the rule's regular expression into Thompson fragments."""

    def __init__(self, pattern: str, nfa: Nfa) -> None:
        self.pattern = pattern
        self.nfa = nfa
        self.position = 0

    def compile(self) -> Fragment:
        result = self.alternation()
        if self.peek() is not None:
            raise ValueError(f"意外字符 {self.peek()!r}，位置 {self.position + 1}")
        return result

    def peek(self) -> str | None:
        if self.position == len(self.pattern):
            return None
        return self.pattern[self.position]

    def alternation(self) -> Fragment:
        result = self.concatenation()
        if self.peek() != "|":
            return result
        start, end = self.nfa.new_state(), self.nfa.new_state()
        self.nfa.connect(start, result.start)
        self.nfa.connect(result.end, end)
        while self.peek() == "|":
            self.position += 1
            alternative = self.concatenation()
            self.nfa.connect(start, alternative.start)
            self.nfa.connect(alternative.end, end)
        return Fragment(start, end)

    def concatenation(self) -> Fragment:
        if self.peek() in (None, "|", ")"):
            state = self.nfa.new_state()
            return Fragment(state, state)
        result = self.repetition()
        while self.peek() not in (None, "|", ")"):
            part = self.repetition()
            self.nfa.connect(result.end, part.start)
            result = Fragment(result.start, part.end)
        return result

    def repetition(self) -> Fragment:
        part = self.atom()
        operator = self.peek()
        if operator not in ("*", "+", "?"):
            return part
        self.position += 1
        start, end = self.nfa.new_state(), self.nfa.new_state()
        self.nfa.connect(start, part.start)
        self.nfa.connect(part.end, end)
        if operator in ("*", "?"):
            self.nfa.connect(start, end)
        if operator in ("*", "+"):
            self.nfa.connect(part.end, part.start)
        return Fragment(start, end)

    def atom(self) -> Fragment:
        current = self.peek()
        if current == "(":
            self.position += 1
            result = self.alternation()
            if self.peek() != ")":
                raise ValueError("缺少配对的右括号")
            self.position += 1
            return result
        if current in (None, "*", "+", "?", "]", ".", "^", "$", "{", "}"):
            raise ValueError(f"意外字符 {current!r}，位置 {self.position + 1}")

        characters = self.character_class() if current == "[" else frozenset({self.literal()})
        start, end = self.nfa.new_state(), self.nfa.new_state()
        self.nfa.connect(start, end, characters)
        return Fragment(start, end)

    def character_class(self) -> frozenset[str]:
        self.position += 1
        if self.peek() == "^":
            raise ValueError("字符类暂不支持取反")
        characters: set[str] = set()
        while self.peek() not in (None, "]"):
            first = self.literal()
            if self.peek() == "-" and self.pattern[self.position + 1:self.position + 2] != "]":
                self.position += 1
                last = self.literal()
                if first > last:
                    raise ValueError(f"无效字符范围 {first}-{last}")
                characters.update(map(chr, range(ord(first), ord(last) + 1)))
            else:
                characters.add(first)
        if self.peek() != "]" or not characters:
            raise ValueError("字符类为空或缺少右方括号")
        self.position += 1
        return frozenset(characters)

    def literal(self) -> str:
        character = self.peek()
        if character is None:
            raise ValueError("缺少字符")
        self.position += 1
        if character != "\\":
            return character
        escaped = self.peek()
        if escaped is None:
            raise ValueError("转义符后缺少字符")
        self.position += 1
        control_characters = {"n": "\n", "r": "\r", "t": "\t"}
        if escaped.isalpha() and escaped not in control_characters:
            raise ValueError(f"不支持的转义 \\{escaped}")
        return control_characters.get(escaped, escaped)
