"""默认展示完整编译；--trace 跟踪编译；--errors 演示错误；--review 复盘亮点与不足。"""
import argparse
from dataclasses import asdict
import inspect
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path("examples/full_demo.mc")
FULL_LEXER = Path("rules/full_lexer.json")
FULL_GRAMMAR = Path("rules/full_grammar.json")
RULES = ["--lex-rules", str(FULL_LEXER), "--grammar", str(FULL_GRAMMAR)]


def show(title):
    if "--auto" not in sys.argv:
        input("按回车展示" + title + " … ")
        print("\033[2J\033[H", end="")
    print("▶ " + title + "\n", flush=True)


def run(*args):
    print("python -m minic", *args, flush=True)
    subprocess.run([sys.executable, "-m", "minic", *args], cwd=ROOT, check=True)


def tree(node, depth=0):
    value = node["value"]
    print("  " * depth + node["kind"] + ("" if value is None else "  " + str(value)))
    for child in node["children"]:
        tree(child, depth + 1)


def demo_trace(minimal):
    """跟踪项目真实的编译函数，仅显示选定语句附近的分析动作。"""
    sys.path.insert(0, str(ROOT))
    from minic.pipeline import compile_source, generate_tables, tokenize, parse, generate_ir
    from minic.rules import load_rules

    sample = Path("examples/minimal.mc") if minimal else SOURCE
    prefix = "" if minimal else "full_"
    lex = ROOT / "rules" / f"{prefix}lexer.json"
    grammar_file = ROOT / "rules" / f"{prefix}grammar.json"
    source = (ROOT / sample).read_text(encoding="utf-8")
    lex_rules, grammar = load_rules(lex, grammar_file)
    focus = 1 if minimal else 5

    show(f"1/6  源程序和编译入口  ·  {sample}")
    for number, line in enumerate(source.splitlines(), 1):
        print("→" if number == focus else " ", f"{number:2}  {line}")
    print(f"\n{lex.name}：{len(lex_rules)} 条词法规则，{grammar_file.name}：{len(grammar.productions)} 条产生式")
    print("\nminic/pipeline.py")
    print(inspect.getsource(compile_source))

    def code(func, *patterns):
        lines, first = inspect.getsourcelines(func)
        print(f"minic/{Path(inspect.getfile(func)).name}  ·  {func.__name__}()")
        for number, line in enumerate(lines, first):
            if any(pattern in line for pattern in patterns):
                print(f"{number:3}  {line.strip()}")
        print()

    show("2/6  生成分析表")
    code(generate_tables, "return ")
    lexer_table, parser_table = generate_tables(lex_rules, grammar)
    states = {lexer_table.start_state}
    for (state, _), target in lexer_table.transitions.items():
        states.update((state, target))
    print(f"lexer_table：{len(states)} 个 DFA 状态，{len(lexer_table.transitions)} 条字符转移")
    print(f"parser_table：{len(parser_table.actions)} 个 ACTION 表项，{len(parser_table.gotos)} 个 GOTO 表项")
    print("建表只用规则。下一步才开始读取源程序的字符。")

    show("3/6  从字符到 Token")
    code(tokenize, "target =", "cursor +=", "end, accepted_rule =", "lexeme = source")
    tokens = tokenize(source, lexer_table)
    print(f"tokens 共 {len(tokens)} 项（含 EOF），下面只看第 {focus} 行：")
    for index, token in enumerate(tokens):
        if token.line == focus:
            print(f"tokens[{index:2}]   {token.kind:10} {token.lexeme!r:10} 第 {token.line} 行第 {token.column} 列")
    # 用同一张 DFA 表回放一个词素，展示每读一个字符后的候选规则。
    word = next(t for t in tokens if t.line == focus and t.lexeme == ("int" if minimal else "<="))
    state = lexer_table.start_state
    print(f"\n回放 {word.lexeme!r} 的扫描过程，起点状态为 {state}（下标相对词首）：")
    for cursor, char in enumerate(word.lexeme, 1):
        state = lexer_table.transitions[state, char]
        rule = lexer_table.accepting.get(state)
        if rule is not None:
            end, accepted_rule = cursor, rule
        print(f"读入 {char!r}  state={state}  cursor={cursor}  end={end}  accepted_rule={accepted_rule.kind}")

    show("4/6  LR(1) 查表与状态栈变化")
    code(parse, "entry = table.actions", "cursor += 1", "values.append(reduce_production", "state_stack.append(table.gotos")
    print("动作执行前的状态栈（… 表示只显示栈顶四项）。归约时 Token 下标 cursor 保持不变。")
    # 在 parse 查表后读取真实的局部变量，避免在演示里重新实现分析算法。
    lines, first = inspect.getsourcelines(parse)
    breakpoint_line = next(i for i, line in enumerate(lines, first) if line.strip() == "if entry is None:")

    def trace_action(frame, event, arg):
        if event == "line" and frame.f_lineno == breakpoint_line:
            v = frame.f_locals
            token = v["token"]
            if token.line == focus and v["entry"] is not None:
                action, target = v["entry"]
                if action == "reduce":
                    rule = grammar.productions[target]
                    detail = f"归约 r{target}  {rule.head} → {' '.join(rule.body) or 'ε'}"
                elif action == "shift":
                    detail = f"移进 s{target}"
                else:
                    detail = "接受"
                stack = v["state_stack"]
                visible = "… " + str(stack[-4:]) if len(stack) > 6 else str(stack)
                print(f"cursor={v['cursor']:2}  {token.lexeme!r:7}  {visible:23}  {detail}")
        return trace_action

    def trace_call(frame, event, arg):
        if frame.f_code is parse.__code__:
            return trace_action

    previous = sys.gettrace()
    try:
        sys.settrace(trace_call)
        ast = parse(tokens, grammar, parser_table)
    finally:
        sys.settrace(previous)

    show("5/6  归约后构建的抽象语法树")
    code(compile_source, "ast = parse(")
    tree(asdict(ast))
    print("\n" + ("观察 Integer 1：数字词素已经转换为整数。" if minimal else
                  "观察 If 下的 Binary <=：左边是变量 n，右边是整数 2。"))

    show("6/6  遍历语法树，生成三地址代码")
    code(generate_ir, "builder =", "builder.statement", "return tuple")
    instructions = generate_ir(ast)
    for i, instruction in enumerate(instructions):
        print(f"instructions[{i:2}]  {instruction}")
    print("\n这些是编译时生成的指令。read 的输入和变量的运行时取值要在执行时确定。")


