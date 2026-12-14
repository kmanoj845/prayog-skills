"""GitLab-compat regression tests for the forge-skill documentation fixes.

These are documentation-content assertions, not runtime behavior tests —
prayog-skills has no ForgeClient implementation of its own to exercise
(confirmed by search; automated dispatch, if any, lives in a separate
orchestrator this repo doesn't contain). The goal here is to make sure the
GitLab guidance added alongside the GitHub examples doesn't silently
regress or get deleted in a future edit.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent

_CODE_FENCE_RE = re.compile(r"```(?:bash)?\n(.*?)```", re.DOTALL)
# The naive "encode only the last separator" bug: a placeholder immediately
# followed by a raw %2F immediately followed by another placeholder, e.g.
# {org}%2F{repo}. Breaks the moment {org} itself contains a "/" (a nested
# GitLab group path, e.g. mbl/cai/sangam) — confirmed via direct API test
# (404 vs 200). Real commands must build one fully-encoded PROJECT_PATH
# instead of concatenating a raw placeholder with a literal %2F.
_NAIVE_PERCENT_ENCODE_RE = re.compile(r"\}%2F\{")


def _bash_code_blocks(text: str) -> list[str]:
    return _CODE_FENCE_RE.findall(text)


class GitLabCompatDocsTest(unittest.TestCase):
    def test_no_naive_percent_encoding_of_nested_group_paths_in_code(self) -> None:
        """Regression guard: catches the {org}%2F{repo}-style bug that 404s
        for nested GitLab groups, found and fixed in this same round of
        edits. Only checks inside fenced code blocks — prose describing the
        anti-pattern (e.g. this very explanation) is fine."""
        for path in (ROOT / "skills").rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            for block in _bash_code_blocks(text):
                with self.subTest(file=str(path.relative_to(ROOT))):
                    self.assertNotRegex(block, _NAIVE_PERCENT_ENCODE_RE)

    def test_create_board_tickets_output_template_documents_gitlab(self) -> None:
        text = (
            ROOT
            / "skills/forge/create-board-tickets/references/output-template.md"
        ).read_text(encoding="utf-8")
        self.assertIn("### GitLab", text)
        self.assertIn("relates_to", text)
        self.assertIn("api/v4/projects", text)

    def test_create_board_tickets_output_template_documents_cross_repo_hierarchy(
        self,
    ) -> None:
        text = (
            ROOT
            / "skills/forge/create-board-tickets/references/output-template.md"
        ).read_text(encoding="utf-8")
        self.assertIn("cross-repo", text)
        # Bare #iid for same-repo, full org/repo#iid for cross-repo.
        self.assertIn("- [ ] #{iid}", text)
        self.assertIn("{org}/{wave.repo}#{iid}", text)

    def test_create_board_tickets_skill_documents_gitlab_tier_gate(self) -> None:
        text = (ROOT / "skills/forge/create-board-tickets/SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("GitLab", text)
        self.assertIn("Premium+", text)
        self.assertIn("relates_to", text)

    def test_pre_implement_documents_gitlab_spec_lgtm_check(self) -> None:
        text = (ROOT / "skills/development/pre-implement/SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("merge_requests", text)

    def test_prd_impact_map_documents_gitlab_reviewer_ids(self) -> None:
        text = (
            ROOT
            / "skills/requirements/prd-impact-map/references/output-template.md"
        ).read_text(encoding="utf-8")
        self.assertIn("reviewer_ids", text)

    def test_post_product_questions_documents_gitlab_notes_api(self) -> None:
        text = (
            ROOT / "skills/engg-reviews/post-product-questions/SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertIn("merge_requests/{N}/notes", text)

    def test_spec_implementation_plan_target_placeholder_is_forge_neutral(self) -> None:
        text = (
            ROOT
            / "skills/development/spec-implementation-plan/references/output-template.md"
        ).read_text(encoding="utf-8")
        self.assertNotIn("{github-org}", text)
        self.assertNotIn("{GitHub Project name}", text)
        self.assertIn("GitLab group path", text)

    def test_board_seed_checks_are_forge_neutral(self) -> None:
        text = (ROOT / "skills/forge/create-board-tickets/references/checks.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("GITLAB_TOKEN", text)  # B6
        self.assertIn("/-/issues/", text)  # B8 accepts GitLab issue URLs
        self.assertIn("issues_enabled", text)

    def test_board_seed_skill_gates_on_gitlab_board_and_issues(self) -> None:
        text = (ROOT / "skills/forge/create-board-tickets/SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("issues_enabled", text)
        self.assertIn("board-bind", text)
        self.assertIn("project_board.number", text)  # name-blind default board
        self.assertIn("do **not** require the name", text)
        self.assertIn("stale binding", text)
        checks = (ROOT / "skills/forge/create-board-tickets/references/checks.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("never compared with the live board", checks)
        self.assertNotIn("has GitHub Issues enabled", text)

    def test_board_seed_output_template_has_gitlab_preflight_and_proof(self) -> None:
        text = (
            ROOT
            / "skills/forge/create-board-tickets/references/output-template.md"
        ).read_text(encoding="utf-8")
        self.assertIn("api/v4/user", text)
        self.assertIn("api/v4/groups/{GROUP_PATH}/issues", text)
        self.assertIn("api/v4/groups/{GROUP_PATH}/boards", text)
        self.assertIn("{board.id}", text)  # board_url source
        self.assertIn("### Issue bodies", text)

    def test_board_seed_gitlab_label_list_dependencies_and_tasks(self) -> None:
        tpl = (
            ROOT
            / "skills/forge/create-board-tickets/references/output-template.md"
        ).read_text(encoding="utf-8")
        # group-level label + board list (project labels are rejected)
        self.assertIn("api/v4/groups/{GROUP_PATH}/labels", tpl)
        self.assertIn("boards/{BOARD_ID}/lists", tpl)
        # dependencies as text (no `blocks` on Free)
        self.assertIn("Depends on: {org}/{dep.repo}#{dep_iid}", tpl)
        # optional Task child items via GraphQL
        self.assertIn("issue_type=task", tpl)
        self.assertIn("hierarchyWidget", tpl)
        self.assertIn("NOT\n# `.iid`", tpl)  # global id, not iid
        self.assertIn("empty `## Waves` heading", tpl)
        self.assertIn("cannot** be a child of another issue", tpl)
        skill = (ROOT / "skills/forge/create-board-tickets/SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Group-level initiative label first", skill)
        self.assertIn("Dependencies as text", skill)
        self.assertIn("Optional TASK child items", skill)
        self.assertIn("Only when the human opts in", skill)

    def test_open_draft_pr_documents_gitlab_merge_requests(self) -> None:
        skill = (ROOT / "skills/forge/open-draft-pr/SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("## GitLab", skill)
        self.assertIn("Draft: ", skill)
        self.assertIn("add_labels", skill)
        self.assertIn("remove_labels", skill)
        self.assertIn("merge_requests", skill)
        note = (
            ROOT / "skills/forge/open-draft-pr/references/output-template.md"
        ).read_text(encoding="utf-8")
        self.assertNotIn("mutates GitHub only", note)
        self.assertIn("send it with the `Draft: ` prefix again", skill)

    def test_spec_implementation_plan_board_seed_text_is_forge_neutral(self) -> None:
        tpl = (
            ROOT
            / "skills/development/spec-implementation-plan/references/output-template.md"
        ).read_text(encoding="utf-8")
        self.assertNotIn("one GitHub Issue per wave", tpl)
        self.assertIn("GITLAB_TOKEN", tpl)


if __name__ == "__main__":
    unittest.main()
