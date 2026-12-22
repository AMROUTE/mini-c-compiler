import argparse
from pathlib import Path
import sys

from .model import SourceError
from .output import write_outputs
from .pipeline import compile_source
from .rules import load_rules


RULES_DIR = Path(__file__).resolve().parent.parent / "rules"


def main() -> int:
    parser = argparse.ArgumentParser(prog="python3.12 -m minic", description="mini-C 项目")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-inputs", help="检查规则文件的结构和符号引用")
    compile_command = commands.add_parser("compile", help="构造分析器并编译源程序")
    for command in (check, compile_command):
        command.add_argument("--lex-rules", type=Path, default=RULES_DIR / "lexer.json")
        command.add_argument("--grammar", type=Path, default=RULES_DIR / "grammar.json")
    compile_command.add_argument("source", type=Path, help="mini-C 源程序")
    compile_command.add_argument("--out-dir", type=Path, default=Path("build/minic"))
    args = parser.parse_args()

    try:
        rules, grammar = load_rules(args.lex_rules, args.grammar)
        if args.command == "check-inputs":
            print(f"规则可读取：{len(rules)} 条词法规则，{len(grammar.productions)} 条产生式")
            return 0

        source = args.source.read_text(encoding="utf-8")
        compilation = compile_source(source, rules, grammar)
        write_outputs(compilation, args.out_dir)
    except SourceError as error:
        print(f"{args.source}:{error}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    except NotImplementedError as error:
        print(f"编译流程待实现：{error}", file=sys.stderr)
        return 3

    print(f"编译结果已写入 {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
