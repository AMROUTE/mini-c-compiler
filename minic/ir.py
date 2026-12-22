from .model import AstNode


def generate_ir(ast: AstNode) -> tuple[str, ...]:
    """把 AST 转为三地址指令，每个字符串对应一条指令。"""
    raise NotImplementedError("请实现 minic/ir.py 的 generate_ir")
