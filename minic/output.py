"""将内存中的编译产物和分析表写为文本、JSON 或可折叠 HTML。"""

from dataclasses import asdict
from html import escape
import json
from pathlib import Path

from .lexer import LexerTable
from .model import AstNode, Grammar
from .parser import ParserTable
from .pipeline import Compilation


def render_node(node: AstNode) -> str:
    """递归生成树节点的 HTML，有子节点的节点可以展开或折叠。"""
    # 节点标签可能包含源程序中的字符，先转义再插入网页。
    label = escape(node.kind)
    if node.value is not None:
        label += f" <code>{escape(str(node.value))}</code>"
    if not node.children:
        return f"<li>{label}</li>"
    children = "".join(render_node(child) for child in node.children)
    return f"<li><details open><summary>{label}</summary><ul>{children}</ul></details></li>"


def write_outputs(compilation: Compilation, output_dir: Path) -> None:
    """保存 Token、AST 数据、可视化树和逐行的三地址指令。"""
    tokens = json.dumps([asdict(token) for token in compilation.tokens], ensure_ascii=False, indent=2)
    ast = json.dumps(asdict(compilation.ast), ensure_ascii=False, indent=2)
    tree = render_node(compilation.ast)
    html = (
        '<!doctype html>\n<html lang="zh-CN">\n'
        '<head><meta charset="utf-8"><title>mini-C AST</title></head>\n'
        f"<body><h1>mini-C AST</h1><ul>{tree}</ul></body>\n</html>\n"
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "tokens.json").write_text(tokens + "\n", encoding="utf-8")
    (output_dir / "ast.json").write_text(ast + "\n", encoding="utf-8")
    (output_dir / "ast.html").write_text(html, encoding="utf-8")
    (output_dir / "ir.txt").write_text(
        "".join(instruction + "\n" for instruction in compilation.instructions), encoding="utf-8"
    )


def write_tables(lexer: LexerTable, parser: ParserTable, grammar: Grammar, output_dir: Path) -> None:
    """保存可独立检查的 DFA 与 LR(1) 表，保持条目顺序稳定。"""
    # 将元组键展开为 JSON 记录。LR(1) 同时保存产生式，便于解释归约下标。
    dfa = {
        "start_state": lexer.start_state,
        "accepting": {
            state: {"kind": rule.kind, "skip": rule.skip}
            for state, rule in sorted(lexer.accepting.items())
        },
        "transitions": [
            {"state": state, "character": character, "target": target}
            for (state, character), target in sorted(lexer.transitions.items())
        ],
    }
    lr1 = {
        "start_state": parser.start_state,
        "start_symbol": grammar.start,
        "productions": [asdict(rule) for rule in grammar.productions],
        "actions": [
            {"state": state, "terminal": terminal, "action": action, "target": target}
            for (state, terminal), (action, target) in sorted(parser.actions.items())
        ],
        "gotos": [
            {"state": state, "nonterminal": nonterminal, "target": target}
            for (state, nonterminal), target in sorted(parser.gotos.items())
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, table in (("dfa.json", dfa), ("lr1.json", lr1)):
        (output_dir / filename).write_text(
            json.dumps(table, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
