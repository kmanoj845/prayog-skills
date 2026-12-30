"""Over the decision cap, the packet's one opening scope-change entry is a question of its own: it needs no `from`
or `provisional`. Nothing else is relaxed."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from prayog import manifest as pm  # noqa: E402

ID = "INIT-TST-001"
CAP = pm.contract()["decision_packet"]["cap"]
FROM = "- from: spec-questions Q{n}\n- provisional: A — the first\n"


def entry(n: int, kind: str = "spec-assumption", sourced: str = FROM, rnd: int = 1, **fields) -> str:
    f = {"question": "Which?", "recommendation": "A — because one place to change", "kind": kind, "blocks": "true",
         "round": rnd, **fields}
    return (f"## Q{n} — t · round {rnd}, 1 of 1\n\n" + "".join(f"- {k}: {v}\n" for k, v in f.items())
            + sourced.format(n=n) + "\n")


def scope(n: int = 1, sourced: str = "", **fields) -> str:
    return entry(n, kind=fields.pop("kind", "scope-change"), sourced=sourced, **fields)


class OpeningScopeEntry(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "api" / "docs" / "spec" / ID
        self.dir.mkdir(parents=True)
        self.packet = self.dir / "decisions.md"

    def problems(self, *entries: str, cycle: int = 1) -> list[str]:
        head = f"# Decisions\n\n- status: awaiting-owner\n- cycle: {cycle}\n- checked-at: 2026-01-01T00:00:00Z\n\n"
        text = head + "".join(entries)
        self.packet.write_text(text, encoding="utf-8")
        return pm.packet_problems(self.packet, text, pm.question_blocks(text))

    def unsourced(self, errs: list[str]) -> list[str]:
        return [e.split()[1] for e in errs if e.startswith("bad-packet-entry")]

    def others(self, k: int, start: int = 2, **kw) -> list[str]:
        return [entry(n, **kw) for n in range(start, start + k)]

    def owed(self, k: int, kind: str = "spec-assumption", by: str = "acting", extra: str = "") -> None:
        (self.dir / "questions.md").write_text("".join(
            f"## Q{n} — t\n\n- kind: {kind}\n- answer: A\n- answered-by: {by}\n{extra}\n" for n in range(2, 2 + k)),
            encoding="utf-8")

    def test_over_the_cap_the_opening_scope_change_needs_no_source(self):
        errs = self.problems(scope(), *self.others(CAP + 1))
        self.assertEqual(self.unsourced(errs), [])
        self.assertFalse([e for e in errs if e.startswith("packet-over-cap")], errs)

    def test_the_opening_entry_is_recorded_before_the_decisions_it_counts(self):
        self.owed(CAP + 1)
        self.assertEqual(self.unsourced(self.problems(scope())), [])
        self.assertEqual(self.unsourced(self.problems(scope(), *self.others(2))), [])   # written ones count once

    def test_at_the_cap_it_is_refused_and_does_not_count_itself(self):
        for k in (0, CAP - 1, CAP):
            self.assertEqual(self.unsourced(self.problems(scope(), *self.others(k))), ["Q1"], k)
        self.owed(CAP)
        self.assertEqual(self.unsourced(self.problems(scope())), ["Q1"])
        self.assertEqual(self.unsourced(self.problems(scope(), *self.others(CAP))), ["Q1"])

    def test_what_is_not_an_owner_decision_does_not_put_the_packet_over(self):
        defaults = self.others(3, start=10, kind="test-policy", blocks="false")
        brought = self.others(3, start=20, **{"brought-by": "ops, before the gate"})
        self.assertEqual(self.unsourced(self.problems(scope(), *self.others(CAP), *defaults, *brought)), ["Q1"])
        for kind, by, extra in (("test-policy", "acting", ""), ("spec-escalation", "acting", ""),
                                ("spec-assumption", "owner", ""), ("spec-assumption", "acting", "- brought-by: ops\n")):
            self.owed(CAP + 3, kind=kind, by=by, extra=extra)
            self.assertEqual(self.unsourced(self.problems(scope())), ["Q1"], (kind, by, extra))

    def test_only_the_first_entry(self):
        errs = self.problems(*self.others(CAP + 1), scope(20))
        self.assertEqual(self.unsourced(errs), ["Q20"])
        self.assertTrue([e for e in errs if e.startswith("packet-over-cap")], errs)

    def test_only_one_entry(self):
        self.assertEqual(self.unsourced(self.problems(scope(1), scope(2), *self.others(CAP + 1, start=3))), ["Q2"])

    def test_only_a_scope_change(self):
        for kind in ("spec-assumption", "budget", "shape", "scope", ""):
            errs = self.problems(scope(kind=kind), *self.others(CAP + 1))
            self.assertEqual(self.unsourced(errs), ["Q1"], kind)

    def test_no_other_entry_loses_its_source(self):
        errs = self.problems(scope(), *self.others(CAP + 1), entry(30, sourced=""))
        self.assertEqual(self.unsourced(errs), ["Q30"])

    def test_a_half_or_wrongly_sourced_entry_is_still_refused(self):
        for sourced in ("- from: spec-questions Q1\n", "- provisional: A — x\n", "- from: a chat\n",
                        "- from: a chat\n- provisional: A — x\n"):
            self.assertEqual(self.unsourced(self.problems(scope(sourced=sourced), *self.others(CAP + 1))), ["Q1"],
                             sourced)

    def test_who_may_answer_is_unchanged(self):
        for by in ("acting", "policy", "tech-lead"):
            errs = self.problems(scope(answer="A", **{"answered-by": by}), *self.others(CAP + 1))
            self.assertTrue([e for e in errs if e.startswith("not-owner-answer: Q1")], by)

    def test_it_still_holds_the_packet(self):
        errs = self.problems(scope(blocks="false"), *self.others(CAP + 1))
        self.assertTrue([e for e in errs if e.startswith("batched-owner-decision: Q1")], errs)

    def test_each_cycle_is_counted_alone(self):
        first = [scope(), *self.others(CAP + 1)]
        later = [scope(20, rnd=2), entry(21, rnd=2)]
        self.assertEqual(self.unsourced(self.problems(*first, *later, cycle=2)), ["Q20"])
        later = [scope(20, rnd=2), *self.others(CAP + 1, start=21, rnd=2)]
        self.assertEqual(self.unsourced(self.problems(*first, *later, cycle=2)), [])

    def test_ask_records_the_opening_entry_only_when_over(self):
        body = ("## Q1 — A smaller phase · round 1, 1 of 1\n\nBuild less first?\n\n**When:** seven decisions wait.\n\n"
                "| | Choice | Pros | Cons |\n|---|---|---|---|\n| **A** | A smaller phase | fewer decisions | later work |\n"
                "| **B** | All of it | one phase | a long packet |\n\n**Example to paste:** Ship reading first.\n\n"
                "**Recommendation:** A\n**Why:** fewer decisions to take at once\n"
                "**Rests on:** the lane's questions [observed: docs/spec questions]\n**Decision:** scope-change — yours\n")
        meta = "\n<!-- meta\nraiser: tech-lead\nblocks: true\nround: 1\napplies-to: 1\ntargets: R18\n-->\n"
        env = {k: v for k, v in os.environ.items() if k not in ("AI_AGENT", "CLAUDECODE", "CURSOR_AGENT")}

        def record() -> subprocess.CompletedProcess:
            self.packet.write_text("---\nkind: initiative\nlane: spec\n---\n# Decisions\n\n- status: awaiting-owner\n"
                                   "- cycle: 1\n- checked-at: 2026-01-01T00:00:00Z\n\n", encoding="utf-8")
            return subprocess.run([sys.executable, str(ROOT / "bin" / "prayog"), "ask", "record", str(self.packet),
                                   "--open"], input=body + meta, capture_output=True, text=True, env=env)
        self.owed(CAP)
        r = record()
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("bad-packet-entry", r.stdout)
        self.owed(CAP + 2)
        r = record()
        self.assertNotIn("bad-packet-entry", r.stdout)
        self.assertIn("## Q1", self.packet.read_text(encoding="utf-8"), r.stdout)


if __name__ == "__main__":
    unittest.main()
