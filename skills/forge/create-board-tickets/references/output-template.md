# Board seed report — {INITIATIVE}

## Board binding (governance SSOT)

| Field | Value |
|-------|-------|
| Org | {org} |
| Board name | {governance.project_board.name} |
| Board number | {number or N/A} |
| Board URL | {url} |
| Governance path | {meta_repo}/config/governance-{org}.yaml |
| Plan §9 target.project | {manifest.target.project} |
| Binding match | MATCH / MISMATCH (governance wins) |

## Spec merge evidence

| Field | Value |
|-------|-------|
| Integration branch | {branch} @ {sha} |
| Plan path | {reports_dir}/Implementation-Plan-{initiative}.md |
| Spec PR | {url or N/A} |
| spec-lgtm on merge head | verified / not verified / N/A |
| WorkManifest contract | `workmanifest-contract-pass` / FAIL ({codes}) |
| apiVersion / kind | `prayog/v1` / `WorkManifest` |

## Seed plan

| Item | Action | Repo | Title |
|------|--------|------|-------|
| EPIC | create / exists / link | {repo} | {epic.title} |
| W0 | create / exists / link-parent | {repo} | {work[0].title} |
| W1 | … | | |

## Preserved task metadata (projected from WorkManifest)

> Board issue bodies carry this metadata as a **projection**. The approved
> WorkManifest remains the authority — do not invent or rewrite fields here.

| Wave | TASK | Implements | depends_on | Exit criteria (summary) | Proof summary |
|------|------|------------|------------|-------------------------|---------------|
| W0 | TASK-W0-01 | REQ-… | … | … | kind=command; expected=… |
| W0 | TASK-W0-02 | … | … | … | … |

## Hierarchy

EPIC first, then each wave. `work[n].repo` may differ from `epic.repo` (a
feature spanning e.g. backend + mobile has waves in different repos) —
that's a **cross-repo** wave, not an error; the WorkManifest already models
this structurally.

- **GitHub**: `gh issue create --parent {EPIC#}` — same-repo only; GitHub's
  sub-issue parent flag has no cross-repo form.
- **GitLab** (no native sub-issue primitive on Free/Core — `blocks` /
  `is_blocked_by` issue-link types are Premium+ only, confirmed via direct
  API test on both plain and cross-project links): use the `relates_to`
  link type instead (Free tier, works cross-project), plus a task-list in
  the EPIC body referencing every wave:
  - Same-repo wave: `- [ ] #{iid}`
  - Cross-repo wave: `- [ ] {org}/{wave.repo}#{iid}` (full path — a bare
    `#{iid}` would resolve against the EPIC's own repo, silently pointing
    at the wrong issue)
  - Confirmed via GitLab's `/markdown` render API: both forms render as
    real clickable `gfm-issue` links with correct `href`/`data-project`/
    `data-iid`, and the checklist's completion count reflects both.

## Executed commands (authorized apply only)

Provider comes from the programme's own `forge.provider` (governance
SSOT) — not a choice made by this skill. Examples below are illustrative,
not the only valid tooling.

### GitHub

```bash
# EPIC
gh issue create --repo {org}/{epic.repo} \
  --title "{epic.title}" \
  --label "{initiative}" \
  --project "{board_name}" \
  --body-file /tmp/epic-body.md

# Wave (repeat per Wn) — same-repo only, see Hierarchy above
gh issue create --repo {org}/{work[n].repo} \
  --title "{wave.title}" \
  --label "{initiative}" \
  --parent {EPIC#} \
  --project "{board_name}" \
  --body-file /tmp/w{n}-body.md
```

### GitLab

`{org}` is frequently a **nested** group path (e.g. `mbl/cai/sangam`, not
just a flat name) — GitLab's project-id path segment requires **every**
`/` in the full `namespace/project` string percent-encoded as `%2F`,
including the ones inside `{org}` itself, not just the separator before
the repo name. `{org}%2F{repo}` (replacing only the separator) silently
404s the moment `{org}` contains a `/` — confirmed by direct test:
`.../projects/mbl/cai/sangam%2Fsangam-backend/issues` → 404;
`.../projects/mbl%2Fcai%2Fsangam%2Fsangam-backend/issues` → 200. Compute
`{PROJECT_PATH}` once as `{org}/{repo}` with **every** `/` replaced by
`%2F`, and reuse it in every path below. This only applies inside a URL
*path* segment — `target_project_id` below is a POST body field, where
`curl --data-urlencode` (or equivalent) already handles encoding
correctly from the plain `org/repo` string; do not double-encode it.

```bash
# EPIC — {EPIC_PROJECT_PATH} = {org}/{epic.repo} with every / -> %2F
curl -X POST "$GITLAB_URL/api/v4/projects/{EPIC_PROJECT_PATH}/issues" \
  -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data-urlencode "title={epic.title}" \
  --data-urlencode "labels={initiative}" \
  --data-urlencode "description=$(cat /tmp/epic-body.md)"
# → note the returned iid as {EPIC_IID}

# Wave (repeat per Wn) — {WAVE_PROJECT_PATH} = {org}/{work[n].repo},
# same every-/-> %2F rule; work[n].repo may differ from epic.repo
curl -X POST "$GITLAB_URL/api/v4/projects/{WAVE_PROJECT_PATH}/issues" \
  -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data-urlencode "title={wave.title}" \
  --data-urlencode "labels={initiative}" \
  --data-urlencode "description=$(cat /tmp/w{n}-body.md)"
# → note the returned iid as {Wn_IID}

# Link each wave to the EPIC (relates_to; cross-project when repos differ).
# target_project_id is a body field — pass the plain "{org}/{work[n].repo}"
# string, NOT {WAVE_PROJECT_PATH} — curl encodes body fields itself.
curl -X POST "$GITLAB_URL/api/v4/projects/{EPIC_PROJECT_PATH}/issues/{EPIC_IID}/links" \
  -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data-urlencode "target_project_id={org}/{work[n].repo}" \
  --data-urlencode "target_issue_iid={Wn_IID}" \
  --data-urlencode "link_type=relates_to"

# Then PUT the EPIC's description with a task-list referencing every wave
# per Hierarchy above. GitLab group boards span every project in the group
# automatically — no separate board-linking call is needed.
```

## Result tree

| Role | Issue | URL | On board | Sub-issue of EPIC | TASK ids in body | REQ / deps / exit / proof preserved |
|------|-------|-----|----------|-------------------|------------------|-------------------------------------|
| EPIC | #{n} | {url} | yes/no | — | — | — |
| W0 | #{n} | {url} | yes/no | yes/no | TASK-W0-01, … | yes/no |
| W1 | #{n} | {url} | yes/no | yes/no | TASK-W1-01, … | yes/no |

## Project fields (manual if API cannot set)

Set on programme Project for each item:

- **Initiative:** `{initiative}`
- **Codebase:** `{repo slug}`
- **Spec path:** from §9 `spec_path`
- **Status:** Backlog

Checks: **B1–B8**.

---

```yaml
handoff:
  contract: sdd-delivery/v2
  stage: create-board-tickets
  outcome: pass | blocked | failed
  artifact:
    path: null
    digest: null
  blockers: []
  signals:
    initiative: {INITIATIVE}
    board_name: {board_name}
    board_url: {url}
    epic_issue: {url}
    waves_seeded: [W0, W1, ...]
    workmanifest_contract: pass
    tasks_preserved: true
    repo: {codebase repo}
    stack_profile: {from .harness/profile.yaml — informational only}
  next_candidates:
    - wave-in-progress-action  # must match workflow.yaml for outcome
  human_checkpoint: false
  external_action: false
```
