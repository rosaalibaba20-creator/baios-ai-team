import unittest
from unittest.mock import Mock
from github_missions import EngineeringPublisher
from patch_manifest import blob_sha

class EngineeringPublisherTests(unittest.TestCase):
    def test_publish_exact_existing_candidate(self):
        api = Mock()
        api.repository = "owner/core"
        path = "src/domains/customer_club/report.py"
        content = "x = 1\n"
        api.request.side_effect = [
            {"object": {"sha": "head"}},
            {"parents": [{"sha": "base"}], "files": [
                {"filename": path, "sha": blob_sha(content), "status": "modified"}]},
            [],
            {"head": {"sha": "head"}, "number": 7, "html_url": "https://example.invalid/pr/7"},
        ]
        result = EngineeringPublisher(api).publish_manifest("ROADMAP-REPORT", "base", {path: content}, {path})
        self.assertEqual(result["pr"], 7)
        self.assertTrue(api.request.call_args.kwargs["data"]["draft"])

    def test_reject_changed_candidate_before_pr(self):
        api = Mock()
        path = "src/domains/customer_club/report.py"
        api.request.side_effect = [
            {"object": {"sha": "head"}},
            {"parents": [{"sha": "base"}], "files": [
                {"filename": path, "sha": "wrong", "status": "modified"}]},
        ]
        with self.assertRaises(RuntimeError):
            EngineeringPublisher(api).publish_manifest("ROADMAP-REPORT", "base", {path: "x=1"}, {path})
        self.assertEqual(api.request.call_count, 2)
