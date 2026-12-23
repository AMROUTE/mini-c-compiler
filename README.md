# mini-C 编译器课程项目

用 Python 3.12 和标准库实现。先用两条语句跑通「规则文件 → 分析表 → Token → AST → 三地址代码」，再扩展到课程附录的 mini-C 文法。

## 项目计划表

按单人开发安排。先做最小编译流程，再扩展到完整 mini-C，最后用实测结果定稿。课程确认和版本记录从开工时同步推进。课程要求核心算法由学生自主实现。仓库中的参考实现及其来源见文末的 GenAI 使用记录。

| 编号 | 阶段 | 要做的事 | 完成标准 | 状态 |
| --- | --- | --- | --- | --- |
| 01 | 开工准备 | 搭建 Python 3.12 项目、命令行和输出层，准备两套规则及样例 | 两套规则检查通过，4 项骨架测试通过 | 已完成 |
| 02 | 开工准备 | 向教师或助教确认单人提交、过程佐证和词法规则输入格式 | 确认单人提交如何认定、正则形式是否满足要求，并从 Canvas 核对实际截止时间 | 待确认，可与开发并行 |
| 03 | 开工准备 | 建立 Git 仓库和任务记录 | 保存项目基线。从核心开发开始记录实际 Commit、任务进度与修改审核 | 仓库已建立，持续记录 |
| 04 | 最小词法 | 实现 `tokenize`，先用固定 DFA 跑扫描测试 | 能取最长匹配、跳过空白、记录行列、追加 EOF，并定位非法字符 | 已完成 |
| 05 | 最小词法 | 读取最小词法规则，用 Thompson 构造 ε-NFA | 能表示字符与字符类、转义、连接、选择和重复，合并规则后仍知道每条规则的接受态 | 已完成 |
| 06 | 最小词法 | 实现子集法和 DFA 最小化，接通 `generate_lexer` | 子集转换和状态合并后保留 Token 类别与规则优先级，词法生成测试通过 | 已完成 |
| 07 | 最小语法 | 扩充文法并计算可空性、FIRST 和 LR(1) 项目集 | 能处理空产生式，项目的向前看符号参与闭包与归约 | 已完成 |
| 08 | 最小语法 | 由项目集生成 ACTION/GOTO，实现移进、归约、接受与报错 | LR(1) 建表用例通过，意外 Token 能报告位置 | 已完成 |
| 09 | 最小语法 | 为声明、整数、标识符和 `write` 接入归约动作 | 固定 Token 产生预期 AST，语法阶段测试通过 | 已完成 |
| 10 | 最小中间代码 | 从最小 AST 生成三地址代码 | 固定 AST 生成 `x = 1` 和 `write x`，中间代码阶段测试通过 | 已完成 |
| 11 | 最小联调 | 用 `examples/minimal.mc` 从规则文件跑到四种产物 | 保存 Token、AST JSON、可折叠 AST 网页和三地址代码，最小端到端测试通过 | 已完成 |
| 12 | 完整词法 | 接入完整词法规则和右线性规则输入 | 验证所有关键字、整数、标识符和界符，双字符运算符各生成一个 Token，右线性规则的端到端验收通过 | 已完成 |
| 13 | 完整表达式 | 接入关系、加减、乘除和括号表达式的 AST 与中间代码 | 保留乘除优先和加减左结合，连续比较在第二个比较符处报错 | 已完成 |
| 14 | 完整语句 | 实现普通声明、赋值、代码块和 `read` 的归约及三地址代码 | 支持有初值和无初值声明、输入、输出及块内语句顺序 | 已完成 |
| 15 | 完整控制流 | 实现 `if/else` 和 `while`，处理 `else` 冲突 | `else` 绑定最近的未匹配 `if`，循环回边返回条件检查，其他建表冲突有诊断 | 已完成 |
| 16 | 完整联调 | 跑完整验收和答辩样例，检查错误路径 | 完整测试通过，`full_demo.mc` 生成四种产物，沿三地址代码追踪输入 `4` 得到 `7` | 已完成 |
| 17 | 验证生成器 | 用完整规则排练修改词法和语法规则后重新生成分析器 | 替换 `write` 的匹配文本、移除 `WriteStmt` 分支时，分别看到词法行为和语法接受范围变化 | 已完成 |
| 18 | 整理过程证据 | 收集真实的贡献者统计、Commit 历史、任务记录与评审证据 | 记录贡献者对应关系、提交次数和代码增删量。评审材料按课程认可方式整理 | 已记录提交统计和任务进度，过程佐证方式待确认 |
| 19 | 设计文档 | 更新概要与详细设计、模块实现、测试结果和过程证据 | 用实际产物替换预期描述，在文档末尾如实更新 GenAI 使用情况 | 参考实现版已更新 |
| 20 | 答辩 PPT | 更新算法讲解、实测结果和演示顺序 | 有完整程序、出错样例和生成器演示，PPT 可正常播放 | 演示稿已更新，待本人彩排 |
| 21 | 提交准备 | 在干净环境复跑，整理源代码、文档、PPT 和仓库链接 | 复跑说明可用，四种演示产物能打开，教师和助教可访问仓库 | 干净检出复验通过，仓库授权待安排 |
| 22 | 答辩彩排 | 计时演示并准备问答 | 10 分钟内完成讲解及现场演示，并能回答 5 分钟关于算法和实现的问题 | 待做 |
| 23 | 提交与答辩 | 上传材料到 Canvas 并完成现场答辩 | 答辩周周三 23:59 前提交并核对状态，现场展示程序、各阶段产物及开发记录 | 待做 |

