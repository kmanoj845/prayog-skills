"""The spec review's S10 FAIL records its cause: `spec` (the spec added the choice) goes back to /write-spec, `prd`
(the signed PRD is wrong) rejects the PRD."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from prayog import manifest as pm  # noqa: E402
from prayog.rules.papers import spec_review  # noqa: E402
from test_spec_lane import FIX, ID, apply  # noqa: E402

REVIEW = f"fx-api/docs/spec/{ID}/review.md"


class S10Cause(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "pkg"
        shutil.copytree(FIX / "base", self.root)

    def set(self, *path, value):
        apply(self.root, {"file": REVIEW, "op": "manifest-set", "path": list(path), "value": value})

    def judged(self, cause, action, outcome) -> list[str]:
        row = {"verdict": "FAIL", "severity": "critical"}
        for k, v in row.items():
            self.set("rows", "S10", k, value=v)
        if cause is not None:
            self.set("rows", "S10", "cause", value=cause)
        self.set("recommend", value={"action": action, "reasons": [{"id": "1", "text": "S10", "rows": ["S10"]}]})
        self.set("handoff", value={"stage": "review-spec", "outcome": outcome})
        return [e.split(":")[0] for e in spec_review.lint(self.root / REVIEW)]

    def test_a_spec_cause_goes_back_to_write_spec(self):
        self.assertEqual(self.judged("spec", "findings", "findings"), [])
        line = pm.next_step("review-spec", "findings", ID, path=self.root / REVIEW)[0]
        self.assertTrue(line.startswith(f"Next: /write-spec {ID}"), line)

    def test_a_spec_cause_does_not_reject_the_prd(self):
        self.assertIn("wrong-next-step", self.judged("spec", "stop", "failed"))

    def test_a_prd_cause_rejects_the_prd(self):
        self.assertEqual(self.judged("prd", "stop", "failed"), [])

    def test_a_prd_cause_does_not_go_back_to_write_spec(self):
        self.assertIn("wrong-next-step", self.judged("prd", "findings", "findings"))

    def test_an_s10_fail_names_its_cause(self):
        for cause in (None, "", "both"):
            self.assertIn("bad-manifest", self.judged(cause, "stop", "failed"), cause)

    def test_the_cap_does_not_accept_a_product_boundary_failure(self):
        (self.root / f"fx-api/docs/spec/{ID}/questions.md").write_text(
            "## Q1 — S10 · round 1, 1 of 1\n\n- kind: spec-escalation\n- blocks: true\n- answer: A — accept\n"
            "- answered-by: owner\n")
        self.set("escalation", value={"q": "Q1", "choice": "accept", "why": "ship it",
                                      "accepted": [{"row": "S10", "risk": "r"}]})
        self.assertIn("unacceptable-row", self.judged("spec", "pass", "pass"))


if __name__ == "__main__":
    unittest.main()
