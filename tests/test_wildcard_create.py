"""A task's declared files may name a generated file: `*` in the file name of a `create` entry, in that one folder,
matching exactly one file the task itself created. Every other use of it is refused."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from support import codes, read_warnings  # noqa: E402
from test_build_lane import ID, Base  # noqa: E402
from prayog.rules.papers import spec as spec_lint  # noqa: E402
from prayog.rules.papers import task as task_lint  # noqa: E402

DIR = "src/db/versions"
PATTERN = f"{DIR}/*_add_names.py"
MADE = f"{DIR}/3f9a1c_add_names.py"
OLD = f"{DIR}/000000_add_names.py"


class SpecEntryTest(Base):
    def problems(self, path: str, action: str = "create", context=()) -> list[str]:
        task = {"id": "TSK-W1-01", "title": "t", "kind": "feature", "implements": ["REQ-01"],
                "files": [{"path": path, "action": action}], "depends_on": [],
                "context": {"spec-sections": ["behaviour"], "code-paths": list(context)},
                "exit": {"criteria": ["c"], "proof": {"kind": "unit", "command": "x", "expected": "y"}}}
        wm = {"apiVersion": "prayog/v1", "kind": "WorkManifest", "initiative": ID,
              "estimate": {"size": "S", "why": "w"}, "work": [{"wave": 1, "tasks": [task]}]}
        found, _ = spec_lint.check_work_manifest(wm, ID, self.repo, {"behaviour": ""}, {}, {"REQ-01"})
        return [f for f in found if f.startswith(("bad-file-action", "thin-context"))]

    def test_a_wildcard_file_name_in_a_create_entry_is_accepted(self) -> None:
        for path in (PATTERN, f"{DIR}/*.py", "src/pages/[id]_*.tsx"):
            self.assertEqual(self.problems(path), [], path)

    def test_every_other_use_is_refused(self) -> None:
        for path in ("src/*/names.py", "src/**/names.py", "src/db/*/x_*.py", f"{DIR}/**", f"{DIR}/**.py", "*/x.py",
                     f"./{DIR}/*.py", "src//db/*.py", "src/./db/*.py", "src/db/../db/*.py", "../shop-web/src/*.py",
                     "/etc/*.conf", ".github/workflows/*.yml", "src/.hidden/*.py", ".prayog/*.yaml",
                     ".claude/skills/*.md", ".harness/*.yaml", "prayog-skills/*.py", "Prayog-Skills/*.py",
                     f"docs/spec/{ID}/reviews/*.md", "docs/*.md", "Docs/*.md", "constitution/*.md"):
            self.assertTrue(self.problems(path), path)

    def test_not_at_the_root_in_contracts_or_for_any_name(self) -> None:
        for path in ("*.py", "names_*.py", "contracts/*.md", "contracts/x/v1/*.md", "Contracts/x/*.yaml",
                     f"{DIR}/*", f"{DIR}/*.*", f"{DIR}/.*", f"{DIR}/.env_*"):
            self.assertIn("bad-file-action", " ".join(self.problems(path)), path)

    def test_only_create_takes_a_wildcard(self) -> None:
        for action in ("modify", "delete", "inspect"):
            self.assertIn("only a create entry", " ".join(self.problems("src/api/*.py", action)), action)

    def test_a_context_path_takes_none(self) -> None:
        self.assertTrue(self.problems(PATTERN, context=[PATTERN]))


class RecordTest(Base):
    def setUp(self) -> None:
        super().setUp()
        self.write(OLD, "# an earlier revision\n")
        self.declare({"path": PATTERN, "action": "create"})
        self.git("init", "-q", "-b", "develop")
        self.commit("base")
        self.git("checkout", "-q", "-b", f"feature/{ID}")
        self.git("checkout", "-q", "-b", f"initiative/{ID}-TSK-W1-01")

    def git(self, *args: str) -> str:
        env = {**os.environ, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@example.com",
               "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@example.com"}
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True, text=True,
                              env=env).stdout.strip()

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def write(self, rel: str, text: str = "# x\n") -> None:
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def declare(self, *entries: dict, task: int = 0) -> None:
        wm = self.repo / "docs" / "spec" / ID / "manifest.yaml"
        doc = json.loads(wm.read_text(encoding="utf-8"))
        files = doc["work"][0]["tasks"][task]["files"]
        doc["work"][0]["tasks"][task]["files"] = [f for f in files if "*" not in f["path"]
                                                  and f["path"] not in {e["path"] for e in entries}] + list(entries)
        wm.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    def lint(self, *names: str, commits: list[str] | None = None, read: list[str] = ()) -> list[str]:
        """Lint the record listing `names` beside its usual files, after committing what is in the tree."""
        sha = self.commit("work")

        def edit(m: dict) -> None:
            m["files"] = m["files"][:3] + list(names)
            m["commits"] = commits or [sha]
            m["read"] = m["read"][:7] + list(read)
        self.edit_manifest(edit)
        return task_lint.lint(self.record())

    def refused(self, *names: str, **kw) -> None:
        found = self.lint(*names, **kw)
        self.assertIn("out-of-scope-file", codes(found), found)

    def test_one_new_matching_file_is_in_scope(self) -> None:
        self.write(MADE)
        self.assertEqual(self.lint(MADE, read=[MADE]), [])
        self.assertFalse([w for w in read_warnings() if "read-outside-scope" in w])

    def with_case_tests(self, *paths: str) -> None:
        for n, path in enumerate(paths):
            case = task_lint.pm.manifest(self.record().read_text(encoding="utf-8"))[0]["cases"][n]["case"]
            self.write(path, f"# {case}\n")
        def point(m: dict) -> None:
            old = {c["test"].split("::")[0] for c in m["cases"][:len(paths)]}
            for c, p in zip(m["cases"], paths):
                c["test"] = p
            old -= {c["test"].split("::")[0] for c in m["cases"]}
            m["files"] = [f for f in m["files"] if f not in old]
        self.edit_manifest(point)

    def test_the_tasks_case_tests_in_the_folder_do_not_count(self) -> None:
        tests = [f"{DIR}/first_add_names.py", f"{DIR}/second_add_names.py"]
        self.with_case_tests(*tests)
        self.write(MADE)
        self.assertEqual(self.lint(MADE, *tests), [])
        got = task_lint.earlier_creates(self.repo, ID, "TSK-W1-02")
        self.assertIn(MADE, got)
        self.assertFalse(set(tests) & set(got))

    def test_a_generated_file_that_is_itself_the_case_test(self) -> None:
        self.with_case_tests(MADE)
        self.assertEqual(self.lint(MADE), [])

    def test_case_tests_alone_are_not_two_generated_files(self) -> None:
        tests = [f"{DIR}/first_add_names.py", f"{DIR}/second_add_names.py"]
        self.with_case_tests(*tests)
        self.refused(*tests)

    def test_no_matching_file(self) -> None:
        self.refused()

    def test_two_matching_files(self) -> None:
        self.write(MADE)
        self.write(f"{DIR}/aaaa_add_names.py")
        self.refused(MADE, f"{DIR}/aaaa_add_names.py")

    def test_a_second_file_left_out_of_the_record(self) -> None:
        self.write(MADE)
        self.write(f"{DIR}/aaaa_add_names.py")
        self.assertIn("unrecorded-file", codes(self.lint(MADE)))

    def test_a_file_that_was_there_already(self) -> None:
        self.write(OLD, "# changed\n")
        self.refused(OLD)

    def test_an_old_file_passed_off_by_listing_the_commit_that_added_it(self) -> None:
        added = self.git("log", "--format=%H", "--diff-filter=A", "--", OLD)
        self.write(OLD, "# changed\n")
        sha = self.commit("edit")
        self.refused(OLD, commits=[added, sha])

    def test_an_old_file_deleted_and_added_again(self) -> None:
        (self.repo / OLD).unlink()
        gone = self.commit("delete")
        self.write(OLD, "# new text\n")
        sha = self.commit("again")
        self.refused(OLD, commits=[gone, sha])

    def test_a_file_added_by_a_commit_the_record_does_not_list(self) -> None:
        self.write(MADE)
        self.commit("someone else's")
        self.write("src/api/suggest.py", "# mine\n")
        self.refused(MADE)

    def test_a_file_another_task_put_on_the_feature_branch(self) -> None:
        self.write(MADE)
        theirs = self.commit("earlier task")
        self.git("branch", "-f", f"feature/{ID}", "HEAD")
        self.write("src/api/suggest.py", "# mine\n")
        sha = self.commit("mine")
        self.refused(MADE, commits=[theirs, sha])

    def test_a_file_not_committed(self) -> None:
        sha = self.commit("work")
        self.write(MADE)

        def edit(m: dict) -> None:
            m["files"] = m["files"][:3] + [MADE]
            m["commits"] = [sha]
        self.edit_manifest(edit)
        self.assertIn("out-of-scope-file", codes(task_lint.lint(self.record())))

    def test_no_feature_branch_to_compare_with(self) -> None:
        self.git("branch", "-D", f"feature/{ID}")
        self.write(MADE)
        self.refused(MADE)

    def test_outside_a_checkout(self) -> None:
        self.write(MADE)
        subprocess.run(["rm", "-rf", str(self.repo / ".git")], check=True)
        self.edit_manifest(lambda m: m["files"].append(MADE))
        self.assertIn("out-of-scope-file", codes(task_lint.lint(self.record())))

    def test_a_symlink(self) -> None:
        (self.repo / MADE).symlink_to("../../api/routes.py")
        self.refused(MADE)

    def test_no_match_in_a_subfolder_or_another_folder(self) -> None:
        for name in (f"{DIR}/sub/3f_add_names.py", "src/db/3f_add_names.py", "src/db/versions2/3f_add_names.py",
                     f"{DIR}/.3f_add_names.py", f"{DIR}/3f_add_names.pyc", f"./{MADE}", PATTERN):
            with self.subTest(name):
                if "*" not in name:
                    self.write(name)
                self.refused(name)

    def test_only_the_star_is_a_wildcard(self) -> None:
        self.declare({"path": f"{DIR}/v?_[ab]*.py", "action": "create"})
        self.write(f"{DIR}/v1_a_x.py")
        self.refused(f"{DIR}/v1_a_x.py")

    def test_an_entry_of_another_action_gives_nothing(self) -> None:
        self.declare({"path": PATTERN, "action": "modify"})
        self.write(MADE)
        self.refused(MADE)

    def test_a_forbidden_folder_gives_nothing(self) -> None:
        self.declare({"path": ".github/workflows/*.yml", "action": "create"})
        self.write(".github/workflows/x.yml")
        self.refused(".github/workflows/x.yml")

    def test_a_wildcard_does_not_widen_the_read_scope(self) -> None:
        self.write(MADE)
        other = f"{DIR}/sub/deep_add_names.py"
        found = self.lint(MADE, read=[other])
        self.assertEqual(found, [])
        self.assertTrue([w for w in read_warnings() if other in w])

    def test_a_later_task_reads_the_generated_file_only(self) -> None:
        self.write(MADE)
        self.lint(MADE)
        got = task_lint.earlier_creates(self.repo, ID, "TSK-W1-02")
        self.assertIn(MADE, got)
        self.assertFalse([p for p in got if "*" in p])


if __name__ == "__main__":
    unittest.main()
