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

TEST = "tests/tests/test_baios_engineering_report_summary.py"
TRUSTED_TEST = """import unittest
from domains.customer_club.report_summary import summarize_counts

class ReportSummaryTests(unittest.TestCase):
    def test_counts(self):
        for a, b in [(0, 0), (7, 3), (100, 1)]:
            self.assertEqual(summarize_counts(a, b), {"new_members": a, "returning_members": b})

    def test_invalid(self):
        for a, b in [(-1, 0), (0, -1), (True, 0), (0, False), (1.5, 0), (0, "2"), (None, 0)]:
            with self.assertRaises(ValueError):
                summarize_counts(a, b)
"""

def reviewed_manifest(changes):
    if set(changes) != {SOURCE, TEST} or not review_source(changes):
        return None
    # Public checkpoint: canonicalize syntax and reject arbitrary literal payloads.
    tree = ast.parse(changes[SOURCE])
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            if type(node.value) is str and node.value not in {"new_members", "returning_members", "invalid", "Invalid counts", "Counts must be nonnegative integers"}:
                return None
            if type(node.value) is int and node.value != 0:
                return None
            if type(node.value) not in {str, int}:
                return None
    return {SOURCE: ast.unparse(tree) + "\n", TEST: TRUSTED_TEST}
