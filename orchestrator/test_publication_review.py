import unittest
from publication_review import SOURCE, review_source

GOOD = """def summarize_counts(new_members, returning_members):
    if type(new_members) is not int or type(returning_members) is not int:
        raise ValueError("invalid")
    if new_members < 0 or returning_members < 0:
        raise ValueError("invalid")
    return {"new_members": new_members, "returning_members": returning_members}
"""

class PublicationReviewTests(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(review_source({SOURCE: GOOD}))

    def test_reject_unsafe(self):
        for source in (
            "import os\n" + GOOD,
            GOOD.replace("return {", "open('secret')\n    return {"),
            "@type\n" + GOOD,
            GOOD.replace("return {", "new_members.__class__\n    return {"),
            GOOD.replace("returning_members):", "returning_members=0):"),
            GOOD.replace("return {", "eval('1')\n    return {"),
        ):
            with self.subTest(source=source):
                self.assertFalse(review_source({SOURCE: source}))

    def test_missing_source(self):
        self.assertFalse(review_source({}))
