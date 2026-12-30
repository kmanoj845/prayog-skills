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


# a folder or glob that takes in task records or review files, this item's own too
TAKES_THEM_IN = [f"docs/spec/{OWN}", f"docs/spec/{OWN}/", f"docs/spec/{OWN}/*", f"docs/spec/{OWN}/**",
                 f"docs/spec/{OWN}/*.md", f"docs/solution/{OWN}", f"docs/readiness/{OWN}", "**", "**/*", "*", "*.md",
                 ".", "./", "tests/..", "docs/**", "../meta/**", "../fx-api", "~", "~/**", "/**"]
AGENT_STORES = [
    "~/.claude/plans/a.md", ".cursor/plans/x.plan.md", "~/.claude/todos/a.json", "~/.claude/tasks/1/1.json",
    "~/.claude/file-history/0f/a@v1", "~/.claude/projects/p/0f/subagents/agent-a1.jsonl",
    "../.claude/projects/p/0f/subagents/agent-a1.jsonl", "/tmp/claude-1000/p/0f/tasks/a1b2.output", "~/.claude/**", "~/.claude/*",
    "~/.cline/data/tasks/1/ui_messages.json", "~/x/globalStorage/a.b/tasks/1/api_conversation_history.json",
    "~/.config/Code/User/workspaceStorage/x/chatSessions/a.json", "~/.windsurf/plans/a.md",
    "~/.opencode/sessions/a.json",
]
STILL_WARNINGS = ["~/.claude/projects/p/0f/tool-results/abc.txt", "~/.claude/projects/p/0f/tool-results/*",
                  "~/.claude/CLAUDE.md", ".claude/settings.json", "src/tasks/build.output"]


# folders and wildcards that reach into or above a papers tree, and places no read may sweep
REACHES = [
    f"docs/spec/{OWN}/tasks/TSK-W1-*", f"docs/spec/{OWN}/tasks/TSK-W1-0?.md", f"docs/spec/{OWN}/tasks/TSK-W[12]-01.md",
    f"docs/spec/{OWN}/reviews/TSK-W1-*", f"docs/*/{OWN}", f"docs/s*/{OWN}", "docs/spec/INIT-TST-00?",
    f"docs/{{spec,prd}}/{OWN}", f"docs/spec/{OWN}/closeout", f"d*/spec/{OWN}", "d?cs", "[d]ocs/spec", "contracts",
    "contracts/*", "docs/spec/**/x.md", "src/*/docs/spec", "src/*/../../docs/*", "../meta/docs/*", "../*/src/*",
    f"acme/api:docs/spec", "git@forge.test:a/b:docs/spec", "acme/api:", "acme/api:.", "https://forge.test/a/b/tree/main/docs/spec",
    f"docs%2Fspec%2F{OWN}%2Ftasks%2F%2A", f"vendor/meta/docs/spec/{OWN}", "*.*", "*.yaml",
    ".claude", ".claude/", ".claude/*", ".claude/**", "sub/.claude", "../meta/.claude", ".CLAUDE/*",
    ".claude/agent*", ".claude/pro*/x", ".claude/{agents,agent-memory}", ".claude/agent-memory",
    ".claude/agent-memory/a/MEMORY.md", ".claude/memory/x.md", ".claude/memory.json", ".claude/agent-memory.md",
    "sub/.claude/MEMORY.md", ".claude/transcripts/a.md", ".claude/projects", ".claude/projects/p/0f.jsonl",
    ".claude/plans", ".claude/plans/a.md", ".claude/skills/../plans/a.md",
    "$HOME", "${HOME}", "$HOME/", "$HOME/**", "${HOME}/projects", "$PWD", "$(pwd)/docs", "..", "../", "../..",
    "/home", "/home/", "/home/someone", "/home/first.last", "~someone", "/", "/srv/work", "~/projects",
    "/tmp", "/tmp/claude-1000", "/tmp/claude-1000/p/0f/scratchpad", "/tmp/claude-1000/p/0f/scratchpad/*",
]

