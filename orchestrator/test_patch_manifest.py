import unittest
from patch_manifest import validate_manifest, verify_manifest

class PatchManifestTests(unittest.TestCase):
    def test_exact_two_file_candidate(self):
        changes = {"src/domains/customer_club/report.py": "x = 1", "tests/tests/test_report.py": "assert True"}
        expected = validate_manifest(changes, set(changes))
        commit = {"parents": [{"sha": "base"}], "files": [
            {"filename": p, "sha": s, "status": "modified"} for p, s in expected.items()]}
        verify_manifest(commit, "base", expected)
        commit["files"][0]["sha"] = "wrong"
        with self.assertRaises(RuntimeError):
            verify_manifest(commit, "base", expected)

    def test_scope_and_syntax(self):
        for path, content in [(".github/workflows/a.py", "x=1"), ("tests/tests/a.py", "if")]:
            with self.assertRaises((ValueError, SyntaxError)):
                validate_manifest({path: content}, {path})
