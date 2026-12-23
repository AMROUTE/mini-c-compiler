"""将正则表达式和右线性文法转换成共享 NFA 上的状态片段。"""

from dataclasses import dataclass, field

from .model import RegularGrammar


# 边保存可消耗的字符集合与目标状态。字符集合为 None 时表示 ε 边。
type Edge = tuple[frozenset[str] | None, int]


@dataclass
class Nfa:
    """以状态编号为下标保存出边的邻接表。"""

    edges: list[list[Edge]] = field(default_factory=list)

    def new_state(self) -> int:
        self.edges.append([])
        return len(self.edges) - 1

    def connect(self, source: int, target: int, characters: frozenset[str] | None = None) -> None:
        self.edges[source].append((characters, target))


@dataclass(frozen=True)
class Fragment:
    """共享 NFA 上某个模式的入口和终点，可通过 ε 边与其他片段组合。"""

    start: int
    end: int


def regular_grammar_fragment(grammar: RegularGrammar, nfa: Nfa) -> Fragment:
    """每个非终结符对应一个状态，将产生式 A → wB 展开为消耗 w 的路径。"""
    states = {name: nfa.new_state() for name in dict.fromkeys(rule.head for rule in grammar.productions)}
    end = nfa.new_state()
    for rule in grammar.productions:
        source = states[rule.head]
        # 省略右部非终结符时进入共同终点，空文本使用 ε 边。
        target = end if rule.target is None else states[rule.target]
        for character in rule.text[:-1]:
            next_state = nfa.new_state()
            nfa.connect(source, next_state, frozenset({character}))
            source = next_state
        final_character = frozenset({rule.text[-1]}) if rule.text else None
        nfa.connect(source, target, final_character)
    return Fragment(states[grammar.start], end)


class ThompsonCompiler:
    """递归下降读取正则，按选择、连接、重复、原子的层次构造 Thompson 片段。"""

    def __init__(self, pattern: str, nfa: Nfa) -> None:
        self.pattern = pattern
        self.nfa = nfa
        self.position = 0

    def compile(self) -> Fragment:
        """从最低优先级开始解析，要求整个模式恰好被读完。"""
        result = self.alternation()
        if self.peek() is not None:
            raise ValueError(f"意外字符 {self.peek()!r}，位置 {self.position + 1}")
        return result

    def peek(self) -> str | None:
        if self.position == len(self.pattern):
            return None
        return self.pattern[self.position]

    def alternation(self) -> Fragment:
        """用新的起点和终点把竖线两侧的分支并联起来。"""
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
        """用 ε 边顺序连接相邻片段，遇到分支或组边界时结束。"""
        if self.peek() in (None, "|", ")"):
            # 空分支用起点与终点相同的片段表示。
            state = self.nfa.new_state()
            return Fragment(state, state)
        result = self.repetition()
        while self.peek() not in (None, "|", ")"):
            part = self.repetition()
            self.nfa.connect(result.end, part.start)
            result = Fragment(result.start, part.end)
        return result

    def repetition(self) -> Fragment:
        """给原子添加可跳过的边或返回原子起点的边，以实现后缀量词。"""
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
        """解析一个括号组，或生成一条可匹配单字符的边。"""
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
        """把字符类展开为字符集合，同一条 NFA 边可以匹配其中任一字符。"""
        self.position += 1
        if self.peek() == "^":
            raise ValueError("字符类暂不支持取反")
        characters: set[str] = set()
        while self.peek() not in (None, "]"):
            first = self.literal()
            # 紧贴右方括号的连字符按普通字符处理。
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
        """读取一个实际字符，转换换行、回车、制表或标点转义。"""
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
