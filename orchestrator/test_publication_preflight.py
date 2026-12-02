import unittest
from unittest.mock import Mock
from github_missions import EngineeringPublisher, GitHubError

class PublicationPreflightTests(unittest.TestCase):
    def test_identical_tree_only_no_ref_or_commit_write(self):
        base="a"*40
        tree="b"*40
        blob="c"*40
        path="src/domains/customer_club/report.py"
        api=Mock()
        api.request.side_effect=[{"tree":{"sha":tree}},{"type":"file","path":path,"sha":blob},{"sha":tree}]
        EngineeringPublisher(api).preflight_write(base)
        self.assertEqual(api.request.call_count,3)
        api.request.assert_called_with("git/trees",method="POST",data={
            "base_tree":tree,"tree":[{"path":path,"mode":"100644","type":"blob","sha":blob}]})
    def test_denied_tree_and_unexpected_tree_fail_closed(self):
        for result,error in [(GitHubError("POST git/trees",403),GitHubError),({"sha":"d"*40},RuntimeError)]:
            api=Mock()
            api.request.side_effect=[{"tree":{"sha":"b"*40}},
                {"type":"file","path":"src/domains/customer_club/report.py","sha":"c"*40},result]
            with self.assertRaises(error):
                EngineeringPublisher(api).preflight_write("a"*40)
            self.assertEqual(api.request.call_count,3)
