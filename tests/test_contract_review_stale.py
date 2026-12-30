"""The contract gate refuses a review of an older contract. Recording the owner's review in the contract (the
manifest `review` block) does not make the review older; any other change does."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from prayog.rules.gates import contract as contract_gate  # noqa: E402
from support import git  # noqa: E402
import test_contract_lane  # noqa: E402
from test_contract_lane import ID  # noqa: E402


class StaleContractReview(unittest.TestCase):
    def setUp(self):
        self.lane = test_contract_lane.Lane("test_an_additive_version_passes")
        self.lane.setUp()
        self.addCleanup(self.lane.tearDown)
        self.api = self.lane.api
        self.dir = self.api / "contracts" / f"{ID}-CTR-01" / "v2"
        self.contract = self.dir / "contract.md"
        self.review = self.api / "docs" / "contracts" / ID / "CTR-01-review.md"
        self.set_manifest(self.contract, review=None)
        git(self.api, "init", "-q", "-b", "develop")
        self.commit()
        self.read_at(git(self.api, "rev-parse", "HEAD"))

    def commit(self):
        git(self.api, "add", "-A")
        git(self.api, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")

    def manifest(self, path: Path) -> dict:
        return json.loads(path.read_text().split("```json\n", 1)[1].split("\n```", 1)[0])

    def set_manifest(self, path: Path, **changes):
        head, rest = path.read_text().split("```json\n", 1)
        body, tail = rest.split("\n```", 1)
        m = json.loads(body)
        for k, v in changes.items():
            m.pop(k, None) if v is None else m.__setitem__(k, v)
        path.write_text(head + "```json\n" + json.dumps(m, indent=1) + "\n```" + tail)

    def read_at(self, commit):
        sources = [dict(self.manifest(self.review)["sources"][0], commit=commit)]
        self.set_manifest(self.review, sources=sources)

    def stale(self) -> bool:
        return any(e.startswith("stale-review") for e in contract_gate.gate(ID, "initiative", self.api, "contract"))

    def record_review(self):
        self.set_manifest(self.contract, review={"cycle": 1, "status": "resolved", "entries": [], "comments": []})

    def test_the_contract_as_read_is_current(self):
        self.assertFalse(self.stale())

    def test_recording_the_owners_review_does_not_make_it_stale(self):
        self.record_review()
        self.assertFalse(self.stale())
        self.commit()
        self.assertFalse(self.stale())
        self.contract.write_text(self.contract.read_text().replace(
            "actor: nikd10x\n", "actor: nikd10x\ncontributors: [an-owner]\n"))
        self.assertFalse(self.stale())

    def test_any_other_change_makes_it_stale(self):
        original = self.contract.read_text()
        changes = {
            "a manifest field": lambda: self.set_manifest(self.contract, consumers=[]),
            "a new manifest key": lambda: self.set_manifest(self.contract, note="x"),
            "the prose": lambda: self.contract.write_text(original.replace("## errors\n\nx", "## errors\n\ny")),
            "the stamp": lambda: self.contract.write_text(original.replace("actor: nikd10x", "actor: other")),
            "a callout of another step": lambda: self.set_manifest(
                self.contract, callouts=[{"source": "solution", "what": "x", "effect": "y"}]),
            "a callout claiming the judge, on a row it did not accept": lambda: self.set_manifest(
                self.contract, callouts=[{"source": "review-contract", "ref": "I1", "what": "x"}]),
            "a second json block in the prose": lambda: self.contract.write_text(
                original + "\n```json\n{\"review\": 1}\n```\n"),
        }
        for what, change in changes.items():
            self.contract.write_text(original)
            self.record_review()
            change()
            self.assertTrue(self.stale(), what)
            self.commit()
            self.assertTrue(self.stale(), what + " (committed)")

    def test_a_change_beside_the_contract_makes_it_stale(self):
        spec = self.dir / "openapi.json"
        spec.write_text(spec.read_text() + "\n")
        self.assertTrue(self.stale())
        git(self.api, "checkout", "-q", "--", ".")
        (self.dir / "extra.json").write_text("{}")
        self.assertTrue(self.stale())

    def test_the_judges_own_accepted_risk_callout_is_part_of_the_review(self):
        rows = self.manifest(self.review)["rows"]
        rows[0]["verdict"] = "ACCEPTED"
        self.set_manifest(self.review, rows=rows)
        self.set_manifest(self.contract, callouts=[{"source": "review-contract", "ref": "I1", "what": "x"}])
        self.assertFalse(self.stale())

    def test_a_review_that_names_no_commit_it_read_is_stale(self):
        for commit in ("", "HEAD", "develop", "0" * 40):
            self.read_at(commit)
            self.assertTrue(self.stale(), commit or "(none)")


if __name__ == "__main__":
    unittest.main()
