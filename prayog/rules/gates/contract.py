"""The contract gate for one contract version, in its provider repo: refusals only (references/gate-script.md).

Usage: prayog gate contract REPO ID [--kind KIND] [--ref SHA] [--contract CTR-nn]

REPO is the provider repo root (the meta and solution-design clones beside it). One gate per contract the
solution names that this repo provides, signed by the gate's decider (the contract);
this script refuses what the files show.

Refuses:
  missing-artifact      a contract this repo provides, or its review, is missing
  contract-lint / review-lint   a validator fails
  review-not-pass       the review recommends findings
  stale-review          the contract (its version's folder) changed since the commit the review records reading it
                        at (sources). Not a change: the owner's review record (manifest `review`), the stamp's
                        `contributors`, and the callout of a row this review accepted
  envelope-mismatch     the contract's version, consumers or breaking differ from the signed solution
  unanswered-blocking-question   a blocking question is open in the contract's questions log
  owner-decisions-unresolved     the contract's decision packet (docs/contracts/{id}/{contract}-decisions.md) is
                        not resolved, or an owner decision answered for the owner has no owner's answer in it
  catalog-drift         a repo's catalogue entry changed since the impact map recorded it (amend the map)
  unsigned-consumer     a consumer team has not answered its fit question (contract-fit) fits, in person
  assumption-open-at-gate   an entry of the PRD's, impact map's, solution's or this contract's register is open,
                        or was handed to a lane up to contract and no register closes it (references/assumptions.md)
  review-unresolved     the owner has not reviewed the contract (gates.contract.review: its manifest review), or a
                        gap the sweep finds now is not in it
  solution-unchecked    no solution-design clone beside the repo holds the solution (pm.design_repo)
Exit 0 on PASS, 1 on FAIL. Stdlib only.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from prayog.rules.papers import contract as contract_lint
from prayog.rules.papers import contract_review as contract_review_lint
from prayog import manifest as pm


def design_solution(repo: Path, item: str) -> tuple[Path | None, str]:
    """(the solution-design repo whose docs/solution/{item}.md is signed on its integration branch, "") or (None, why
    not): the design repo is the one programme.json names (pm.design_repo), never a sibling that happens to hold the
    file."""
    try:
        design = pm.design_repo(repo)
    except pm.DesignRepoError as e:
        return None, str(e)
    if pm.signed_text(design, f"docs/solution/{item}.md") is None:
        return None, (f"no docs/solution/{item}.md on {design.name}'s integration branch — its solution gate merges "
                      f"it there first")
    return design, ""


MANIFEST = re.compile(r"(?ms)^(## manifest[^\n]*\n\s*```json[^\n]*\n)(.*?)(\n```)")


def _as_judged(text: str, accepted: set[str]):
    """A contract as its judge read it, without what may be written into it afterwards."""
    head, sep, rest = text.partition("\n---\n") if text.startswith("---\n") else ("", "", text)
    head = re.sub(r"(?m)^contributors:.*\n?", "", head + "\n").rstrip("\n")
    hit = MANIFEST.search(rest)
    if not hit:
        return head, rest
    try:
        m = json.loads(hit.group(2))
        m.pop("review", None)
        callouts = [c for c in m.get("callouts") or [] if not (
            isinstance(c, dict) and c.get("source") == contract_review_lint.SKILL and str(c.get("ref")) in accepted)]
        m.pop("callouts", None)
    except (ValueError, AttributeError, TypeError):
        return head, rest
    return head, rest[:hit.start(2)], rest[hit.end(2):], json.dumps([m, callouts], sort_keys=True)


def stale_review(repo: Path, contract: Path, review: dict) -> str:
    """Why the review is not of this contract ('' when it is, or outside a git checkout)."""
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)  # noqa: E731
    top = git("rev-parse", "--show-toplevel").stdout.strip()
    if not top or Path(top).resolve() != repo.resolve():
        return ""
    rel = contract.relative_to(repo).as_posix()
    folder = contract.parent.relative_to(repo).as_posix()
    commit = next((str(s.get("commit") or "") for s in review.get("sources") or []
                   if isinstance(s, dict) and s.get("artifact") == "contract" and s.get("path") == rel), "")
    old = git("show", f"{commit}:{rel}") if re.fullmatch(r"[0-9a-f]{7,40}", commit) else None
    if old is None or old.returncode:
        return f"the review records no commit it read {rel} at (sources: the contract's path and commit sha)"
    accepted = {str(r.get("id")) for r in review.get("rows") or []
                if isinstance(r, dict) and r.get("verdict") == "ACCEPTED"}
    changed = set(git("diff", "--name-only", "--no-renames", "--relative", commit, "--", folder).stdout.splitlines())
    changed |= set(git("ls-files", "--others", "--exclude-standard", "--", folder).stdout.splitlines())
    if _as_judged(old.stdout, accepted) == _as_judged(contract.read_text(encoding="utf-8"), accepted):
        changed.discard(rel)
    else:
        changed.add(rel)
    return f"{', '.join(sorted(changed))} changed since {commit[:7]}, where the review read it" if changed else ""


def gate(item: str, kind: str, repo: Path, gate: str, instance: dict | None = None) -> list[str]:
    design, why = design_solution(repo, item)
    if design is None:
        return [f"solution-unchecked: {why}"]
    sol = pm.manifest(pm.signed_text(design, f"docs/solution/{item}.md") or "")[0] or {}
    mine = [c for c in sol.get("contracts") or [] if isinstance(c, dict)
            and str(c.get("provider")).split("/")[-1] == repo.name
            and (not instance or c.get("id") == instance.get("contract"))]
    if instance and not mine:
        return [f"not-provided-here: the signed solution has no {instance.get('contract')} provided by {repo.name}"]
    refuse: list[str] = list(pm.catalog_drift(pm.programme_meta(design), design, item))
    for env in mine:
        cid, v = env["id"], env["version"]
        path = repo / "contracts" / f"{item}-{cid}" / f"v{v}" / "contract.md"
        review = repo / "docs" / "contracts" / item / f"{cid}-review.md"
        missing = [str(p.relative_to(repo)) for p in (path, review) if not p.is_file()]
        if missing:
            refuse.append(f"missing-artifact: {', '.join(missing)}")
            continue
        refuse += [f"contract-lint: {e}" for e in contract_lint.lint(path)]
        refuse += [f"review-lint: {e}" for e in contract_review_lint.lint(review)]
        rm = pm.manifest(review.read_text(encoding="utf-8"))[0] or {}
        action = (rm.get("recommend") or {}).get("action")
        if action != "pass":
            refuse.append(f"review-not-pass: the {cid} review recommends {action!r}")
        why = stale_review(repo, path, rm)
        if why:
            refuse.append(f"stale-review: {cid}: {why} — judge the contract as it is now "
                          f"(/review-contract {item} --contract {cid})")
        m = pm.manifest(path.read_text(encoding="utf-8"))[0] or {}
        for key in ("version", "breaking", "api"):
            if m.get(key) != env.get(key):
                refuse.append(f"envelope-mismatch: {cid} {key} is {m.get(key)!r}; the signed solution says "
                              f"{env.get(key)!r} — revise the solution, or the contract")
        if sorted(map(str, m.get("consumers") or [])) != sorted(map(str, env.get("consumers") or [])):
            refuse.append(f"envelope-mismatch: {cid} consumers {m.get('consumers')} differ from the solution's "
                          f"{env.get('consumers')}")
        for log in pm.gate_question_logs("contract", item, cid):
            refuse += pm.open_blocking(repo / log, repo)
        refuse += pm.owner_unresolved(item, repo, "contract", cid)
        refuse += pm.open_at_gate("contract", pm.item_registers(item, "contract", meta=pm.programme_meta(design),
                                                                design=design, contracts=[path]))
        refuse += pm.review_unresolved(path, item, "contract")
        fits = pm.consumer_fits(repo / "docs" / "contracts" / item / f"{cid}-questions.md")
        for c in sorted(str(r).split("/")[-1] for r in m.get("consumers") or []):
            f = fits.get(c)
            if not f or not f["answered"] or not pm.owner_said(f["by"], "contract-fit") or not f["fits"]:
                why = ("has no fit question (kind contract-fit, asked-to: " + c + ")" if not f else
                       f"{f['id']} is not answered by its team in person" if not f["answered"] or not pm.owner_said(f["by"], "contract-fit")
                       else f"answered {f['id']} with no option letter — amend the answer to start with it"
                       if f["no_letter"] else f"answered {f['id']}: misfits")
                refuse.append(f"unsigned-consumer: {cid} v{v}: {c} {why} — the consumer team signs off that this "
                              f"version serves its real use")
    return refuse
