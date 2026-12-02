"""Bounded four-role source mission for the owner's aggregate report.

Only synthetic specifications and exact reviewed source may cross the public ledger.
A receipt is not authorization to merge the resulting Core PR.
"""
import ast
import json
from migration_acceptance_contract import CORE_BASE

MISSION = "club-returning-delta-v1"
SOURCE = "src/domains/customer_club/returning_delta.py"
TEST = "tests/tests/test_baios_engineering_returning_delta.py"
PATHS = frozenset({SOURCE, TEST})
ROLES = ("architect", "developer", "reviewer", "tester")
AUTHORIZATION = "owner-four-role-2026-12-02-delta-v1"
REFERENCE = """def returning_delta(current, previous):
    if type(current) is not int or type(previous) is not int:
        raise ValueError("Invalid counts")
    if current < 0 or previous < 0:
        raise ValueError("Invalid counts")
    return current - previous
"""
TRUSTED_TEST = """import unittest
from domains.customer_club.returning_delta import returning_delta

class ReturningDeltaTests(unittest.TestCase):
    def test_signed_delta(self):
        for current, previous, expected in [(0,0,0),(9,4,5),(3,10,-7),(8,8,0),(0,5,-5)]:
            self.assertEqual(returning_delta(current, previous), expected)
    def test_strict_counts(self):
        for current, previous in [(True,0),(0,False),(-1,0),(0,-1),(1.0,0),(0,"1"),(None,0)]:
            with self.assertRaises(ValueError):
                returning_delta(current, previous)
"""
ARCH = ["strict_integer_counts", "reject_negative", "signed_difference"]
REVIEW = ["no_io", "strict_integer_counts", "reject_negative", "signed_difference"]
TEST_RESULTS = [0, 5, -7, "reject", "reject", "reject"]
SPEC = ("Synthetic aggregate count helper returning_delta(current, previous). "
        "Accept only exact nonnegative integers; reject bool, float, string, None and negative "
        "values with ValueError('Invalid counts'). Return current minus previous as signed integer. "
        "No I/O, imports, helpers, or business records. No rate, revenue or causal claims.")

def prompt(role, retry=False):
    tasks = {
        "architect": "Identify the three required constraints in order as a JSON array from: strict_integer_counts, reject_negative, signed_difference, external_io, absolute_difference.",
        "developer": ("Return only JSON string containing complete Python function. "
                      "Use two if statements: first type(current) is not int or type(previous) is not int; "
                      "second current < 0 or previous < 0. Each raises ValueError with exact text Invalid counts. "
                      "Final return current - previous. No annotations or docstrings."),
        "reviewer": ("Review this synthetic canonical candidate for no I/O, exact integer check, negative rejection, signed difference. "
                     "Return the verified constraints in that order as a JSON array using labels no_io, strict_integer_counts, reject_negative, signed_difference. Candidate:\n" + REFERENCE),
        "tester": ('Return JSON array of outcomes in order for (0,0), (9,4), (3,10), (true,0), (0,-1), (1.0,0). Use integer results or string "reject".'),
    }
    return SPEC + "\nRole: " + role + ". " + tasks[role] + ("\nPrevious response failed the exact contract. Correct it." if retry else "")

def parse_role(role, raw):
    if type(raw) is not str or len(raw) > 4000:
        return False
    try:
        value = json.loads(raw)
        if role == "developer":
            return type(value) is str and ast.dump(ast.parse(value)) == ast.dump(ast.parse(REFERENCE))
        expected = {"architect": ARCH, "reviewer": REVIEW, "tester": TEST_RESULTS}[role]
        return type(value) is list and len(value) == len(expected) and all(
            type(a) is type(b) and a == b for a,b in zip(value,expected))
    except (ValueError, SyntaxError, TypeError, KeyError):
        return False

def manifest():
    return {SOURCE: ast.unparse(ast.parse(REFERENCE)) + "\n", TEST: TRUSTED_TEST}
