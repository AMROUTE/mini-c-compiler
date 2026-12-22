from .model import AstNode, Production, Token


type SemanticValue = AstNode | Token | list[AstNode]


def make_node(value: SemanticValue) -> AstNode:
    if isinstance(value, Token):
        return AstNode(value.kind, value.lexeme)
    if isinstance(value, list):
        return AstNode("StatementList", children=tuple(reversed(value)))
    return value


def token_text(value: SemanticValue) -> str:
    assert isinstance(value, Token)
    return value.lexeme


def reduce_production(production: Production, values: list[SemanticValue]) -> SemanticValue:
    """Translate mini-C reductions and keep a rule-shaped tree for other productions."""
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
            statements = values[1]
            assert isinstance(statements, list)
            statements.append(make_node(values[0]))
            return statements
        case "VarDecl", ("INT", "IDENT", "SEMI"):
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
            return values[1]
        case ("Expr", ("RelExpr",)) | ("RelExpr", ("AddExpr",)) | ("AddExpr", ("Term",)) | ("Term", ("Factor",)):
            return values[0]
        case ("RelExpr" | "AddExpr" | "Term"), (_, _, _):
            left, operator, right = values
            if isinstance(operator, Token):
                return AstNode("Binary", operator.lexeme, (make_node(left), make_node(right)))

    return AstNode(production.head, children=tuple(make_node(value) for value in values))
