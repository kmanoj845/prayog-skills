"""A read outside the scope fails only when its kind is forbidden; any other is a warning for the reviewer."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from prayog import manifest as pm

OWN = "INIT-TST-001"
OTHER = "INIT-TST-002"
LANE = ["docs/prd/{own}/*.md", "docs/readiness/{own}/*", "tests/*"]
# the judges of a paper whose validator checks `read` (a plan and a closeout declare none)
REVIEW_SKILLS = ("review-change", "review-spec", "review-solution", "review-contract", "run-readiness",
                 "evaluate-prd", "evaluate-solution")

FORBIDDEN = {
    "another item's paper": [
        f"docs/spec/{OTHER}/spec.md", f"docs/prd/{OTHER}.md", f"docs/spec/{OTHER}/notes.md",
        f"docs/spec/{OTHER}", "docs/spec/*/spec.md", "docs/spec", "docs",
        f"contracts/{OTHER}-CTR-01/v1/contract.md", f"_compare/{OTHER}/spec.md",
    ],
    "another task's record": [
        f"docs/spec/{OWN}/tasks/TSK-W1-02.md", f"docs/spec/{OWN}/tasks",
    ],
    "a review file": [
        f"docs/spec/{OWN}/review.md", f"docs/spec/{OWN}/reviews/TSK-W1-02.md", f"docs/spec/{OWN}/reviews",
        f"docs/solution/{OWN}-review.md", f"docs/plan/{OWN}-review.md", f"docs/contracts/{OWN}/CTR-01-review.md",
        f"docs/spec/{OWN}/closeout/reviews/W1.md", f"docs/solution/{OWN}/evaluation.md",
    ],
    "a saved copy of an earlier run's output": [
        "_compare/runs/1.md", "../meta/_compare/runs/report.md", "tests/../_Compare/runs/1.md", "_compare",
    ],
    "a chat transcript": [
        "~/.cursor/projects/x/agent-transcripts/a.jsonl", "~/.claude/projects/p/0f.jsonl",
        ".claude/projects/x.jsonl", "~/.claude/projects/p", "~/.claude/history.jsonl",
        "~/.codex/sessions/2027/a.jsonl", "agent-transcripts/run-1.jsonl", ".specstory/history/a.md",
        "/tmp/run/transcripts/a.jsonl", ".aider.chat.history.md",
    ],
    "an agent memory note": [
        "~/.claude/projects/p/memory/MEMORY.md", "~/.claude/projects/p/memory/a-note.md", "MEMORY.md",
        ".claude/agent-memory/builder/notes.md", "~/.codex/memories/a.md", "memory-bank/progress.md",
    ],
}

SPELLINGS = [
    f"/srv/work/repo/docs/spec/{OTHER}/spec.md", f"~/repo/docs/spec/{OTHER}/spec.md",
    f"./docs/spec/{OTHER}/spec.md", f"docs//spec/{OTHER}/spec.md", f"tests/../docs/spec/{OTHER}/spec.md",
    f"tests/../../repo/docs/spec/{OTHER}/spec.md", f"DOCS/Spec/{OTHER}/SPEC.md", f"docs\\spec\\{OTHER}\\spec.md",
    f"docs%2Fspec%2F{OTHER}%2Fspec.md", f"acme/api:docs/spec/{OTHER}/spec.md",
    f"file:///srv/repo/docs/spec/{OTHER}/spec.md", f" docs/spec/{OTHER}/spec.md/ ",
    "tests/../.claude/projects/p/a.jsonl", "tests/x/../../.claude/projects/p/memory/a.md",
    "prayog-skills/skills/run-readiness/../../../docs/spec/INIT-TST-002/spec.md",
]

# this item's own review and task record: in scope with repo_wide, forbidden where the scope names its reads
OWN_SPELLINGS = [f"tests/../docs/spec/{OWN}/reviews/TSK-W1-02.md", f"tests/../docs/spec/{OWN}/tasks/TSK-W1-02.md"]

ALLOWED = {
    "instructions": ["CLAUDE.local.md", "sub/CLAUDE.md", "~/.claude/CLAUDE.md"],
    "a settings or build file": [".claude/settings.json", "pyproject.toml", "Makefile", ".env.example",
                                 "../other/package.json"],
    "a skill not listed": [".claude/skills/write-prd/SKILL.md", "prayog-skills/skills/write-prd/SKILL.md",
                           "prayog-skills/bin/prayog check"],
    "a saved copy of command output": ["~/.claude/projects/p/0f/tool-results/abc.txt",
                                       "/tmp/claude-1/p/0f/scratchpad/pytest.log"],
    "another own-item file": [f"docs/spec/{OWN}/spec.md", "src/app/transcripts.py", "src/memory/cache.py"],
}


def judged(read: str, at: Path | None = None) -> tuple[list[str], list[str]]:
    pm.warnings()
    errs = pm.read_scope([read], LANE, OWN, "run-readiness", at=at)
    return errs, pm.warnings()


class ForbiddenKindsStayErrors(unittest.TestCase):
    def test_each_forbidden_kind(self) -> None:
        for kind, reads in FORBIDDEN.items():
            for r in reads:
                with self.subTest(kind=kind, read=r):
                    errs, warns = judged(r)
                    self.assertEqual(errs, [f"borrowed-answer: read {r!r} is outside the read scope"])
                    self.assertEqual(warns, [])

    def test_another_spelling_of_a_forbidden_file(self) -> None:
        for r in SPELLINGS:
            for repo_wide in (False, True):
                with self.subTest(read=r, repo_wide=repo_wide):
                    pm.warnings()
                    errs = pm.read_scope([r], LANE, OWN, "run-readiness", repo_wide=repo_wide, siblings=repo_wide)
                    self.assertEqual(len(errs), 1, (errs, pm.warnings()))

    def test_another_spelling_of_an_own_review_or_record(self) -> None:
        for r in OWN_SPELLINGS:
            with self.subTest(read=r):
                self.assertEqual(len(judged(r)[0]), 1)

    def test_a_symlink_to_a_forbidden_file(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            (repo / ".git").mkdir()
            target = repo / "docs" / "spec" / OTHER
            target.mkdir(parents=True)
            (target / "spec.md").write_text("x\n", encoding="utf-8")
            (repo / "notes").mkdir()
            os.symlink(target / "spec.md", repo / "notes" / "a.md")
            os.symlink(target, repo / "tests")
            paper = repo / "docs" / "readiness" / OWN / "report.md"
            for r in ("notes/a.md", "tests/spec.md"):
                with self.subTest(read=r):
                    self.assertEqual(len(judged(r, at=paper)[0]), 1)

    def test_a_non_string_read_is_an_error(self) -> None:
        self.assertEqual(len(pm.read_scope([3], LANE, OWN)), 1)


class OtherReadsAreWarnings(unittest.TestCase):
    def test_each_allowed_kind(self) -> None:
        for kind, reads in ALLOWED.items():
            for r in reads:
                with self.subTest(kind=kind, read=r):
                    errs, warns = judged(r)
                    self.assertEqual(errs, [])
                    self.assertEqual(len(warns), 1, warns)
                    self.assertTrue(warns[0].startswith("read-outside-scope: "), warns)
                    self.assertIn(repr(r), warns[0])

    def test_a_read_in_scope_says_nothing(self) -> None:
        for r in (f"docs/prd/{OWN}/1.md", "tests/unit/test_a.py", "prayog-skills/workflow.yaml"):
            with self.subTest(read=r):
                self.assertEqual(judged(r), ([], []))

    def test_the_probe_for_a_quote_source_stays_strict_and_silent(self) -> None:
        pm.warnings()
        self.assertFalse(pm.in_read_scope("pyproject.toml", LANE, OWN))
        self.assertTrue(pm.in_read_scope(f"docs/prd/{OWN}/1.md", LANE, OWN))
        self.assertEqual(pm.warnings(), [])


class CheckShowsTheWarning(unittest.TestCase):
    def test_the_check_passes_and_lists_the_read(self) -> None:
        from prayog.commands import check
        fixture = ROOT / "tests" / "fixtures" / "build-lane"
        sys.path.insert(0, str(ROOT / "tests"))
        import test_check_task as ct
        case = ct.BuilderReadsTest("test_coding_rules_and_step_skills_are_in_scope")
        self.assertTrue(fixture.is_dir())
        case.setUp()
        try:
            record = case.repo / ct.TASKS / "TSK-W1-01.md"
            text = record.read_text(encoding="utf-8")
            record.write_text(re.sub(r'("read":\s*\[\s*)', lambda m: m.group(1) + '"pyproject.toml", ', text,
                                     count=1), encoding="utf-8")
            r = check.check("build-task", ct.ID, case.repo, at={"task": "TSK-W1-01"})
        finally:
            case.tearDown()
        self.assertEqual(r["verdict"], "PASS", r["findings"])
        found = [w for w in r["warnings"] if w.startswith("read-outside-scope: ")]
        self.assertEqual(len(found), 1, r["warnings"])
        self.assertIn("TSK-W1-01.md", found[0])
        self.assertIn("WARN  read-outside-scope:", check.render_text(r))


class ReviewersAnswerEachWarning(unittest.TestCase):
    def test_every_review_skill_says_so(self) -> None:
        for name in REVIEW_SKILLS:
            with self.subTest(skill=name):
                text = " ".join((ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8").split())
                self.assertIn("read-outside-scope", text)
                self.assertIn("one line", text)
                self.assertIn("blocking", text)


if __name__ == "__main__":
    unittest.main()
