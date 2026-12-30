"""A delegate's answer counts as the owner's, except on money and deployment."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prayog import manifest as pm  # noqa: E402


@pytest.mark.parametrize("by, kind, ok", [("owner", "budget", True), ("delegate", "exposure", True),
                                          ("delegate", "data-flow", True), ("delegate", "budget", False),
                                          ("delegate", "rollout", False), ("acting", "exposure", False),
                                          ("", "exposure", False)])
def test_who_counts_as_the_owner(by, kind, ok) -> None:
    assert pm.owner_said(by, kind) is ok


def test_a_delegate_on_a_kept_kind_is_refused() -> None:
    got = pm.answered_by_problems({"id": "Q1", "fields": {"answered-by": "delegate", "kind": "budget"}})
    assert got and got[0].startswith("owner-kept:")
    assert not pm.answered_by_problems({"id": "Q1", "fields": {"answered-by": "delegate", "kind": "exposure"}})
