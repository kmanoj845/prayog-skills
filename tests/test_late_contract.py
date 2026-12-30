"""A contract found after the PRD is signed takes the next contract id from the solution design, only with an
owner-answered question behind it; the PRD is not rewritten."""
import re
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
- options:

{options}

- kind: scope
- blocks: true
- answer: {answer}
- answered-by: {by}
{adds}"""

OPTIONS = """| | Choice | Pros | Cons |
|---|---|---|---|
| **A** | add it | one type | one more contract |
| **B** | do not add it | nothing new | two copies |"""


class LateContract(LaneFixture):
    def setUp(self):
        super().setUp()
        prd = self.meta / "docs" / "prd" / f"{ID}.md"
        prd.parent.mkdir(parents=True, exist_ok=True)
        prd.write_text('# p\n\n## manifest\n\n```json\n{"ids": {"contracts": [{"id": "CTR-01"}]}}\n```\n')
        git(self.meta, "add", "-A")
        git(self.meta, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "prd gate")
        self.log = self.design / "docs" / "solution" / f"{ID}-questions.md"

    def findings(self, *ids, q="Q1", ctr="CTR-02", answer="A — add it", by="owner", adds=None) -> list[str]:
        first = self.contracts[0]
        extra = [dict(first, id=i, version=2 + n, **({"q": q} if q else {})) for n, i in enumerate(ids, 1)]
        self.contracts = [first, *extra]
        adds = "A=" + " ".join(re.findall(r"CTR-\d+", ctr)) if adds is None else adds
        self.log.write_text(ROLLOUT + (self.question(ctr, answer, by, adds) if ctr else ""))
        self.write_solution()
        self.contracts = [first]
        return [f for f in solution_lint.lint(self.sol()) if f.startswith("untraced-contract")]

    def refused(self, *ids, **kw) -> bool:
        return bool(self.findings(*ids, **kw))

    def question(self, ctr, answer, by, adds) -> str:
        return Q.format(n=1, ctr=ctr, answer=answer, by=by, options=OPTIONS,
                        adds=f"- adds: {adds}\n" if adds else "")

    def packet(self, *entries: str) -> None:
        self.log.with_name(f"{ID}-decisions.md").write_text("".join(entries))

    def entry(self, answer="A", by="owner", provisional="A — add it", n=5, rnd=1, options=OPTIONS, extra="") -> str:
        return (f"## Q{n} — t · round {rnd}, 1 of 1\n\n- from: solution-questions Q1\n- answer: {answer}\n"
                f"- answered-by: {by}\n- provisional: {provisional}\n- options:\n\n{options}\n\n{extra}")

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
        entry = ("## Q5 — t · round 1, 1 of 1\n\n- from: solution-questions Q1\n- answer: A\n- answered-by: {by}\n"
                 "- provisional: A — add it\n- options:\n\n" + OPTIONS + "\n")
        packet.write_text(entry.format(by="owner"))
        self.assertFalse(self.refused("CTR-02", by="acting"))
        packet.write_text(entry.format(by="acting"))
        self.assertTrue(self.refused("CTR-02", by="acting"))
        packet.write_text(entry.format(by="owner").replace("answer: A\n", "answer: B — no, do not add it\n"))
        self.assertTrue(self.refused("CTR-02", by="acting"), "the owner changed the answer behind it")

    def test_an_owner_who_did_not_choose_to_add_it_is_refused(self):
        found = self.findings("CTR-02", answer="B — do not add it")
        self.assertIn("chose option B, which does not add it", " ".join(found))
        for answer in ("yes, add it", "Add it", "do not add CTR-02"):
            self.assertIn("own words", " ".join(self.findings("CTR-02", answer=answer)), answer)

    def test_the_adding_option_is_marked_never_read_from_the_wording(self):
        self.assertIn("adds:", " ".join(self.findings("CTR-02", adds="")))
        self.assertTrue(self.refused("CTR-02", adds="B=CTR-02"))
        self.assertTrue(self.refused("CTR-02", "CTR-03", ctr="CTR-02 and CTR-03", adds="A=CTR-02"))
        self.assertFalse(self.refused("CTR-02", "CTR-03", ctr="CTR-02 and CTR-03", adds="A=CTR-02, CTR-03"))
        self.assertFalse(self.refused("CTR-02", answer="B", adds="B=CTR-02"))

    def test_an_owner_override_in_the_packet_decides(self):
        self.packet(self.entry("A", provisional="B — do not add it"))
        self.assertFalse(self.refused("CTR-02", by="acting", answer="B"), "the owner overrode to add")
        self.packet(self.entry("B"))
        found = " ".join(self.findings("CTR-02", by="acting"))
        self.assertIn("chose option B, which does not add it", found)
        self.assertNotIn("not answered", found)
        self.packet(self.entry("", extra="- send-back: not yet\n"))
        self.assertIn("its owner sent back", " ".join(self.findings("CTR-02", by="acting")))
        self.packet(self.entry("A"), self.entry("B", n=6, rnd=2))
        self.assertTrue(self.refused("CTR-02", by="acting"), "the latest answer stands")

    def test_a_packet_entry_that_reorders_the_options_marks_its_own(self):
        swapped = OPTIONS.replace("add it | one", "X | one").replace("do not add it", "add it").replace("X", "do not add it")
        self.packet(self.entry("A", options=swapped))
        self.assertTrue(self.refused("CTR-02", by="acting"))
        self.packet(self.entry("B", options=swapped, extra="- adds: B=CTR-02\n"))
        self.assertFalse(self.refused("CTR-02", by="acting"))

    def test_words_that_only_start_with_a_letter_choose_nothing(self):
        for answer in ("A new shared type is not wanted", "A, but not this contract", "A - C are all wrong, keep two",
                       "A, add it", "A shared type? No.", "A-team decides", "A -team", "A/B both", "A? not sure",
                       "A—B", "A – B"):
            with self.subTest(answer=answer):
                self.assertIn("own words", " ".join(self.findings("CTR-02", answer=answer)))

    def test_a_form_that_names_the_letter_chooses_it(self):
        """What follows may be a condition; no program judges it: `prayog ask` shows the letter it took."""
        for answer in ("A", "A.", "**A**", "**A** — add it", "**A.** add it", "A. add it", "A - add it",
                       "A – add it", "A—add it", "A: add it", "A) add it", "A (recommended)", "A (Recommended) add it",
                       "**A:** add it", "**A**: add it", "**A (recommended)**",
                       "(A) Yes. add it", "**(A)**"):
            with self.subTest(answer=answer):
                self.assertFalse(self.refused("CTR-02", answer=answer))

    def test_the_marker_is_read_only_in_its_exact_form(self):
        for adds in ("B = none, no CTR-02", "B=not CTR-02", "B=CTR-02 is not added", "B=none, no CTR-02",
                     "A=CTR-03, B=none CTR-02", "B=CTR-02, B=CTR-03", "B CTR-02", "B=CTR-020", "B: CTR-02"):
            with self.subTest(adds=adds):
                self.assertTrue(self.refused("CTR-02", answer="B", adds=adds))
        for adds in ("B=CTR-02", "B = CTR-02", "A=CTR-03, B=CTR-02", "B=CTR-03 CTR-02", "B=CTR-03,CTR-02"):
            with self.subTest(adds=adds):
                self.assertFalse(self.refused("CTR-02", answer="B", adds=adds))

    def test_a_marker_copied_onto_other_options_is_not_trusted(self):
        swapped = OPTIONS.replace("add it | one", "X | one").replace("do not add it", "add it").replace("X", "do not add it")
        other = OPTIONS.replace("| add it |", "| wait for the next item |")
        for options in (swapped, other):
            self.packet(self.entry("A", options=options, extra="- adds: A=CTR-02\n"))
            self.assertTrue(self.refused("CTR-02", by="acting"), options)
        self.packet(self.entry("A", extra="- adds: B=CTR-02\n"))
        self.assertTrue(self.refused("CTR-02", by="acting"), "same options, another marker")
        self.packet(self.entry("A", options=OPTIONS.replace("| add it |", "| Add it. |"), extra="- adds: A=CTR-02\n"))
        self.assertFalse(self.refused("CTR-02", by="acting"))

    def test_the_marker_is_a_question_meta_key(self):
        from prayog.commands import ask
        self.assertEqual(ask.unknown_meta({"adds": "A=CTR-02"}), [])

    def test_a_candidate_waiting_on_the_question_may_name_the_id(self):
        self.assertTrue(self.refused("CTR-02", answer=""))
        c1 = self.design / "docs" / "solution" / ID / "1.md"
        self.contracts = [self.contracts[0], dict(self.contracts[0], id="CTR-02", version=3, q="Q1")]
        self.write_solution()
        self.log.write_text(ROLLOUT + self.question("CTR-02", "", "", "A=CTR-02"))
        waiting = {"stage": "write-solution", "outcome": "needs-input"}
        edit(c1, handoff=waiting)
        self.assertNotIn("untraced-contract", self.codes(solution_lint.lint(c1)))
        edit(self.sol(), handoff=waiting)          # only a candidate waits; the promoted solution does not
        self.assertIn("untraced-contract", self.codes(solution_lint.lint(self.sol())))
        self.log.write_text(ROLLOUT + self.question("CTR-02", "A", "acting", "A=CTR-02"))
        self.assertIn("untraced-contract", self.codes(solution_lint.lint(c1)))


if __name__ == "__main__":
    unittest.main()
