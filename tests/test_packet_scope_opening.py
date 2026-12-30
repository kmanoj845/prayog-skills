"""Over the decision cap, the packet's one opening scope-change entry is a question of its own: it needs no `from`
or `provisional`. Its recommended option is the smaller phase, the only answer that changes the item. Nothing else
is relaxed."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from prayog import manifest as pm  # noqa: E402
from prayog.rules.papers import readiness as readiness_lint  # noqa: E402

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

    def test_a_round_spelled_another_way_is_the_same_round(self):
        for again in ("01", "001", "1.0"):
            errs = self.problems(scope(1), scope(2, rnd=again), *self.others(CAP + 1, start=3))
            self.assertEqual(self.unsourced(errs), ["Q2"], again)

    def test_an_entry_of_a_round_spelled_another_way_still_counts(self):
        text = entry(2, rnd="01", answer="")
        self.assertEqual(pm.packet_status(pm.question_blocks(text), 1), "awaiting-owner")
        errs = self.problems(scope(), *self.others(CAP + 1, rnd="01"))
        self.assertEqual(self.unsourced(errs), [])

    def test_only_cutting_to_the_smaller_phase_changes_the_item(self):
        def changed(**kw) -> bool:
            return pm.packet_changed(pm.question_blocks(scope(**kw))[0])
        rec = "B — fewer decisions at once"
        self.assertTrue(changed(recommendation=rec, answer="B — a smaller phase"))
        self.assertFalse(changed(recommendation=rec, answer="A — all of it"))
        self.assertTrue(changed(recommendation=rec, answer="only reading, then the rest"))  # not identifiable
        self.assertTrue(changed(recommendation=rec, answer="", **{"send-back": "say more"}))
        self.assertFalse(changed(recommendation=rec, answer=""))

    def test_the_opening_entry_offers_the_smaller_phase_or_all_of_it(self):
        options = ("- options:\n\n| | Choice | Pros | Cons |\n|---|---|---|---|\n| **A** | smaller | a | b |\n"
                   "| **B** | all | a | b |\n")
        third = options + "| **C** | smaller still | a | b |\n"
        self.assertEqual(self.problems_of(scope() + options), [])
        self.assertTrue(self.problems_of(scope() + third))

    def problems_of(self, first: str) -> list[str]:
        return [e for e in self.problems(first, *self.others(CAP + 1)) if e.startswith("bad-packet-opening")]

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


class ReadinessAfterTheOpeningAnswer(unittest.TestCase):
    """Downstream: keeping the full scope lets a correct run go on; only the cut reshapes."""
    FX = ROOT / "tests" / "fixtures" / "readiness" / "good-owner-resolved"
    ITEM = "INIT-FX-030"

    def next_step(self, answer: str | None, action: str) -> list[str]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ws = Path(tmp.name) / "ws"
        shutil.copytree(self.FX, ws)
        report = ws / "docs" / "readiness" / self.ITEM / "report.md"
        if answer:
            packet = report.with_name("decisions.md")
            head, sep, rest = packet.read_text(encoding="utf-8").partition("## Q1")
            rest = re.sub(r"^## Q(\d+)", lambda m: f"## Q{int(m.group(1)) + 1}", sep + rest, flags=re.M)
            opening = ("## Q1 — A smaller phase · round 1, 1 of 3\n\n- question: Build less first?\n"
                       "- recommendation: A — fewer decisions at once\n- options:\n\n"
                       "| option | text | pros | cons |\n|---|---|---|---|\n"
                       "| **A** | A smaller phase | fewer decisions | later work |\n"
                       "| **B** | All of it | one phase | a long packet |\n\n- raiser: product-manager\n"
                       f"- blocks: true\n- kind: scope-change\n- answer: {answer}\n- answered-by: owner\n"
                       "- round: 1\n- applies-to: 1\n\n")
            packet.write_text(head + opening + rest, encoding="utf-8")
        text = report.read_text(encoding="utf-8")
        block = re.search(r"```json\n(.*?)\n```", text, re.S)
        m = json.loads(block.group(1))
        m["recommend"]["action"] = action
        m["recommend"]["n"] = None if action == "reshape" else m["recommend"]["n"]
        report.write_text(text[:block.start(1)] + json.dumps(m, indent=2) + text[block.end(1):], encoding="utf-8")
        return [e for e in readiness_lint.lint(report) if e.startswith("wrong-next-step")]

    def test_keeping_the_full_scope_lets_the_run_go_on(self):
        self.assertEqual(self.next_step(None, "handover"), [])
        self.assertEqual(self.next_step("B — All of it", "handover"), [])

    def test_cutting_to_the_smaller_phase_reshapes(self):
        self.assertTrue(self.next_step("A — A smaller phase", "handover"))
        self.assertEqual(self.next_step("A — A smaller phase", "reshape"), [])


if __name__ == "__main__":
    unittest.main()
