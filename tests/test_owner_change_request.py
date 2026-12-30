"""An owner's review comment that asks for a change is a question entry (`from: review change-request <ref>`): the
spec gate does not pass until the spec's author lists it as folded. An informational comment holds nothing."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from prayog import manifest as pm  # noqa: E402
from prayog.rules.gates import spec as spec_gate  # noqa: E402
from test_spec_lane import FIX, ID, J  # noqa: E402

ENTRY = {"q": "Q9", "from": "review change-request C1", "answer": "A — refuse the other date formats"}


class OwnersChangeRequest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.api = Path(tmp.name) / "pkg" / "fx-api"
        shutil.copytree(FIX / "base", self.api.parent)
        self.spec = self.api / "docs" / "spec" / ID / "spec.md"
        self.packet = self.spec.parent / "decisions.md"

    def manifest(self, **changes):
        text = self.spec.read_text(encoding="utf-8")
        m = json.loads(J.search(text).group(1))
        m.update(changes)
        self.spec.write_text(J.sub(lambda _: "```json\n" + json.dumps(m) + "\n```", text, count=1), encoding="utf-8")

    def review(self, entries, comments="noted"):
        self.manifest(review={"cycle": 1, "status": "resolved", "entries": entries, "comments": comments})

    def held(self) -> list[str]:
        return [e for e in spec_gate.gate(ID, "initiative", self.api, "spec") if e.startswith("comment-unfolded")]

    def test_a_recorded_change_request_holds_the_gate_until_folded(self):
        self.review([ENTRY])
        self.assertEqual(len(self.held()), 1)
        self.assertIn("Q9", self.held()[0])
        self.manifest(folded=["Q8"])
        self.assertEqual(len(self.held()), 1)          # another entry's id folds nothing of this one
        self.manifest(folded=["Q9"])
        self.assertEqual(self.held(), [])

    def test_the_packet_entry_holds_it_before_the_review_records_it(self):
        self.review([])
        self.packet.write_text(self.packet.read_text(encoding="utf-8") if self.packet.is_file() else "")
        with self.packet.open("a", encoding="utf-8") as f:
            f.write("\n## Q9 — Dates · round 1, 1 of 1\n\n- question: refuse other date formats?\n"
                    "- from: review change-request C1\n- answer: A — refuse them\n- answered-by: owner\n- round: 1\n")
        self.assertEqual(len(self.held()), 1)

    def test_informational_comments_and_other_review_entries_hold_nothing(self):
        self.review([{"q": "Q9", "from": "review open-assumption ASM-01", "answer": "A — confirmed"}],
                    comments="The owner accepts the listed limits.")
        self.assertEqual(self.held(), [])

    def test_after_resolve_spec_an_open_change_request_goes_to_the_author(self):
        self.review([ENTRY])
        line = pm.next_step("resolve-spec", "pass", ID, path=self.packet, here=self.api)[0]
        self.assertTrue(line.startswith(f"Next: /write-spec {ID} in "), line)
        self.manifest(folded=["Q9"])
        line = pm.next_step("resolve-spec", "pass", ID, path=self.packet, here=self.api)[0]
        self.assertTrue(line.startswith("Next: /commit-workspace"), line)


if __name__ == "__main__":
    unittest.main()