LLVM 优化和机器码生成是课程可选项。当前采用三地址代码路线，计划以课程必做范围为验收目标。课程要求见《编译原理-期末项目(2026)》第一至四节。

## 运行命令

在本目录执行。

```sh
python3.12 -m minic check-inputs
python3.12 -m unittest -v tests.test_scaffold tests.lexer_acceptance tests.stage_acceptance tests.acceptance tests.full_acceptance
python3.12 -m minic generate --out-dir build/tables
python3.12 -m minic compile examples/minimal.mc --out-dir build/minimal
```

`check-inputs` 检查规则文件结构和符号引用。`generate` 将扫描器的 DFA 和语法分析器的 ACTION/GOTO 表保存为 `dfa.json` 与 `lr1.json`。`compile` 读取同样的规则，构建分析器并生成 `tokens.json`、`ast.json`、`ast.html` 和 `ir.txt`。用浏览器打开 `ast.html` 可展开、折叠语法树。

## 第一个可运行版本

目标程序是 [examples/minimal.mc](examples/minimal.mc)。

```c
int x = 1;
write(x);
```

| 顺序 | 入口 | 完成标志 |
| --- | --- | --- |
| 1. 生成词法表并扫描 | `minic/lexer.py` 的 `generate_lexer`、`tokenize` | 调用 `generate_lexer` 从规则构造 ε-NFA、DFA，再最小化。单独用 `tokenize` 检查样例的 Token 类别和位置。确认 `write` 选中关键字规则，`writex` 选中标识符。 |
| 2. 建语法表并生成 AST | `minic/parser.py` 的 `generate_parser`、`parse` | 用最小文法计算 FIRST、构造 LR(1) 项目集并生成 ACTION/GOTO。移进/归约处理第 1 步产出的 Token，归约时构造 AST。删去 `Statement → WriteStmt` 后重新建表，同一个样例应在第二行报错。 |
| 3. 生成并保存三地址代码 | `minic/ir.py` 的 `generate_ir` | 样例产出 `x = 1` 和 `write x`。执行 `compile` 检查四个输出文件，然后运行端到端验收。 |

这几步用同一份输入逐段检查，遇到错误先确认上一阶段的输出是否符合约定。`tests/acceptance.py` 覆盖最小样例、词法报错、语法报错，以及分别修改词法和语法规则后的重新生成。

### 单独验收词法阶段

两组测试分别调用 `generate_lexer` 和 `tokenize`。生成测试直接检查 DFA 表里的等价状态合并和规则优先级。扫描测试传入一张小型固定表，检查 `==` 的最长匹配、遇到非接受前缀后的回退、文件结束标记和错误定位。

```sh
python3.12 -m unittest -v tests.lexer_acceptance.LexerGenerationAcceptance
python3.12 -m unittest -v tests.lexer_acceptance.LexerScanningAcceptance
```

语法和三地址代码同样可以单独验收。语法组先检查 LR(1) 表的向前看符号，再用固定 Token 跑归约。三地址代码组用固定 AST 验证声明和输出。

```sh
python3.12 -m unittest -v tests.stage_acceptance.ParserAcceptance
python3.12 -m unittest -v tests.stage_acceptance.IrAcceptance
```

## 模块约定

- `rules/lexer.json` 是有序规则数组。`kind` 为 Token 类别，`skip` 标记只推进位置的规则。每条规则用 `pattern` 写正则，或用 `grammar` 写右线性文法。正则支持连接、选择、括号、字符类、转义和 `*`、`+`、`?`。采用最长匹配，同长度时较早的规则优先。最小化保留接受类别及跳过行为。
- `rules/grammar.json` 用 `start` 指定开始符号。每个产生式有 `head` 和 `body`，`body: []` 代表 ε。扩充文法和结束标记由建表阶段处理。ACTION 的 `shift` 参数是目标状态，`reduce` 参数是原始 `grammar.productions` 中从零开始的索引，`accept` 参数是 `None`。GOTO 以状态和非终结符为键。
- `Token` 的行列从 `1` 开始，位置指向词素起点。Token 序列末尾追加 `Token("EOF", "", ...)`，位置取源程序末尾。扫描遇到非法字符抛出 `SourceError("词法", 行, 列, 消息)`，语法分析在意外 Token 处抛出 `SourceError("语法", 行, 列, 消息)`。命令行会将源文件路径和行列写到标准错误，退出状态为 `2`。
- 最小 AST 的根是 `Program`，两个子节点依次为 `VarDecl` 和 `Write`。`VarDecl` 的值是 `x`，子节点为值为整数 `1` 的 `Integer`。`Write` 的子节点是值为 `x` 的 `Identifier`。构造规则放在归约阶段，文件输出由 `minic/output.py` 负责。
- 三地址代码以 `%t` 开头表示临时变量，以 `.L` 开头表示标签。`ifz` 在条件为零时跳转，`decl` 表示无初值声明。局部声明的名字附加 `@` 和编号，以区分不同代码块中的同名变量。

