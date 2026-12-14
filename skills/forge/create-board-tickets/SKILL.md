---
name: create-board-tickets
description: >-
  After spec PR merge, seed the programme engineering board from Implementation
  Plan §9 WorkManifest: verify merge gate and board binding, present the EPIC/wave
  plan, then after explicit authorization create epic and wave issues. Human
  walker ForgeClient parity (create_board_tickets). Orchestrators use
  BoardService / ForgeClient on board-tickets-action — do not auto-invoke.
disable-model-invocation: true
paths: AGENTS.md, docs/specification/reports/**, .harness/profile.yaml
---

# Create board tickets

Human-walker equivalent of Gateflow **board create**
(`forge.action: create_board_tickets`).

**One command after merge:** read plan §9 → preflight → confirm → create.
There is no separate `/board-seed` content skill. At seed time WorkManifest
lives in the implementation plan §9 (**walk-time carrier**). After successful
seed, **board issues are the long-term WorkManifest home** — the plan file may
be purged at initiative closure
([`prayog-skills/references/artifact-write-contract.md`](prayog-skills/references/artifact-write-contract.md),
[`prayog-skills/references/workmanifest-contract.md`](prayog-skills/references/workmanifest-contract.md)).

**Do not run before spec merge.** **Do not write product code.**

## NON-NEGOTIABLE

1. Resolve layout from `.harness/profile.yaml` or
   [references/layout-defaults.md](references/layout-defaults.md).
2. **Spec merge gate first** — merged `Implementation-Plan-{initiative}.md` on
   integration branch; closed spec PR had `spec-lgtm` on merge head when
   verifiable.
3. **Board binding** — resolve programme board from **read-only meta** governance:
   `{workspace}/{meta_repo}/config/governance-*.yaml` → `project_board.name`.
   If missing, run `launchpad board-bind --client <id>` and stop. Governance
   **wins** over plan §9 `target.project` free text. **GitLab:** a Free/Core
   group has one default board (usually named `Development`) that need not
   match `project_board.name`; the binding is governance
   `project_board.number` / `url` (written by `board-bind`) — see rule 11.
4. **Validate WorkManifest before mutate** — parse §9 YAML and run
   `scripts/workmanifest_contract.py` / `validate_workmanifest` for
   `apiVersion: prayog/v1` + `kind: WorkManifest`. Require
   `workmanifest-contract-pass` (plan P16). Reject unsupported
   `apiVersion`/`kind`. Do **not** create issues on a failing contract.
   Require `epic`, `work[]` with wave ids `W0`…`Wn`, and each wave's
   `tasks[]` with stable `TASK-*`, `implements`, `depends_on`, exit proof,
   and verification as defined in
   [`prayog-skills/references/workmanifest-contract.md`](prayog-skills/references/workmanifest-contract.md).
5. **Projection only** — project epic/wave/task **summaries** from the
   canonical WorkManifest into board issue titles/bodies. After seed, board
   holds long-term identity; do not invent TASK ids, REQ mappings,
   dependencies, exit criteria, or proof summaries that are absent from §9
   at seed time. Record created issue URLs/ids in the seed summary so
   `/pre-implement` can spend without requiring the plan file forever.
6. **Idempotent** — search existing issues by initiative label; create only
   missing items; link existing waves under EPIC when parent missing.
7. **Hierarchy** — EPIC first, then each wave linked under it. On GitHub,
   sub-issue on the same org Project. On GitLab Free/Core, true parent/child
   links (`blocks`/`is_blocked_by`) are Premium+ only — use `relates_to`
   (cross-project when a wave's repo differs from the EPIC's) plus a
   task-list in the EPIC body (full `org/repo#iid` path for cross-repo
   waves, bare `#iid` for same-repo — see
   [references/output-template.md](references/output-template.md)).
   Initiative label on every issue. Wave bodies retain TASK ids, REQ
   mappings, dependencies, exit criteria, and proof summary from the
   manifest.
   **GitLab extras** (details and commands in
   [references/output-template.md](references/output-template.md)):
   - **Group-level initiative label first.** Board lists accept only group
     labels, and a label created implicitly by an issue is project-level.
     Create `{initiative}` at group level (409 = already exists, fine) before
     the first issue; issues that name it then use the group label. Then add
     a board list for it (list existing lists first — a duplicate returns
     400). Best-effort: if list creation fails, seed anyway and tell the
     human to add the list in the Boards UI.
   - **Dependencies as text.** GitLab Free has no `blocks` link. Put
     `Depends on: {org}/{repo}#{iid}` (full path for cross-repo) in each
     wave body for every `depends_on` wave, after all wave iids exist
     (update the body). GitLab renders it and back-references the target.
   - **Optional TASK child items.** Only when the human opts in: create
     each `TASK-*` as an `issue_type=task` item in the wave's repo and
     attach it under the wave (GraphQL, cross-project works). Best-effort;
     on any failure keep the TASK text in the wave body (always required)
     and say which tasks were not attached.
8. **Explicit authorization before mutate.** Present the seed plan; create only
   after the human confirms. Authorization, branch, commit, PR, label, and
   issue-creation behavior otherwise unchanged.
9. Never apply approval labels (`*-lgtm`). Tool-neutral Forge tooling (`gh`,
   project APIs, …) — examples only.
10. If tooling unavailable, print exact commands from
    [references/output-template.md](references/output-template.md) and stop —
    do not claim `seeded`.
11. **Hosting gate** — before create, verify every WorkManifest target repo
    (`epic.repo` / wave `repo`) has Issues enabled: GitHub `has_issues`,
    GitLab `issues_enabled` (`GET /projects/{PROJECT_PATH}`). If disabled,
    print the exact enable-Issues fix and **stop** — do not claim `seeded`.
    **GitLab only — board gate:** `GET /groups/{GROUP_PATH}/boards` (see
    [references/output-template.md](references/output-template.md)).
    - Empty list `[]` → no board yet: **stop**, say so, and ask for
      `launchpad board-bind` (a first listing may provision GitLab's default
      board, so re-list once before concluding).
    - Governance `project_board.number` set → that board id must be in the
      list, else **stop** with outcome `blocked` (stale binding) and ask for
      `launchpad board-bind --client <id> --apply`. If governance also has
      `url`, its trailing `/boards/<id>` must equal `number`; a mismatch is
      the same stale-binding stop.
    - `number` unset → accept the group's board and record its actual `id`
      and `name`; do **not** require the name to equal
      `project_board.name` (Free tier cannot rename or create it via API).
      Seeding may proceed; tell the human to run
      `launchpad board-bind --client <id> --apply` afterwards so governance
      persists it. (Rule 3's "missing" means the `project_board` block or
      `name` is absent — an unset `number` is not "missing" on GitLab.)
12. **Proof** — after create, print every created issue URL
    (GitHub `https://github.com/<org>/<repo>/issues/<n>`; GitLab
    `$GITLAB_URL/<org>/<repo>/-/issues/<iid>`) and verify each item is on
    the governance programme board (GitHub: Project; GitLab: visible at
    group scope — see
    [references/output-template.md](references/output-template.md)). B8 is
    **blocking**. No URL list ⇒ not seeded.
13. Ids: `prayog-skills/references/id-conventions.md`. Paths:
    `prayog-skills/references/artifact-write-contract.md`. Checks: **B1–B8**.

## Inputs

1. **Initiative id** — (REQUIRED)
2. **Integration branch** — (REQUIRED) default `develop`
3. **Merged plan** — `{reports_dir}/{plan_prefix}-{initiative}.md` §9
4. **Meta governance** — (REQUIRED) sibling meta clone /
   `governance-<org>.yaml`

## Prerequisite

- Spec PR **merged**; WorkManifest contract pass on §9 (`workmanifest-contract-pass` / P16)
- Programme board configured (`project_board.enabled` + `name`)
- Pin next step: `board-tickets-action` (`forge.action: create_board_tickets`)

## Process

1. **T0 Gather** — initiative, plan path, §9 YAML, governance board, repo slug,
   integration HEAD
2. **T1 Verify merge gate** — plan on integration; optional closed spec PR with
   `spec-lgtm`; stop if still on open spec branch
3. **T1b Validate WorkManifest** — run shared contract validator; stop on any
   structured error (unsupported version, DAG/exit/live violations)
4. **T2 Dedupe search** — existing issues by initiative label (read-only)
5. **T3 Present seed plan** — EPIC + waves + preserved TASK metadata summary,
   board name/URL, create vs existing; ask for authorization
6. **T4 Execute** (authorized only) — create/update EPIC and waves; project
   links / sub-issues per board model; wave bodies carry projected TASK
   metadata from the manifest
7. **T5 Report** — issue URLs; preserved task metadata; `signals.seeded` /
   `already-seeded`; handoff

Use [references/output-template.md](references/output-template.md) and
[references/checks.md](references/checks.md) (B1–B8).

## Workflow handoff

1. Append/emit envelope from `prayog-skills/references/handoff-envelope.md`. Stage id
   for this forge skill note: `create-board-tickets` (not a graph node).
2. Dual-write `handoff_path` when bound.
3. After successful seed, programme continues per pin
   (`board-tickets-action` `pass` → `wave-in-progress-action` → `pre-implement`).
   Do not invent graph edges.
4. Honor pin `requires` on `board-tickets-action` (spec merged, plan current,
   `workmanifest-contract-pass`).
