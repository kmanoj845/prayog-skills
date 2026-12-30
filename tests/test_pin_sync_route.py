"""A feature/{id} branch takes a pull request from the integration branch for a harness pin sync, and nothing else."""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from prayog.ci import github as pg  # noqa: E402
from prayog.rules import policy as pe  # noqa: E402
from test_policy import FEATURE, HEAD, TASK, FakeGitHub, cfg, codes, facts  # noqa: E402


def changed(*paths, status="modified") -> list[dict]:
    return [{"filename": p, "status": status} for p in paths]


PIN = ("prayog-skills", ".github/prayog/policy.json", ".prayog/programme.json")


def sync(files, base=FEATURE, head="develop", own=True) -> pe.Verdict:
    return pe.evaluate(cfg(), facts(head, base, files=files, own_head=own))


def test_a_pin_sync_from_the_integration_branch_passes() -> None:
    for files in (changed("prayog-skills"), changed(*PIN)):
        v = sync(files)
        assert v.ok, v.why


@pytest.mark.parametrize("extra", ["src/app.py", "docs/prd/x.md", "README.md", ".gitmodules", "prayog-skills-x",
                                   "prayog-skills/x.py", ".githubx/a", ".claude/settings.json", "config/app.yml"])
def test_anything_beside_the_pin_is_refused(extra) -> None:
    assert codes(sync(changed(*PIN, extra))) == {"wrong-branch"}


def test_harness_changes_without_the_pin_are_refused() -> None:
    for files in (changed(".github/workflows/ci.yml"), changed(".prayog/programme.json"), []):
        assert codes(sync(files)) == {"wrong-branch"}, files


def test_a_file_moved_into_the_harness_is_refused() -> None:
    files = changed("prayog-skills") + [{"filename": ".github/x.py", "previous_filename": "src/app.py",
                                         "status": "renamed"}]
    assert codes(sync(files)) == {"wrong-branch"}


def test_a_list_the_forge_may_have_cut_is_refused() -> None:
    assert codes(sync(changed("prayog-skills", *[f".github/f{i}" for i in range(2999)]))) == {"wrong-branch"}


@pytest.mark.parametrize("head", ["main", "develop-x", "Develop", "harness/HARNESS-EX-001", TASK.replace("-TSK-W1-01", ""),
                                  "feature/INIT-OTHER-001", "chore/pin"])
def test_only_the_integration_branch(head) -> None:
    assert not sync(changed(*PIN), head=head).ok


def test_a_branch_of_that_name_in_another_repo_is_refused() -> None:
    assert codes(sync(changed(*PIN), own=False)) == {"wrong-branch"}
    assert codes(pe.evaluate(cfg(), facts("develop", FEATURE, files=changed(*PIN)))) == {"wrong-branch"}


def test_only_a_well_formed_feature_branch() -> None:
    assert not sync(changed(*PIN), base="feature/not an id").why.startswith("develop → ")


def test_the_hold_label_still_blocks() -> None:
    v = pe.evaluate(cfg(), facts("develop", FEATURE, files=changed(*PIN), own_head=True, labels=["hold"]))
    assert codes(v) == {"held"}


@pytest.mark.parametrize("repo, ok", [("example-org/example-api", True), ("someone/example-api", False), (None, False)])
def test_the_check_reads_the_heads_repository(tmp_path, repo, ok) -> None:
    pr = {"number": 7, "head": {"sha": HEAD, "ref": "develop", "repo": repo and {"full_name": repo}},
          "base": {"ref": FEATURE}, "user": {"login": "dev"}, "labels": []}

    class Forge(FakeGitHub):
        def req(self, method, path, body=None, params=None):
            if path.endswith("/files"):
                return changed(*PIN) if (params or {}).get("page", 1) == 1 else []
            return super().req(method, path, body, params)
    gh = Forge(tmp_path, cfg(), pr)
    pg.run(gh, {"action": "opened", "pull_request": copy.deepcopy(pr)}, "url")
    assert gh.posted[-1]["state"] == ("success" if ok else "failure"), gh.posted[-1]
