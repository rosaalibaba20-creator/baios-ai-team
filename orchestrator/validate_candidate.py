import ast
import sys
from pathlib import Path

def validate(source):
    tree = ast.parse(source)
    allowed = (ast.Module, ast.FunctionDef, ast.arguments, ast.Assert, ast.Compare,
               ast.Eq, ast.Call, ast.Name, ast.Load, ast.Constant, ast.UnaryOp,
               ast.Not, ast.NotEq)
    for node in ast.walk(tree):
        if not isinstance(node, allowed):
            raise ValueError(type(node).__name__)
        if isinstance(node, ast.FunctionDef) and (not node.name.startswith("test_") or node.decorator_list or node.args.args or node.args.defaults or node.args.kwonlyargs or node.args.vararg or node.args.kwarg or node.returns):
            raise ValueError("Invalid test function")
        if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id != "normalize_phone" or len(node.args)!=1 or node.keywords or not isinstance(node.args[0], ast.Constant) or not isinstance(node.args[0].value,str)):
            raise ValueError("Only literal normalization calls allowed")
        if isinstance(node, ast.Name) and node.id != "normalize_phone":
            raise ValueError("Unexpected name")
    if not tree.body or not all(isinstance(n,ast.FunctionDef) and n.body and all(isinstance(x,ast.Assert) for x in n.body) for n in tree.body):
        raise ValueError("Expected assertion-only tests")
    return "from domains.customer_club.membership import normalize_mobile as normalize_phone\n\n"+source

if __name__ == "__main__":
    source=Path(sys.argv[1]).read_text()
    Path(sys.argv[2]).write_text(validate(source))
