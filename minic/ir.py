"""按 AST 的计算顺序生成三地址代码及控制流跳转。"""

from .model import AstNode


def generate_ir(ast: AstNode) -> tuple[str, ...]:
    """把 AST 转为三地址指令，每个字符串对应一条指令。"""
    builder = IrBuilder()
    builder.statement(ast)
    return tuple(builder.instructions)


class IrBuilder:
    """维护一次编译的指令、变量作用域以及临时变量和标签的编号。"""

    def __init__(self) -> None:
        self.instructions: list[str] = []
        # 第一个作用域属于整个程序，每个 Block 临时在栈顶添加一层。
        self.scopes: list[dict[str, str]] = [{}]
        self.temporary_count = 0
        self.label_count = 0
        self.local_count = 0

    def label(self) -> str:
        """为跳转目标分配当前程序中的唯一标签。"""
        label = f".L{self.label_count}"
        self.label_count += 1
        return label

    def variable(self, name: str) -> str:
        """从内层向外查找变量的代码名称，未找到绑定时保留源名称。"""
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return name

    def expression(self, node: AstNode) -> str:
        """生成表达式所需的指令，返回结果所在的操作数。"""
        match node.kind:
            case "Integer":
                return str(node.value)
            case "Identifier":
                assert isinstance(node.value, str)
                return self.variable(node.value)
            case "Binary":
                # 先得到左右操作数，再用一个新临时变量保存本次运算的结果。
                left, right = node.children
                left_operand = self.expression(left)
                right_operand = self.expression(right)
                target = f"%t{self.temporary_count}"
                self.temporary_count += 1
                self.instructions.append(f"{target} = {left_operand} {node.value} {right_operand}")
                return target
            case _:
                raise ValueError(f"无法生成表达式代码：{node.kind}")

    def statement(self, node: AstNode) -> None:
        """按执行顺序追加语句指令，分支和循环通过标签连接。"""
        match node.kind:
            case "Program":
                for statement in node.children:
                    self.statement(statement)
            case "Block":
                self.scopes.append({})
                for statement in node.children:
                    self.statement(statement)
                self.scopes.pop()
            case "VarDecl":
                name = node.value
                assert isinstance(name, str)
                target = name
                if len(self.scopes) > 1:
                    # 同名局部声明取得不同目标名，离开代码块后恢复外层绑定。
                    target = f"{name}@{self.local_count}"
                    self.local_count += 1
                self.scopes[-1][name] = target
                if node.children:
                    value = self.expression(node.children[0])
                    self.instructions.append(f"{target} = {value}")
                else:
                    self.instructions.append(f"decl {target}")
            case "Assign":
                assert isinstance(node.value, str)
                target = self.variable(node.value)
                value = self.expression(node.children[0])
                self.instructions.append(f"{target} = {value}")
            case "Read":
                assert isinstance(node.value, str)
                self.instructions.append(f"read {self.variable(node.value)}")
            case "Write":
                self.instructions.append(f"write {self.expression(node.children[0])}")
            case "If":
                condition, then_branch, *else_branch = node.children
                false_label = self.label()
                value = self.expression(condition)
                self.instructions.append(f"ifz {value} goto {false_label}")
                self.statement(then_branch)
                if else_branch:
                    # 真分支执行后直接到汇合点。条件为零时才从 false_label 进入假分支。
                    end_label = self.label()
                    self.instructions.append(f"goto {end_label}")
                    self.instructions.append(f"{false_label}:")
                    self.statement(else_branch[0])
                    self.instructions.append(f"{end_label}:")
                else:
                    self.instructions.append(f"{false_label}:")
            case "While":
                condition, body = node.children
                loop_label, end_label = self.label(), self.label()
                # 把循环入口放在条件求值之前，每条回边都重新计算条件。
                self.instructions.append(f"{loop_label}:")
                value = self.expression(condition)
                self.instructions.append(f"ifz {value} goto {end_label}")
                self.statement(body)
                self.instructions.append(f"goto {loop_label}")
                self.instructions.append(f"{end_label}:")
            case _:
                raise ValueError(f"无法生成语句代码：{node.kind}")
