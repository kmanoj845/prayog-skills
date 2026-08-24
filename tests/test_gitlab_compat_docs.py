"""GitLab-compat regression tests for the forge-skill documentation fixes.

These are documentation-content assertions, not runtime behavior tests —
prayog-skills has no ForgeClient implementation of its own to exercise
(confirmed by search; automated dispatch, if any, lives in a separate
orchestrator this repo doesn't contain). The goal here is to make sure the
GitLab guidance added alongside the GitHub examples doesn't silently
regress or get deleted in a future edit.
"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent


class GitLabCompatDocsTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
