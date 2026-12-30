"""A fold that changed the signed-off promoted solution is judged again before the pull request, once: the fold's
Next is the review, and the review of the folded paper goes on to the pull request."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from prayog import manifest as pm  # noqa: E402
from test_solution_lane import ID  # noqa: E402
from test_solution_stages import Staged, edit  # noqa: E402


class ReviewAfterTheFold(Staged):
    def setUp(self):
        super().setUp()
        edit(self.sol(), handoff={"stage": "write-solution", "outcome": "folded"})

    def next_after_fold(self) -> str:
        return pm.next_step("write-solution", "folded", ID, path=self.sol(), at="fold")[0]

    def test_a_fold_that_changed_the_paper_goes_to_the_review_then_the_pull_request(self):
        edit(self.sol(), folded=["Q1"])
        line = self.next_after_fold()
        self.assertTrue(line.startswith(f"Next: /review-solution {ID} in "), line)
        self.assertNotIn("/open-pr", line)
        judged = pm.next_step("review-solution", "pass", ID, path=self.rev, at="promoted", here=self.design)[0]
        self.assertIn("/commit-workspace", judged)          # no second fold, no third review
        self.assertNotIn("/write-solution", judged)

    def test_a_fold_that_changed_nothing_goes_to_the_pull_request(self):
        for folded in ([], None):
            edit(self.sol(), folded=folded)
            self.assertTrue(self.next_after_fold().startswith("Next: /commit-workspace"), folded)

    def test_what_the_candidate_had_folded_is_not_a_change_of_this_fold(self):
        edit(self.c1, folded=["Q7"])
        edit(self.sol(), folded=["Q7"])
        self.assertTrue(self.next_after_fold().startswith("Next: /commit-workspace"), self.next_after_fold())
        edit(self.sol(), folded=["Q7", "Q8"])
        self.assertIn("/review-solution", self.next_after_fold())


if __name__ == "__main__":
    unittest.main()
