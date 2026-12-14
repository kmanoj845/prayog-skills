# Board seed checks (B1–B8)

| ID | Check | Blocking |
|----|-------|----------|
| B1 | Integration branch checked out; not open `chore/*-spec-*` branch | yes |
| B2 | Merged `Implementation-Plan-{initiative}.md` exists on integration branch | yes |
| B3 | §9 WorkManifest YAML parses as `prayog/v1` `WorkManifest`; `scripts/workmanifest_contract.py` / `validate_workmanifest` returns **`workmanifest-contract-pass`**; `epic` + `work[]` waves `W0..Wn` present; each wave has `tasks[]` with `TASK-*`, `implements` REQ refs, `depends_on`, exit criteria/proof, and verification | yes |
| B4 | Governance `project_board.enabled` and `name` resolved (meta read-only). `number` / `url` may be unset on GitLab — rule 11 handles that | yes |
| B5 | `target.project` in §9 matches governance `project_board.name` when both set (plan vs governance only — never compared with the live board's name, which on GitLab Free is GitLab's default, e.g. `Development`) | yes |
| B6 | Forge auth works when execution requested — GitHub: `gh auth status` succeeds; GitLab: `GITLAB_TOKEN` set and `GET $GITLAB_URL/api/v4/user` returns 200 | yes for apply |
| B7 | EPIC exists or create plan defined; all waves parent-linked or create plan defined; seeded wave bodies retain TASK ids, REQ mappings, dependencies, exit criteria, and proof summary projected from the WorkManifest (board text is not a second authority) | yes for pass |
| B8 | All seeded issues on the programme board (GitHub: Project via `--project` or verified; GitLab: visible at group scope via `GET /groups/{GROUP_PATH}/issues?labels={initiative}` once the group board exists); each created issue has its forge issue URL printed in the seed summary (`https://github.com/<org>/<repo>/issues/N` or `$GITLAB_URL/<org>/<repo>/-/issues/N`) | **yes** |

## Verdict

- **PASS (seeded / already-seeded):** B1–B8 pass; tree complete for all waves in §9; issue URLs recorded.
- **BLOCKED:** auth, board access (on GitLab: group board not yet created, or governance `project_board.number` not among the group's boards — stale binding), partial seed, or issues disabled on a target repo (GitHub `has_issues=false` / GitLab `issues_enabled=false`).
- **FAIL:** missing plan, governance, invalid §9, WorkManifest contract failure, or claim of seeded without issue URLs / project membership.
