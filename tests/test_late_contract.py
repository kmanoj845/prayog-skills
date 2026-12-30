"""A contract found after the PRD is signed takes the next contract id from the solution design, only with an
owner-answered question behind it; the PRD is not rewritten."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from prayog.rules.papers import solution as solution_lint  # noqa: E402
from support import git  # noqa: E402
from test_solution_lane import ID, ROLLOUT, LaneFixture  # noqa: E402
from test_solution_stages import edit  # noqa: E402

Q = """
## Q{n} — A shared type · round 1, 1 of 1

- question: Does the design add contract {ctr}, a shared type the PRD does not name?
- kind: scope
- blocks: true
- answer: {answer}
- answered-by: {by}
"""


class LateContract(LaneFixture):
    def setUp(self):
        super().setUp()
        prd = self.meta / "docs" / "prd" / f"{ID}.md"
        prd.parent.mkdir(parents=True, exist_ok=True)
        prd.write_text('# p\n\n## manifest\n\n```json\n{"ids": {"contracts": [{"id": "CTR-01"}]}}\n```\n')
        git(self.meta, "add", "-A")
        git(self.meta, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "prd gate")
        self.log = self.design / "docs" / "solution" / f"{ID}-questions.md"

    def refused(self, *ids, q="Q1", ctr="CTR-02", answer="A — add it", by="owner") -> bool:
        first = self.contracts[0]
        extra = [dict(first, id=i, version=2 + n, **({"q": q} if q else {})) for n, i in enumerate(ids, 1)]
        self.contracts = [first, *extra]
        self.log.write_text(ROLLOUT + (Q.format(n=1, ctr=ctr, answer=answer, by=by) if ctr else ""))
        self.write_solution()
        self.contracts = [first]
        return "untraced-contract" in self.codes(solution_lint.lint(self.sol()))

    def test_the_next_id_with_the_owners_answer_passes(self):
        self.assertFalse(self.refused("CTR-02"))
        self.assertFalse(self.refused("CTR-02", "CTR-03", ctr="CTR-02 and CTR-03"))

    def test_only_an_owners_answer_counts(self):
        for by in ("acting", "policy", "", "tech-lead"):
            self.assertTrue(self.refused("CTR-02", by=by), by)
        self.assertTrue(self.refused("CTR-02", answer=""), "unanswered")

    def test_only_a_question_that_is_there_and_names_the_contract(self):
        self.assertTrue(self.refused("CTR-02", q=None))
        self.assertTrue(self.refused("CTR-02", q="Q99"))
        self.assertTrue(self.refused("CTR-02", ctr=""))
        self.assertTrue(self.refused("CTR-02", ctr="a shared type"))
        self.assertTrue(self.refused("CTR-02", ctr="CTR-020"))
        self.assertTrue(self.refused("CTR-02", q="Q10"), "the rollout question of another contract")

    def test_only_the_next_id(self):
        for ids in (("CTR-03",), ("CTR-09",), ("CTR-02", "CTR-04")):
            self.assertTrue(self.refused(*ids, ctr=" ".join(ids)), ids)

    def test_the_owners_answer_in_the_decision_packet_counts(self):
        packet = self.log.with_name(f"{ID}-decisions.md")
        entry = "## Q5 — t · round 1, 1 of 1\n\n- from: solution-questions Q1\n- answer: A\n- answered-by: {by}\n- provisional: A — add it\n"
        packet.write_text(entry.format(by="owner"))
        self.assertFalse(self.refused("CTR-02", by="acting"))
        packet.write_text(entry.format(by="acting"))
        self.assertTrue(self.refused("CTR-02", by="acting"))
        packet.write_text(entry.format(by="owner").replace("A\n", "B — no, do not add it\n"))
        self.assertTrue(self.refused("CTR-02", by="acting"), "the owner changed the answer behind it")

    def test_a_candidate_waiting_on_the_question_may_name_the_id(self):
        self.assertTrue(self.refused("CTR-02", answer=""))
        c1 = self.design / "docs" / "solution" / ID / "1.md"
        self.contracts = [self.contracts[0], dict(self.contracts[0], id="CTR-02", version=3, q="Q1")]
        self.write_solution()
        self.log.write_text(ROLLOUT + Q.format(n=1, ctr="CTR-02", answer="", by=""))
        waiting = {"stage": "write-solution", "outcome": "needs-input"}
        edit(c1, handoff=waiting)
        self.assertNotIn("untraced-contract", self.codes(solution_lint.lint(c1)))
        edit(self.sol(), handoff=waiting)          # only a candidate waits; the promoted solution does not
        self.assertIn("untraced-contract", self.codes(solution_lint.lint(self.sol())))
        self.log.write_text(ROLLOUT + Q.format(n=1, ctr="CTR-02", answer="A", by="acting"))
        self.assertIn("untraced-contract", self.codes(solution_lint.lint(c1)))


if __name__ == "__main__":
    unittest.main()
