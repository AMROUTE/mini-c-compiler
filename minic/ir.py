from .model import AstNode


def generate_ir(ast: AstNode) -> tuple[str, ...]:
    """把 AST 转为三地址指令，每个字符串对应一条指令。"""
    builder = IrBuilder()
    builder.statement(ast)
    return tuple(builder.instructions)


class IrBuilder:
    def __init__(self) -> None:
        self.instructions: list[str] = []
        self.scopes: list[dict[str, str]] = [{}]
        self.temporary_count = 0
        self.label_count = 0
        self.local_count = 0

    def label(self) -> str:
        label = f".L{self.label_count}"
        self.label_count += 1
        return label

    def variable(self, name: str) -> str:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return name

    def expression(self, node: AstNode) -> str:
        match node.kind:
            case "Integer":
                return str(node.value)
            case "Identifier":
                assert isinstance(node.value, str)
                return self.variable(node.value)
            case "Binary":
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
                self.instructions.append(f"{loop_label}:")
                value = self.expression(condition)
                self.instructions.append(f"ifz {value} goto {end_label}")
                self.statement(body)
                self.instructions.append(f"goto {loop_label}")
                self.instructions.append(f"{end_label}:")
            case _:
                raise ValueError(f"无法生成语句代码：{node.kind}")