# under a repo's .claude: one named file, or a folder that holds definitions only
CLAUDE_WARNINGS = [
    ".claude/settings.json", ".claude/CLAUDE.md", ".claude/skills/write-prd/SKILL.md",
    ".claude/skills/write-prd/references/a.md", ".claude/agents/reviewer.md", ".claude/skills/run-readiness",
    ".claude/skills/open-pr/**", ".claude/skills/*", ".claude/agents", "sub/.claude/x.txt",
    "../meta/.claude/settings.json", ".CLAUDE/x.md", ".claude/projects/p/0f/tool-results/a.txt",
    ".claude/projects/p/0f/tool-results/*",
]

NARROW_BUT_SAFE = [
    "src", "src/**", "src/**/*.py", "tests/*", "src/app/[id]/page.tsx", "*.toml", f"docs/prd/{OWN}",
    f"docs/prd/{OWN}/*", f"docs/intake/{OWN}", "docs/adr", "docs/adr/adr-*.md", "../meta/src/*",
]


class ReachIntoPapers(unittest.TestCase):
    def refusals(self, read: str, repo_wide: bool, at: Path | None = None, lane=LANE) -> list[str]:
        pm.warnings()
        return pm.read_scope([read], lane, OWN, "run-readiness", repo_wide=repo_wide, siblings=repo_wide, at=at)

    def test_refused(self) -> None:
        for r in REACHES:
            for repo_wide in (False, True):
                with self.subTest(read=r, repo_wide=repo_wide):
                    self.assertEqual(len(self.refusals(r, repo_wide)), 1, pm.warnings())

    def test_one_file_or_definitions_under_claude_warn(self) -> None:
        for r in CLAUDE_WARNINGS:
            for repo_wide in (False, True):
                with self.subTest(read=r, repo_wide=repo_wide):
                    self.assertEqual(self.refusals(r, repo_wide), [])
                    in_scope = repo_wide and r in ("sub/.claude/x.txt", ".CLAUDE/x.md")   # not the root `.claude`
                    self.assertEqual(len(pm.warnings()), 0 if in_scope else 1)

    def test_what_cannot_match_them_passes_a_repo_wide_lane(self) -> None:
        for r in NARROW_BUT_SAFE:
            with self.subTest(read=r):
                self.assertEqual(self.refusals(r, True), [])
                self.assertEqual(pm.warnings(), [])

    def test_only_exactly_the_pattern_the_scope_names(self) -> None:
        lane = ["docs/spec/{own}/*", "../*/contracts/*"]
        for r in (f"docs/spec/{OWN}/*", "../*/contracts/*"):
            self.assertEqual(self.refusals(r, True, lane=lane), [], r)
        for r in (f"docs/spec/{OWN}", f"docs/spec/{OWN}/**", f"docs/spec/{OWN}/tasks/*", "../*/contracts/**"):
            self.assertEqual(len(self.refusals(r, True, lane=lane)), 1, r)

    def test_paths_the_repo_can_answer_for(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            top = Path(d).resolve() / "work.d"
            repo = top / "repo.d"
            for p in (repo / ".git", repo / "docs" / "notes.d", repo / "src" / "app" / "[id]",
                      repo / "docs" / "spec" / OWN, top / "meta.d" / ".git", top / "meta.d" / "docs" / "spec"):
                p.mkdir(parents=True)
            (repo / "docs" / "spec" / OWN / "a[1].md").write_text("x\n", encoding="utf-8")
            os.symlink(repo / "docs" / "spec", repo / "src" / "papers")
            os.symlink(repo / "docs" / "spec" / OWN, repo / "mine")
            (repo / ".claude" / "agent-memory").mkdir(parents=True)
            (repo / ".claude" / "agent-memory" / "a.md").write_text("x\n", encoding="utf-8")
            (repo / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
            os.symlink(repo / ".claude", repo / "harness")
            os.symlink(repo / ".claude" / "agent-memory" / "a.md", repo / "note.md")
            os.symlink(repo / ".claude" / "settings.json", repo / "settings.json")
            paper = repo / "docs" / "spec" / OWN / "spec.md"
            for r in (str(top), str(top.parent), "../meta.d", "../meta.d/docs/spec", str(top / "meta.d"),
                      "src/papers", "src/papers/", "mine", f"{repo}/.claude", f"{repo}/docs/spec",
                      "harness", "harness/agent-memory/a.md", "note.md", f"{repo}/note.md"):
                with self.subTest(read=r):
                    self.assertEqual(len(self.refusals(r, True, at=paper)), 1, pm.warnings())
            for r in (f"docs/spec/{OWN}/a[1].md", f"{repo}/.claude/skills/run-readiness/SKILL.md"):
                with self.subTest(read=r):
                    self.assertEqual(self.refusals(r, True, at=paper), [])
            for r in (f"{repo}/.claude/settings.json", "settings.json", "harness/settings.json"):
                with self.subTest(read=r):
                    self.assertEqual(self.refusals(r, False, at=paper), [])
                    self.assertEqual(len(pm.warnings()), 1)

def absolute_repo(d: str) -> tuple[Path, Path]:
    """A repo with a clone beside it, and the path of a paper in it."""
    top = Path(d).resolve() / "work"
    repo = top / "repo"
    for p in (repo / ".git", repo / "src" / "app", repo / "tests", repo / "docs" / "prd" / OWN,
              repo / "docs" / "spec" / OWN, top / "meta" / ".git", top / "meta" / "src"):
        p.mkdir(parents=True)
    return repo, repo / "docs" / "spec" / OWN / "spec.md"


class AbsolutePathsInTheRepo(unittest.TestCase):
    """An absolute path into the reader's own repo, or a clone beside it, is judged as the relative one."""

    RELATIVE = [*NARROW_BUT_SAFE, "src/", "src/app", "tests", "src/app/main.py", "pyproject.toml",
                "docs/spec", "docs", f"docs/spec/{OWN}", f"docs/spec/{OTHER}/spec.md", ".claude", "**", "*",
                "docs/spec/*/spec.md", ".claude/skills/open-pr", "prayog-skills/skills/run-readiness/SKILL.md"]

    def judged(self, read: str, at: Path, repo_wide: bool) -> tuple[int, int]:
        pm.warnings()
        errs = pm.read_scope([read], LANE, OWN, "run-readiness", at=at, repo_wide=repo_wide, siblings=repo_wide)
        return len(errs), len(pm.warnings())

    def test_the_same_verdict_as_the_relative_path(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            repo, paper = absolute_repo(d)
            for r in self.RELATIVE:
                full = os.path.normpath(f"{repo}/{r}") + ("/" if r.endswith("/") else "")
                for repo_wide in (False, True):
                    with self.subTest(read=r, repo_wide=repo_wide):
                        self.assertEqual(self.judged(full, paper, repo_wide), self.judged(r, paper, repo_wide))

    def test_a_source_folder_passes(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            repo, paper = absolute_repo(d)
            for r in (f"{repo}/src", f"{repo}/src/", f"{repo}/tests", f"file://{repo}/src",
                      f"{repo.parent}/meta/src"):
                with self.subTest(read=r):
                    self.assertEqual(self.judged(r, paper, True), (0, 0))

    def test_outside_and_above_stay_refused(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            repo, paper = absolute_repo(d)
            for r in (str(repo), str(repo.parent), f"{repo}/..", f"{repo}/src/../..", f"{repo}/src/*/../../docs",
                      f"{repo.parent}/nowhere/src", "/srv/other/src"):
                with self.subTest(read=r):
                    self.assertEqual(self.judged(r, paper, True), (1, 0))


# a glob whose file type no paper has
TYPED_GLOBS = ["**/*.py", "**/*.ts", "**/*.tsx", "**/*.{ts,tsx}", "**/*.test.ts", "**/package.json", "**/*.PY",
               "*/*.go", "**/test_*.py", "docs/**/*.py", "docs/spec/**/*.py", "../meta/**/*.py"]
UNTYPED_GLOBS = ["**/*", "**/*.md", "**/*.yaml", "**/*.yml", "**/*.MD", "**/*.{ts,md}", "**/*.py*", "**/*.?d",
                 "**/*.m[d]", "**/*.*", "**/tasks", "**/reviews", "**/*.py/", "**/*.jsonl", "**/*.output",
                 "../../**/*.py", "~/**/*.py", "/srv/**/*.py", ".claude/**/*.py",
                 f"docs/spec/{OTHER}/*.py", "**/*.{md}", "**/{a,b}"]


class GlobsOfAFileTypeNoPaperHas(unittest.TestCase):
    def test_they_cannot_take_in_a_paper(self) -> None:
        for r in TYPED_GLOBS:
            with self.subTest(read=r):
                pm.warnings()
                self.assertEqual(pm.read_scope([r], LANE, OWN, "run-readiness", repo_wide=True, siblings=True), [])
                self.assertEqual(pm.warnings(), [])
                errs, warns = judged(r)
                self.assertEqual((errs, len(warns)), ([], 1))

    def test_the_others_stay_refused(self) -> None:
        for r in UNTYPED_GLOBS:
            for repo_wide in (False, True):
                with self.subTest(read=r, repo_wide=repo_wide):
                    pm.warnings()
                    errs = pm.read_scope([r], LANE, OWN, "run-readiness", repo_wide=repo_wide, siblings=repo_wide)
                    self.assertEqual(len(errs), 1, pm.warnings())
        self.assertEqual(len(judged("_compare/**/*.py")[0]), 1)


# `docs` and `contracts` folders of dependencies and build output are not paper trees
NOT_PAPER_TREES = [
    "node_modules/next/dist/docs", "node_modules/next/dist/docs/**", "node_modules/a/docs/*.md",
    "node_modules/a/contracts/*", "web/node_modules/a/docs", ".next/server/docs", ".venv/lib/x/docs",
    "venv/lib/python3.12/site-packages/x/docs/**", "dist/docs/**", "build/docs", "target/docs",
    "../fx-web/node_modules/a/docs/*", "**/node_modules/a/docs/*.md", "node_modules/a/docs/reviews/a.md",
    f"node_modules/a/docs/spec/{OTHER}/spec.md",
]


class DependenciesAndBuildOutput(unittest.TestCase):
    def test_their_docs_folders_are_not_paper_trees(self) -> None:
        for r in NOT_PAPER_TREES:
            with self.subTest(read=r):
                pm.warnings()
                self.assertEqual(pm.read_scope([r], LANE, OWN, "run-readiness", repo_wide=True, siblings=True), [])
                self.assertEqual(judged(r)[0], [])

    def test_the_real_trees_and_stores_stay_refused(self) -> None:
        for r in ("node_modules/../docs", f"node_modules/../docs/spec/{OTHER}/spec.md",
                  f"docs/dist/../spec/{OTHER}/spec.md", f"vendor/meta/docs/spec/{OWN}", "{node_modules,docs}/**",
                  "node_modules/.claude/projects/p/a.jsonl",
                  f"../build/docs/spec/{OTHER}/spec.md", "../node_modules/docs"):
            for repo_wide in (False, True):
                with self.subTest(read=r, repo_wide=repo_wide):
                    pm.warnings()
                    errs = pm.read_scope([r], LANE, OWN, "run-readiness", repo_wide=repo_wide, siblings=repo_wide)
                    self.assertEqual(len(errs), 1, pm.warnings())
        for r in ("node_modules/a/memory/MEMORY.md", "build/_compare/a.md"):
            with self.subTest(read=r):
                self.assertEqual(len(judged(r)[0]), 1)


class FoldersAndAgentStores(unittest.TestCase):
    def refusals(self, read: str, repo_wide: bool, at: Path | None = None) -> list[str]:
        pm.warnings()
        return pm.read_scope([read], LANE, OWN, "run-readiness", repo_wide=repo_wide, siblings=repo_wide, at=at)

    def test_a_folder_or_glob_that_takes_in_records_or_reviews(self) -> None:
        for r in TAKES_THEM_IN:
            for repo_wide in (False, True):
                with self.subTest(read=r, repo_wide=repo_wide):
                    self.assertEqual(len(self.refusals(r, repo_wide)), 1, pm.warnings())

    def test_the_repo_named_by_its_path(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d).resolve()
            (repo / ".git").mkdir()
            paper = repo / "docs" / "spec" / OWN / "spec.md"
            for r in (str(repo), f"{repo}/", f"{repo}/**"):
                self.assertEqual(len(self.refusals(r, True, at=paper)), 1, r)

    def test_an_agent_store_or_plan_note(self) -> None:
        for r in AGENT_STORES:
            for repo_wide in (False, True):
                with self.subTest(read=r, repo_wide=repo_wide):
                    self.assertEqual(len(self.refusals(r, repo_wide)), 1, pm.warnings())

    def test_what_stays_a_warning(self) -> None:
        for r in STILL_WARNINGS:
            with self.subTest(read=r):
                self.assertEqual(self.refusals(r, False), [])
                self.assertEqual(len(pm.warnings()), 1)

    def test_a_folder_without_them_and_a_folder_the_scope_names(self) -> None:
        for r in ("src", "src/**", "tests/*", f"docs/readiness/{OWN}/*", f"docs/prd/{OWN}"):
            with self.subTest(read=r):
                self.assertEqual(self.refusals(r, True), [])
        pm.warnings()
        self.assertEqual(pm.read_scope([f"docs/spec/{OWN}/*"], ["docs/spec/{own}/*"], OWN, "write-tests"), [])


# every paper that declares `read` → who answers its warnings (None: a judge's own report, the gate's decider)
ANSWERS = {
    "outline": "run-readiness", "prd": "run-readiness", "readiness": None, "evaluate": None,
    "impact": "review-solution", "solution": "review-solution", "evaluate-solution": None, "solution-review": None,
    "contract": "review-contract", "contract-review": None, "ground": "review-spec", "spec": "review-spec",
    "tests": "review-spec", "spec-review": None, "task": "review-change",
}
OWN_REPORTS = {"run-readiness": "readiness", "evaluate-prd": "evaluate", "evaluate-solution": "evaluate-solution",
               "review-solution": "solution-review", "review-contract": "contract-review",
               "review-spec": "spec-review"}


class EveryPaperHasSomeoneToAnswer(unittest.TestCase):
    def section(self, path: str, head: str) -> str:
        text = (ROOT / path).read_text(encoding="utf-8")
        return " ".join(re.split(r"^## ", text.split(f"## {head}\n", 1)[-1], flags=re.M)[0].split())

    def test_every_validator_that_reads_is_listed(self) -> None:
        reading = {p.stem.replace("_", "-") for p in (ROOT / "prayog" / "rules" / "papers").glob("*.py")
                   if re.search(r"pm\.(read_scope|design_reads)\(", p.read_text(encoding="utf-8"))}
        self.assertEqual(reading - set(ANSWERS), set())
        table = self.section("references/manifest-core.md", "Reads outside the scope")
        for paper, who in ANSWERS.items():
            with self.subTest(paper):
                self.assertRegex(table, rf"\| `{paper}` \| {'the [a-z]+ gate.s decider' if who is None else f'`/{who}`'}")

    def test_the_judge_named_is_told_which_warnings(self) -> None:
        for paper, who in ANSWERS.items():
            if who and paper != "task":
                with self.subTest(paper):
                    self.assertIn(f"`prayog lint {paper}`", self.section(f"skills/{who}/SKILL.md", "Read warnings"))

    def test_a_judge_hands_its_own_reports_warnings_to_the_decider(self) -> None:
        for skill in OWN_REPORTS:
            with self.subTest(skill):
                text = self.section(f"skills/{skill}/SKILL.md", "Read warnings")
                self.assertIn("your own report", text)
                self.assertIn("decider", text)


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
