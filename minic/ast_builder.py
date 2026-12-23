"""定义 mini-C 的归约动作，将分析栈中的语义值组装为 AST。"""

from .model import AstNode, Production, Token


# 移进产生 Token，归约产生 AST 节点或暂存的反序语句列表。
type SemanticValue = AstNode | Token | list[AstNode]


def make_node(value: SemanticValue) -> AstNode:
    """在需要树节点时包装原始 Token 或语句列表。"""
    if isinstance(value, Token):
        return AstNode(value.kind, value.lexeme)
    if isinstance(value, list):
        return AstNode("StatementList", children=tuple(reversed(value)))
    return value


def token_text(value: SemanticValue) -> str:
    """取出语义动作期望的终结符词素。"""
    assert isinstance(value, Token)
    return value.lexeme


def reduce_production(production: Production, values: list[SemanticValue]) -> SemanticValue:
    """用产生式左部和右部匹配归约动作，values 沿用右部符号顺序。"""
    match production.head, production.body:
        case ("S", ("Program",)) | ("Statement", (_,)):
            return values[0]
        case "Program", ("StatementList",):
            statements = values[0]
            assert isinstance(statements, list)
            return AstNode("Program", children=tuple(reversed(statements)))
        case "StatementList", ():
            return []
        case "StatementList", ("Statement", "StatementList"):
            # 右递归文法先归约后面的语句。追加到反序列表，建 Program 或 Block 时再反转。
            statements = values[1]
            assert isinstance(statements, list)
            statements.append(make_node(values[0]))
            return statements
        case "VarDecl", ("INT", "IDENT", "SEMI"):
            # 声明、赋值和读入把变量名存入 value，表达式作为子节点。
            return AstNode("VarDecl", token_text(values[1]))
        case "VarDecl", ("INT", "IDENT", "ASSIGN", "Expr", "SEMI"):
            return AstNode("VarDecl", token_text(values[1]), (make_node(values[3]),))
        case "AssignStmt", ("IDENT", "ASSIGN", "Expr", "SEMI"):
            return AstNode("Assign", token_text(values[0]), (make_node(values[2]),))
        case "ReadStmt", ("READ", "LPAREN", "IDENT", "RPAREN", "SEMI"):
            return AstNode("Read", token_text(values[2]))
        case "WriteStmt", ("WRITE", "LPAREN", "Expr", "RPAREN", "SEMI"):
            return AstNode("Write", children=(make_node(values[2]),))
        case "CompoundStmt", ("LBRACE", "StatementList", "RBRACE"):
            statements = values[1]
            assert isinstance(statements, list)
            return AstNode("Block", children=tuple(reversed(statements)))
        case "IfStmt", ("IF", "LPAREN", "Expr", "RPAREN", "Statement"):
            # 控制流节点按条件、真分支、可选假分支排列。循环有条件和循环体两个子节点。
            return AstNode("If", children=(make_node(values[2]), make_node(values[4])))
        case "IfStmt", ("IF", "LPAREN", "Expr", "RPAREN", "Statement", "ELSE", "Statement"):
            return AstNode("If", children=(make_node(values[2]), make_node(values[4]), make_node(values[6])))
        case "WhileStmt", ("WHILE", "LPAREN", "Expr", "RPAREN", "Statement"):
            return AstNode("While", children=(make_node(values[2]), make_node(values[4])))
        case ("Expr" | "Factor"), ("NUMBER",):
            return AstNode("Integer", int(token_text(values[0])))
        case ("Expr" | "Factor"), ("IDENT",):
            return AstNode("Identifier", token_text(values[0]))
        case "Factor", ("LPAREN", "Expr", "RPAREN"):
            # 括号及表达式层级已经在归约顺序中体现，直接传递子表达式。
            return values[1]
        case ("Expr", ("RelExpr",)) | ("RelExpr", ("AddExpr",)) | ("AddExpr", ("Term",)) | ("Term", ("Factor",)):
            return values[0]
        case ("RelExpr" | "AddExpr" | "Term"), (_, _, _):
            left, operator, right = values
            if isinstance(operator, Token):
                return AstNode("Binary", operator.lexeme, (make_node(left), make_node(right)))

    # 无专用动作的产生式保留左部和各符号子树，方便查看自定义文法的分析结果。
    return AstNode(production.head, children=tuple(make_node(value) for value in values))