下面的右线性规则匹配 `x`、`x0`、`x00` 等词素，可用来替换 `IDENT` 的正则定义。产生式的 `target` 省略时，该条路径在消耗 `text` 后接受。

```json
{
  "kind": "IDENT",
  "grammar": {
    "start": "Name",
    "productions": [
      {"head": "Name", "text": "x", "target": "Digits"},
      {"head": "Digits", "text": "0", "target": "Digits"},
      {"head": "Digits", "text": ""}
    ]
  }
}
```

## 扩展到答辩样例

完整词法表和附录的 37 条产生式分别在 `rules/full_lexer.json` 和 `rules/full_grammar.json`。最小验收通过后，依次接通表达式优先级、赋值、代码块、`if/else`、`while` 和 `read` 的 AST 与三地址指令。附录 `if` 产生式在 `else` 上产生移进/归约冲突，对这一冲突显式选择移进，其他冲突应报告出来。循环的跳回目标应是条件检查。

完整档的 AST 延续最小档的节点约定。`Read`、`Assign` 的 `value` 记录变量名，赋值的表达式为 `Assign` 子节点。`Block` 直接包含语句。`While` 的子节点依次是条件、循环体，`If` 的子节点依次是条件、真分支和可选的假分支。`Binary` 的 `value` 是运算符的词素，两个子节点按左右操作数顺序排列。附录的开始符号 `S` 直接传递 `Program` 节点。

```sh
python3.12 -m minic check-inputs --lex-rules rules/full_lexer.json --grammar rules/full_grammar.json
python3.12 -m minic generate --lex-rules rules/full_lexer.json --grammar rules/full_grammar.json --out-dir build/tables
python3.12 -m unittest -v tests.full_acceptance
python3.12 -m minic compile examples/full_demo.mc --lex-rules rules/full_lexer.json --grammar rules/full_grammar.json --out-dir build/demo
```

| 样例 | 预期 |
| --- | --- |
| `examples/minimal.mc` | 先声明并初始化 `x`，再输出 `x`。三地址代码依次为 `x = 1`、`write x`。 |
| `tests/fixtures/invalid_character.mc` | `@` 在第 1 行第 9 列触发词法错误。 |
| `tests/fixtures/missing_semicolon.mc` | 在下一行读到 `write` 时报告语法错误。 |
| `tests/fixtures/chained_comparison.mc` | 扩充表达式文法后，第二个 `<` 触发语法错误。 |
| `tests/fixtures/dangling_else.mc` | 扩充控制流后，`else` 应绑定 `while` 体内的内层 `if`。用 AST 检查。 |
| `examples/full_demo.mc` | 读入 `n` 后逐次减一。每轮将较小的 `n` 或 `2` 累加到 `total`，循环结束后输出。输入 `4` 时累计 `2 + 2 + 2 + 1`，得到 `7`。 |

要验证生成器确实读取了修改后的规则，可以给 `compile` 传入 `--lex-rules 词法规则文件` 和 `--grammar 语法规则文件`。验收测试已包含具体演示。

## 实测与版本记录

- 从私有仓库的 `a0ac088` 干净检出后，Python 3.12 跑完 22 项测试，全部通过。完整规则导出 43 个有效 DFA 状态和 264 个 LR(1) 状态，`full_demo.mc` 生成 56 个 Token（含 EOF）及其 AST 和三地址代码。
- 验证答辩样例的三地址指令时，输入 `0`、`1`、`2`、`4` 分别得到 `0`、`1`、`3`、`7`。在完整规则里修改输出关键字后能识别 `print`，删去输出语句分支后在第 12 行第 1 列报告语法错误。
- 截至 `a0ac088`，Git 记录包含 1 个提交作者和 6 次提交，文本增删统计为新增 1635 行、删除 51 行。实际代码来源见下方 GenAI 使用记录。[仓库提交历史](https://github.com/AMROUTE/mini-c-compiler/commits/main/)
- [程序设计文档参考版](docs/程序设计文档（参考实现）.docx)包含算法说明、测试结果、阶段提交和 GenAI 使用说明。

## GenAI 使用记录

ChatGPT Codex 参与了项目骨架、规则、验收测试和材料草稿的编写，并生成了词法与语法生成器、分析器、AST 构建和三地址代码生成的参考实现。课程原说明要求学生自主实现核心算法，正式提交应按课程要求记录实际来源和使用方式。
