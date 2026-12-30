"""prayog check on parallel tasks: which task record a build-task check reads, and the task gate's Next.

Tasks of a wave run in parallel, so an item has several task records. prayog check reads the one --task names,
else the one the checked-out task branch names ({kind}/{id}-{task}), else the only one; several and none
named is refused with the fix. The task gate has no signer, so its Next names what policy-review needs.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from prayog import manifest as pm
from prayog.commands import check
from prayog.rules.papers import task as task_lint
from prayog.rules.gates import task as task_gate
from test_build_lane import HAPPY, ID, Base  # noqa: E402

TASKS = Path("docs") / "spec" / ID / "tasks"


class ParallelTaskRecordTest(Base):
    def setUp(self) -> None:
        super().setUp()
        # a second task in flight, whose record is not finished: checking it must fail, checking TSK-W1-01 not
        (self.repo / TASKS / "TSK-W1-02.md").write_text("# Task record, not written yet\n", encoding="utf-8")

    def run_check(self, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(ROOT / "bin" / "prayog"), "check", "build-task", ID,
                               "--repo", str(self.repo), "--json", *extra], capture_output=True, text=True)

    def test_task_names_the_record(self) -> None:
        r = json.loads(self.run_check("--task", "TSK-W1-01").stdout)
        self.assertEqual(r["verdict"], "PASS", r["findings"])
        self.assertEqual(r["handoff"]["path"], f"{TASKS.as_posix()}/TSK-W1-01.md")
        bad = json.loads(self.run_check("--task", "TSK-W1-02").stdout)
        self.assertEqual(bad["verdict"], "FAIL")
        self.assertNotIn("ambiguous-task", [f["code"] for f in bad["findings"]])
        gone = json.loads(self.run_check("--task", "TSK-W1-09").stdout)
        self.assertEqual(gone["findings"][0]["code"], "missing-artifact")

    def test_several_records_and_no_task_named_is_refused(self) -> None:
        r = json.loads(self.run_check().stdout)
        self.assertEqual(r["verdict"], "FAIL")
        f = r["findings"][0]
        self.assertEqual(f["code"], "ambiguous-task")
        self.assertIn("TSK-W1-01, TSK-W1-02", f["message"])
        self.assertIn("pass --task", f["message"])

    def test_the_task_branch_names_the_record(self) -> None:
        g = lambda *a: subprocess.run(["git", "-C", str(self.repo), *a], check=True, capture_output=True)  # noqa: E731
        g("init", "-q"); g("checkout", "-qb", f"initiative/{ID}-TSK-W1-01")
        # (in a checkout task_lint also checks the recorded commits, which the fixture does not hold)
        for task in ("TSK-W1-01", "TSK-W1-02"):
            g("checkout", "-qB", f"initiative/{ID}-{task}")
            r = check.check_step("build-task", ID, self.repo)
            self.assertNotIn("ambiguous-task", [f["code"] for f in r["findings"]])
            self.assertEqual(r["handoff"]["path"], f"{TASKS.as_posix()}/{task}.md")

    def test_one_record_needs_no_task(self) -> None:
        (self.repo / TASKS / "TSK-W1-02.md").unlink()
        self.assertEqual(json.loads(self.run_check().stdout)["verdict"], "PASS")


class BuilderReadsTest(Base):
    """The builder follows the repo's coding rules and the commit and open-PR skills, so it may declare them."""

    def findings(self, *reads: str) -> list[str]:
        record = self.repo / TASKS / "TSK-W1-01.md"
        text = record.read_text(encoding="utf-8")
        extra = "".join(f"{json.dumps(r)}, " for r in reads)
        changed, n = re.subn(r'("read":\s*\[\s*)', lambda m: m.group(1) + extra, text, count=1)
        self.assertEqual(n, 1)
        record.write_text(changed, encoding="utf-8")
        r = check.check_step("build-task", ID, self.repo)
        record.write_text(text, encoding="utf-8")
        return [f["message"] for f in r["findings"] if f["code"] == "borrowed-answer"]

    def test_coding_rules_and_step_skills_are_in_scope(self) -> None:
        self.assertEqual(self.findings("constitution/architecture.mdc",
                                       ".claude/skills/commit-workspace/SKILL.md",
                                       ".claude/skills/open-pr/SKILL.md",
                                       "prayog-skills/skills/forge/open-pr/SKILL.md", "CLAUDE.md", "../CLAUDE.md"), [])

    def test_other_skills_and_the_harness_are_not_refused(self) -> None:
        """Outside the scope, but no forbidden kind: listed for the reviewer (test_read_warnings)."""
        r = "prayog-skills/prayog/rules/papers/task.py"
        self.assertEqual(self.findings(r), [], r)
        self.assertFalse(pm.in_read_scope(r, task_lint.FIXED_READS, ID, "build-task"), r)
        # under .claude, only what the step's scope names
        for r in (".claude/skills/review-change/SKILL.md", ".claude/skills/open-pr", ".claude/skills/open-pr/**"):
            self.assertEqual(len(self.findings(r)), 1, r)

    def test_the_own_change_review_is_in_scope_and_another_tasks_is_not(self) -> None:
        self.assertEqual(self.findings(f"docs/spec/{ID}/reviews/TSK-W1-01.md"), [])
        self.assertEqual(len(self.findings(f"docs/spec/{ID}/reviews/TSK-W1-02.md")), 1)

class ClosedPullRequestTest(unittest.TestCase):
    def facts(self, state: str, pr: str | None) -> tuple:
        view = json.dumps({"number": 7, "state": state, "commits": []})
        with mock.patch.object(task_gate.forge, "unread", return_value=""), \
                mock.patch.object(task_gate, "_gh", side_effect=lambda repo, *a: view if a[:2] == ("pr", "view")
                                  else ""), \
                mock.patch.object(task_gate.pr_facts, "graphql_commits", return_value={}):
            return task_gate.fetch(ROOT, pr)

    def test_a_closed_pull_request_of_the_branch_is_not_the_task_pr(self) -> None:
        got, why = self.facts("CLOSED", None)
        self.assertIsNone(got)
        self.assertIn("#7, is closed", why)

    def test_open_or_named_is_read(self) -> None:
        self.assertEqual(self.facts("OPEN", None)[0]["number"], 7)
        self.assertEqual(self.facts("CLOSED", "7")[0]["number"], 7)


class TaskGateNextTest(Base):
    def test_next_names_the_level_not_a_sign(self) -> None:
        f = self.tmp / "pr.json"
        f.write_text(json.dumps(HAPPY), encoding="utf-8")
        os.environ["PRAYOG_PR_JSON"] = str(f)
        r = check.check_gate("task", ID, self.repo, "initiative", [])
        self.assertEqual(r["verdict"], "PASS", r["findings"])
        line = r["next"][0]
        self.assertNotIn("commit the drop", line)
        self.assertNotIn("(none", line)
        self.assertIn("no one signs the task gate; its pull request merges on an approval of its head by someone "
                      "who is not its author or last pusher and task/verified added by someone who is not an author "
                      "(task_gates.levels.verified)", line)
        self.policy(task_gate="reviewed")
        line = check.check_gate("task", ID, self.repo, "initiative", [])["next"][0]
        self.assertIn("who is not its author or last pusher (task_gates.levels.reviewed)", line)

    def test_a_signed_gate_leaves_its_approval_to_its_pull_request(self) -> None:
        r = check.check("spec", "INIT-FX-030", ROOT / "tests" / "fixtures" / "spec-lane" / "base" / "fx-api")
        self.assertEqual(r["next"], [])  # only a gate no one signs names how it passes


if __name__ == "__main__":
    unittest.main()
