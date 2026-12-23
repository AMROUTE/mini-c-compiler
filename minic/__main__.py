"""提供规则检查、分析表导出和源程序编译三个命令行入口。"""

import argparse
from pathlib import Path
import sys

from .model import SourceError
from .output import write_outputs, write_tables
from .pipeline import compile_source, generate_tables
from .rules import load_rules


# 默认规则相对于项目目录查找，命令也可以从其他工作目录调用。
RULES_DIR = Path(__file__).resolve().parent.parent / "rules"


def main() -> int:
    """分派子命令，成功返回 0，文件、规则或源程序错误返回 2。"""
    parser = argparse.ArgumentParser(prog="python3.12 -m minic", description="mini-C 项目")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-inputs", help="检查规则文件的结构和符号引用")
    generate = commands.add_parser("generate", help="从规则文件生成并保存 DFA 与 LR(1) 分析表")
    compile_command = commands.add_parser("compile", help="构造分析器并编译源程序")
    for command in (check, generate, compile_command):
        command.add_argument("--lex-rules", type=Path, default=RULES_DIR / "lexer.json")
        command.add_argument("--grammar", type=Path, default=RULES_DIR / "grammar.json")
    generate.add_argument("--out-dir", type=Path, default=Path("build/tables"))
    compile_command.add_argument("source", type=Path, help="mini-C 源程序")
    compile_command.add_argument("--out-dir", type=Path, default=Path("build/minic"))
    args = parser.parse_args()

    try:
        rules, grammar = load_rules(args.lex_rules, args.grammar)
        # 两条命令只需要规则文件，编译分支才会读取源程序。
        if args.command == "check-inputs":
            print(f"规则可读取：{len(rules)} 条词法规则，{len(grammar.productions)} 条产生式")
            return 0
        if args.command == "generate":
            lexer_table, parser_table = generate_tables(rules, grammar)
            write_tables(lexer_table, parser_table, grammar, args.out_dir)
            print(f"分析表已写入 {args.out_dir}")
            return 0

        source = args.source.read_text(encoding="utf-8")
        compilation = compile_source(source, rules, grammar)
        write_outputs(compilation, args.out_dir)
    except SourceError as error:
        # SourceError 已包含行列号，此处加上文件路径，便于在终端定位。
        print(f"{args.source}:{error}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2

    print(f"编译结果已写入 {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