def demo_review(folder):
    """用可复查的编译结果区分已实现的功能和计划中的改进。"""
    sys.path.insert(0, str(ROOT))
    from minic.model import SourceError
    from minic.pipeline import compile_source
    from minic.rules import load_rules

    show("1/3  规则驱动：同一份源码，换一条词法规则")
    source = "int x = 1;\nprint(x);"
    print(source)
    lexer = ROOT / "rules/lexer.json"
    grammar = ROOT / "rules/grammar.json"
    try:
        compile_source(source, *load_rules(lexer, grammar))
    except SourceError as error:
        print("原规则：", error)
    rules = json.loads(lexer.read_text(encoding="utf-8"))
    keyword = next(rule for rule in rules if rule["kind"] == "WRITE")
    print(f"只修改规则副本：WRITE 匹配的单词从 {keyword['pattern']} 改为 print")
    keyword["pattern"] = "print"
    revised = folder / "lexer.json"
    revised.write_text(json.dumps(rules), encoding="utf-8")
    result = compile_source(source, *load_rules(revised, grammar))
    print("重新建表后：", next(t for t in result.tokens if t.lexeme == "print"))
    print(*result.instructions, sep="\n")
    print("这里复用了 WRITE 的语义。新增语句还需要配套的建树和代码生成逻辑。")

    show("2/3  作用域：退出内层代码块后，x 指向谁？")
    full_rules = load_rules(ROOT / FULL_LEXER, ROOT / FULL_GRAMMAR)
    source = "int x = 1;\n{ int x = 2; write(x); }\nwrite(x);"
    print(source, "\n\n生成的三地址代码：", sep="")
    print(*compile_source(source, *full_rules).instructions, sep="\n")
    print("内层输出引用局部变量，离开代码块后恢复外层绑定。")

    show("3/3  当前不足：没有声明的变量能通过编译吗？")
    source = "write(x);"
    print(source)
    result = compile_source(source, *full_rules)
    print("当前生成的指令：", *result.instructions)
    print("改进计划：在建树后、生成指令前检查声明，定位到第 1 行第 7 列的 x。")
    print("验收：拒绝未声明引用，同时保留上一页合法的内层同名声明。")


