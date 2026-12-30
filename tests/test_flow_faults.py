"""Faults met while running a whole item through the flow, each reproduced here."""
from __future__ import annotations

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
sys.path.insert(0, str(ROOT / "tests"))

from prayog import manifest as pm
from prayog.commands import check, upstream
import test_ask
import test_board_links as boards
import test_build_lane as build
import test_check_task as tasks
import test_contract_lane as contracts
from support import fake_gh, git, programme


class CheckAtARefReadsTheIntegrationBranch(unittest.TestCase):
    """--ref checks a copy of the tree; the copy still knows the repo's branches."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        programme(self.tmp / "tst-meta", {"tst-design": "solution-design"})
        self.repo = self.tmp / "tst-design"
        (self.repo / "docs").mkdir(parents=True)
        (self.repo / "docs" / "a.md").write_text("signed\n", encoding="utf-8")
        git(self.repo, "init", "-q", "-b", "develop")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "seed")

    def test_the_copy_reads_what_the_repo_reads(self) -> None:
        sha = git(self.repo, "rev-parse", "HEAD")
        copy, root = pm.tree_at(self.repo, sha)
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        self.assertEqual(pm.integration_ref(copy), "develop")
        self.assertEqual(pm.signed_text(copy, "docs/a.md"), "signed\n")
        self.assertFalse(pm.uncommitted(copy / "docs" / "a.md"))
        self.assertEqual(git(self.repo, "worktree", "list").count("\n"), 0)   # nothing registered in the repo
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")


class TheOwnerResolvesAContractsPacket(contracts.Lane):
    PACKET = f"docs/contracts/{contracts.ID}/CTR-01-decisions.md"

    def packet(self) -> None:
        (self.api / self.PACKET).write_text("# Decisions\n\n- status: resolved\n- cycle: 1\n", encoding="utf-8")
        for k in (("init", "-q", "-b", "develop"), ("add", "-A"), ("commit", "-qm", "seed"),
                  ("switch", "-qc", f"initiative/{contracts.ID}-contract-CTR-01")):
            git(self.api, *k)

    def test_check_finds_the_contracts_packet(self) -> None:
        self.packet()
        r = check.check_step("resolve-decisions", contracts.ID, self.api)
        self.assertEqual((r["handoff"] or {}).get("path"), self.PACKET, r["findings"])

    def test_upstream_accepts_the_contracts_branch(self) -> None:
        self.packet()
        self.assertEqual(upstream.wrong_branch("resolve-decisions", contracts.ID, self.api), [])
        git(self.api, "switch", "-q", "develop")
        got = upstream.wrong_branch("resolve-decisions", contracts.ID, self.api)
        self.assertIn(f"initiative/{contracts.ID}-contract-CTR-01", got[0])


class AnOptionIsAnsweredWithItsLetter(unittest.TestCase):
    def record(self, answer: str) -> subprocess.CompletedProcess:
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        log = Path(d) / "INIT-X-001" / "questions.md"
        log.parent.mkdir()
        return test_ask.run("record", str(log), text=test_ask.BODY + test_ask.META.format(answer=answer))

    def test_an_options_text_without_its_letter_is_refused(self) -> None:
        r = self.record("Add the prefix to the public list.")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("missing-letter: the answer repeats option A", r.stdout)

    def test_the_letter_and_the_owners_own_words_pass(self) -> None:
        for answer in ("A — Add the prefix to the public list", "Put it behind the gateway instead"):
            with self.subTest(answer=answer):
                r = self.record(answer)
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_the_gate_says_the_letter_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "q.md"
            log.write_text(contracts.FIT.format(fit="fits", by="owner"), encoding="utf-8")
            fit = pm.consumer_fits(log)["tst-web"]
            self.assertFalse(fit["fits"])
            self.assertTrue(fit["no_letter"])


class TheTicketSearchIsTriedAgain(unittest.TestCase):
    def test_one_failed_search_is_not_unread(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            git(tmp, "init", "-q")
            git(tmp, "remote", "add", "origin", "https://github.com/org/x.git")
            flag = tmp / "failed-once"
            env = fake_gh(tmp, f"import os\nif not os.path.exists({str(flag)!r}):\n"
                               f"    open({str(flag)!r}, 'w').close(); sys.exit(1)\nprint('[]')")
            old = dict(os.environ)
            os.environ.update(env | {"PRAYOG_FORGE": "gh"})
            try:
                self.assertEqual(pm.item_hold(tmp, "INIT-TST-001"), (None, ""))
            finally:
                os.environ.clear()
                os.environ.update(old)
            self.assertTrue(flag.exists())


class BoardLinksReadsTheProgrammeItIsGiven(boards.Fixture):
    def args(self, programme_file: Path) -> list[str]:
        return ["prs", "--id", boards.ID, "--kind", "initiative", "--item", boards.ITEM,
                "--programme", str(programme_file), "--repo", "org/shop-meta"]

    def script(self) -> str:
        return f"print(json.dumps(json.loads({json.dumps(boards.PRS['org/shop-meta'])!r})))"

    def test_a_copy_outside_its_folder_gives_the_same_lanes(self) -> None:
        copy = self.tmp / "programme.json"
        shutil.copy(boards.PROGRAMME, copy)
        r = self.run_links(self.script(), *self.args(copy))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)[0]["gate"], "prd")

    def test_a_repo_it_gives_no_role_is_refused(self) -> None:
        empty = self.tmp / "programme.json"
        empty.write_text("{}", encoding="utf-8")
        r = self.run_links(self.script(), *self.args(empty))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("no-role: org/shop-meta", r.stdout)


class ATaskWithNoPaperYet(build.Base):
    """The task named by --task or the branch is the one checked, though other tasks have papers."""

    def test_the_branch_names_a_task_with_no_record(self) -> None:
        git(self.repo, "init", "-q")
        git(self.repo, "checkout", "-qb", f"initiative/{build.ID}-TSK-W1-02")
        r = check.check_step("build-task", build.ID, self.repo)
        self.assertEqual([f["code"] for f in r["findings"]], ["missing-artifact"], r)
        self.assertIn("TSK-W1-02", r["findings"][0]["message"])

    def test_a_task_never_reviewed_is_not_called_done(self) -> None:
        (self.repo / "docs" / "spec" / build.ID / "reviews" / "TSK-W1-01.md").unlink()
        r = check.check_step("review-change", build.ID, self.repo, at={"task": "TSK-W1-01"})
        self.assertEqual(r["verdict"], "FAIL", r)
        self.assertEqual([f["code"] for f in r["findings"]], ["missing-artifact"])


class HomePathsAreWarnedBeforeTheyAreCommitted(build.Base):
    def warned(self, text: str) -> list[str]:
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "seed")
        record = self.record()
        record.write_text(record.read_text(encoding="utf-8") + f"\n{text}\n", encoding="utf-8")
        r = check.check("build-task", build.ID, self.repo, at={"task": "TSK-W1-01"})
        got = [f["message"] for f in r["findings"] if f["code"] == "home-path"]
        self.assertTrue(not got or r["verdict"] == "FAIL", r)
        return got

    def test_a_home_directory_path_is_named_by_file_and_line_only(self) -> None:
        for text in ("see /home/someone/code/app", "see /Users/someone/code", r"see C:\Users\someone\code"):
            with self.subTest(text=text):
                shutil.rmtree(self.repo / ".git", ignore_errors=True)
                got = self.warned(text)
                self.assertEqual(len(got), 1, got)
                self.assertIn("TSK-W1-01.md", got[0])
                self.assertNotIn("someone", got[0])

    def test_other_paths_say_nothing(self) -> None:
        self.assertEqual(self.warned("~/code/app, /home/<user>/app, https://x.example/home/a/b, src/home/a/b"), [])


class EachTestNamesItsFault(build.Base):
    """A case names the fault its test must catch; the record says it was put in. Papers without are warned."""

    def test_older_papers_are_warned_never_refused(self) -> None:
        cases = self.repo / "docs" / "spec" / build.ID / "test-cases.md"
        m = json.loads(build.J.search(cases.read_text(encoding="utf-8")).group(1))
        self.assertFalse(any("fault" in c for c in m["cases"]))
        r = check.check("build-task", build.ID, self.repo, at={"task": "TSK-W1-01"})
        self.assertEqual(r["verdict"], "PASS", r["findings"])
        self.assertFalse([w for w in r["warnings"] if w.startswith("no-fault-shown")])

    def test_a_case_with_a_fault_wants_it_shown(self) -> None:
        cases = self.repo / "docs" / "spec" / build.ID / "test-cases.md"
        text = cases.read_text(encoding="utf-8")
        m = json.loads(build.J.search(text).group(1))
        for c in m["cases"]:
            c["fault"] = "nothing is sent"
        cases.write_text(build.J.sub(lambda _: "```json\n" + json.dumps(m) + "\n```", text), encoding="utf-8")

        def warned() -> list[str]:
            r = check.check("build-task", build.ID, self.repo, at={"task": "TSK-W1-01"})
            self.assertEqual(r["verdict"], "PASS", r["findings"])
            return [w for w in r["warnings"] if w.startswith("no-fault-shown")]
        self.assertTrue(warned())
        self.edit_manifest(lambda d: [c.update(fault="removed the send; the test failed") for c in d["cases"]])
        self.assertEqual(warned(), [])


if __name__ == "__main__":
    unittest.main()
