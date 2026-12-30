"""A fold that changed the judged promoted PRD is judged again before its pull request."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from prayog import manifest as pm  # noqa: E402
from prayog.rules.papers import prd  # noqa: E402

ID = "INIT-EXX-001"


def write(path: Path, decisions: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"promote": {"chosen_n": 1}, "decisions": decisions, "handoff": {"stage": "write-prd", "outcome": "folded"}}
    path.write_text("# PRD\n\n## manifest\n\n```json\n" + json.dumps(body) + "\n```\n", encoding="utf-8")
    return path


def papers(tmp_path: Path, live: list[dict], candidate: list[dict]) -> Path:
    write(tmp_path / "docs" / "prd" / ID / "1.md", candidate)
    return write(tmp_path / "docs" / "prd" / f"{ID}.md", live)


def d(stage: str, q: str) -> dict:
    return {"source_stage": stage, "q": q}


def next_line(path: Path) -> str:
    return pm.next_step("write-prd", "folded", ID, path=path)[0]


def test_an_owners_decision_or_a_later_answer_is_judged_again(tmp_path) -> None:
    for n, live in enumerate(([d("owner", "Q1")], [d("readiness", "Q2")])):
        path = papers(tmp_path / str(n), live, [])
        assert prd.fold_changed(path)
        assert next_line(path).startswith(f"Next: /run-readiness {ID}"), next_line(path)


def test_what_the_candidate_had_folded_is_not_a_change(tmp_path) -> None:
    for n, live in enumerate(([], [d("readiness", "Q2")])):
        path = papers(tmp_path / str(n), live, [d("readiness", "Q2")])
        assert not prd.fold_changed(path)
        assert "/run-readiness" not in next_line(path), next_line(path)