def demo_errors(folder):
    cases = [
        ("非法字符", "invalid_character.mc", "1:9: 词法错误", "@", "1",
         "扫描器无法识别 @。把它换成数字 1。"),
        ("声明缺少分号", "missing_semicolon.mc", "2:1: 语法错误", "1\n", "1;\n",
         "读到第 2 行的 write 才发现语句接不下去。回到第 1 行末尾补分号。"),
        ("连续比较", "chained_comparison.mc", "1:13: 语法错误", "1 < 2 < 3", "1 < 2",
         "当前文法只允许一次关系比较。这里保留第一个比较，删去第二个比较。"),
    ]
    for title, filename, location, old, new, explanation in cases:
        source = Path("tests/fixtures") / filename
        original = (ROOT / source).read_text(encoding="utf-8")
        show(title)
        for line, content in enumerate(original.splitlines(), 1):
            print(f"{line:2}  {content}")
        # 翻译失败是预期结果，但规则文件缺失等异常不能当成成功演示。
        result = subprocess.run(
            [sys.executable, "-m", "minic", "compile", str(source), *RULES,
             "--out-dir", str(folder / "failed")],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        print(result.stderr.strip())
        if result.returncode != 2 or f"{source}:{location}" not in result.stderr:
            raise RuntimeError(f"{filename} 未得到预期诊断：{location}")
        print(explanation)
        show("修复后重新编译")
        fixed = folder / filename
        fixed.write_text(original.replace(old, new, 1), encoding="utf-8")
        print(fixed.read_text(encoding="utf-8"), flush=True)
        output = folder / fixed.stem
        run("compile", str(fixed), *RULES, "--out-dir", str(output))
        print((output / "ir.txt").read_text(encoding="utf-8"))


def demo(folder):
    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    show("源程序")
    for i, line in enumerate((ROOT / SOURCE).read_text().splitlines(), 1):
        print(f"{i:2}  {line}")
    show("生成器与分析表")
    run("generate", *RULES, "--out-dir", str(folder))
    dfa, lr = read("dfa.json"), read("lr1.json")
    states = {dfa["start_state"]}
    for edge in dfa["transitions"]:
        states.update([edge["state"], edge["target"]])
    print("DFA 状态数", len(states), "   LR(1) 动作涉及的状态数", len({a["state"] for a in lr["actions"]}))
    print("DFA 转移示例", next(e for e in dfa["transitions"] if e["state"] == dfa["start_state"] and e["character"] == "<"))
    print("ACTION 示例", lr["actions"][0])
    print("GOTO 示例", lr["gotos"][0])
    show("编译与单词内部表达")
    run("compile", str(SOURCE), *RULES, "--out-dir", str(folder))
    tokens = read("tokens.json")
    print("共", len(tokens), "个 Token（含 EOF）。第 5 行的原始记录：")
    for token in tokens:
        if token["line"] == 5:
            print(token)
    show("抽象语法树（ast.html）")
    tree(read("ast.json"))
    if "--auto" not in sys.argv:
        # 临时目录在演示结束时清理，保留本次生成的网页，方便答辩时刷新或回看。
        page = ROOT / "build" / "defense" / "ast.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        copyfile(folder / "ast.html", page)
        print(f"可视化语法树：{page}", flush=True)
        try:
            opened = webbrowser.open_new_tab(page.as_uri())
        except (webbrowser.Error, OSError):
            opened = False
        if not opened:
            print("浏览器未能自动打开，请手动打开上方文件，或直接讲解终端中的树。")
        print("讲完语法树后，切回本终端再按回车。")
    show("三地址代码（ir.txt）")
    print((folder / "ir.txt").read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--errors", action="store_true", help="展示三个错误案例与修复")
    mode.add_argument("--trace", action="store_true", help="分六步展示源代码、变量和中间结果")
    mode.add_argument("--review", action="store_true", help="展示项目亮点、局限和改进方向")
    parser.add_argument("--minimal", action="store_true", help="配合 --trace 使用最小样例")
    parser.add_argument("--auto", action="store_true", help="连续执行，不打开浏览器")
    args = parser.parse_args()
    if args.minimal and not args.trace:
        parser.error("--minimal 需要与 --trace 一起使用")
    if args.trace:
        demo_trace(args.minimal)
        sys.exit(0)
    (ROOT / "build").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ROOT / "build", prefix="live-") as sandbox:
        # PyCharm 可能从 docs 启动，子进程和本脚本统一使用同一绝对路径。
        if args.review:
            demo_review(Path(sandbox))
        elif args.errors:
            demo_errors(Path(sandbox))
        else:
            demo(Path(sandbox))

