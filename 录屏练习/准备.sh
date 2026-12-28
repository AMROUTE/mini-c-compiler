# 在项目根目录的 zsh 或 bash 中执行 source 录屏练习/准备.sh 。
# 这里仅缩短命令；修改规则和切换测试输入均由演示者完成。
mc() {
    local source_file="录屏练习/$1.mc"
    local dest
    mkdir -p build/recording || return 1
    dest=$(mktemp -d build/recording/run-XXXXXX) || return 1
    cat -n "$source_file" || return 1
    .venv/bin/python -m minic compile "$source_file" --lex-rules 录屏练习/lexer.json --grammar 录屏练习/grammar.json --out-dir "$dest" || return $?
    printf '\n三地址代码\n'
    cat "$dest/ir.txt"
    if [ "$1" = split ]; then
        .venv/bin/python - "$dest" <<'PY'
import json
from pathlib import Path
import sys
folder = Path(sys.argv[1])
tokens = json.loads((folder / "tokens.json").read_text())
print("\n单词内部表达（类别，原文）")
for line in sorted({t["line"] for t in tokens}):
    print(line, " ".join(f"({t['kind']}, {t['lexeme']})" for t in tokens if t["line"] == line))
print("\n抽象语法树")
def visit(node, indent=""):
    print(indent + node["kind"], node["value"] if node["value"] is not None else "")
    for child in node["children"]:
        visit(child, indent + "  ")
visit(json.loads((folder / "ast.json").read_text()))
PY
    fi
}
tables() {
    .venv/bin/python -m minic generate --lex-rules 录屏练习/lexer.json --grammar 录屏练习/grammar.json --out-dir build/recording/tables || return $?
    ls build/recording/tables
}
resetdemo() {
    cp rules/lexer.json 录屏练习/lexer.json && cp rules/grammar.json 录屏练习/grammar.json
}
