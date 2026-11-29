"""Conservative deterministic review for the first bounded source mission."""
import ast

SOURCE = "src/domains/customer_club/report_summary.py"

def review_source(changes):
    # This is a narrow structural policy, not a general Python sandbox.
    if SOURCE not in changes:
        return False
    try:
        tree = ast.parse(changes[SOURCE])
    except (SyntaxError, TypeError):
        return False
    allowed = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.If,
               ast.Raise, ast.Return, ast.Dict, ast.Constant, ast.Name,
               ast.Load, ast.Compare, ast.Lt, ast.IsNot, ast.Is, ast.BoolOp,
               ast.Or, ast.And, ast.UnaryOp, ast.Not, ast.Call, ast.Expr)
    if any(not isinstance(node, allowed) for node in ast.walk(tree)):
        return False
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return False
    fn = tree.body[0]
    if fn.name != "summarize_counts" or fn.decorator_list:
        return False
    if [a.arg for a in fn.args.args] != ["new_members", "returning_members"]:
        return False
    if fn.args.defaults or fn.args.kw_defaults or fn.args.vararg or fn.args.kwarg or fn.args.posonlyargs or fn.args.kwonlyargs:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id not in {"new_members", "returning_members", "type", "int", "ValueError"}:
            return False
        if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id not in {"type", "ValueError"}):
            return False
    return True
