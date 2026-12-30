"""A read the author left off its list is judged from the runtime's read log."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prayog import manifest as pm  # noqa: E402

ID, OTHER = "INIT-EXX-001", "INIT-EXX-002"


def judged(tmp_path: Path, rows: list[tuple[str, str, str]], declared=()) -> list[str]:
    repo = tmp_path / "work" / "api"
    paper = repo / "docs" / "spec" / ID / "spec.md"
    paper.parent.mkdir(parents=True, exist_ok=True)
    (repo / ".git").mkdir(exist_ok=True)
    paper.write_text("# spec\n", encoding="utf-8")
    log = tmp_path / "work" / ".claude" / "read-log.jsonl"
    log.parent.mkdir(exist_ok=True)
    lines = [json.dumps({"agent": a, "tool": t, "path": str(paper if p == "PAPER" else repo / p)}) for a, t, p in rows]
    log.write_text("\n".join(lines) + "\nnot json\n", encoding="utf-8")
    return pm.read_scope(list(declared), ["src/*"], ID, "write-spec", at=paper)


OFF = f"docs/spec/{OTHER}/spec.md"


def test_a_forbidden_read_left_off_the_list_is_refused(tmp_path) -> None:
    got = judged(tmp_path, [("a1", "Read", OFF), ("a1", "Write", "PAPER")])
    assert len(got) == 1 and got[0].startswith("borrowed-answer") and OTHER in got[0], got


def test_reads_in_scope_and_other_agents_reads_say_nothing(tmp_path) -> None:
    assert not judged(tmp_path, [("a1", "Read", "src/app.py"), ("a2", "Read", OFF), ("a1", "Write", "PAPER")])


def test_without_a_writer_in_the_log_only_the_list_is_judged(tmp_path) -> None:
    assert not judged(tmp_path, [("a1", "Read", OFF)])
