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

`$GITLAB_URL` is the instance base URL (launchpad's env file calls it
`GITLAB_BASE_URL`; export it as `GITLAB_URL` for these commands).

```bash
# Step 0 — group-level initiative label (409 "already exists" is fine) and
# a board list for it. {BOARD_ID} is the board chosen by the rule-11 gate.
curl -s -X POST "$GITLAB_URL/api/v4/groups/{GROUP_PATH}/labels" \
  -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data-urlencode "name={initiative}" --data-urlencode "color=#6699cc"
LABEL_ID=$(curl -s -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$GITLAB_URL/api/v4/groups/{GROUP_PATH}/labels?search={initiative}" | jq '.[0].id')
# only add the list if none exists for it (a duplicate returns 400):
curl -s -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$GITLAB_URL/api/v4/groups/{GROUP_PATH}/boards/{BOARD_ID}/lists" \
  | jq -r '.[].label.name'
curl -s -X POST "$GITLAB_URL/api/v4/groups/{GROUP_PATH}/boards/{BOARD_ID}/lists" \
  -H "PRIVATE-TOKEN: $GITLAB_TOKEN" --data-urlencode "label_id=$LABEL_ID"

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

# Dependencies (no `blocks` on Free): once every wave iid exists, PUT each
# wave's description so it carries, for each depends_on wave:
#   Depends on: {org}/{dep.repo}#{dep_iid}
```

### GitLab — optional TASK child items

Only with explicit human opt-in (ask once in the seed plan). Verified on
GitLab Free 17.x: a `task` item can be a child of an issue, including
across projects. An issue **cannot** be a child of another issue (that is
the Premium epic hierarchy), so this applies to TASK rows only.

```bash
# First search the wave's repo for an existing task with this TASK-id in
# its title (idempotent re-run); reuse it instead of creating a duplicate.
# Create the task in the wave's repo; note the reply's global `.id` — NOT
# `.iid` — as {TASK_ID} (and use the wave issue's `.id` as {WAVE_ID})
curl -s -X POST "$GITLAB_URL/api/v4/projects/{WAVE_PROJECT_PATH}/issues" \
  -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data-urlencode "title={TASK-id} {first exit criterion, ≤60 chars}" \
  --data-urlencode "issue_type=task" \
  --data-urlencode "labels={initiative}" \
  --data-urlencode "description=$(cat /tmp/task-body.md)"   # → .id as {TASK_ID}

# Attach under the wave ({WAVE_ID} = the wave issue's .id)
curl -s -X POST "$GITLAB_URL/api/graphql" \
  -H "PRIVATE-TOKEN: $GITLAB_TOKEN" -H "Content-Type: application/json" \
  -d '{"query":"mutation{workItemUpdate(input:{id:\"gid://gitlab/WorkItem/{WAVE_ID}\",hierarchyWidget:{childrenIds:[\"gid://gitlab/WorkItem/{TASK_ID}\"]}}){errors}}"}'
# success = "errors":[]; anything else → keep the TASK in the wave body only
```

The task body is the TASK's `implements`, `depends_on`, `files`, exit
criteria and proof from the WorkManifest (same projection rule as wave bodies). The
wave body keeps its full TASK text regardless.

GitLab preflight and proof (B6, B8, hosting gate). `{GROUP_PATH}` is
`{org}` with every `/` → `%2F`:

```bash
# B6 — auth
curl -s -o /dev/null -w "%{http_code}\n" -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$GITLAB_URL/api/v4/user"            # must print 200

# Hosting gate — per target repo; must print true
curl -s -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$GITLAB_URL/api/v4/projects/{PROJECT_PATH}" | jq .issues_enabled

# Group board gate (rule 11) — list boards; `[]` means none yet. Record
# the chosen board's id and name for the result note and handoff.
curl -s -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$GITLAB_URL/api/v4/groups/{GROUP_PATH}/boards" | jq '[.[] | {id, name}]'
# board_url = governance project_board.url when set, else
#   $GITLAB_URL/groups/{org}/-/boards/{board.id}
# GitLab handoff: signals.board_name = the actual board's name (not the
# governance name) and board_url carries its id; the "Board binding" table
# below shows the governance name in `Board name` and the live board in
# `Board URL`.

# B8 — every seeded issue visible at group scope (the group board shows
# these); compare the iid/web_url list with the issues you created
curl -s -H "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$GITLAB_URL/api/v4/groups/{GROUP_PATH}/issues?labels={initiative}&per_page=100" \
  | jq -r '.[].web_url'
```

### Issue bodies

`/tmp/epic-body.md` and `/tmp/w{n}-body.md` are generated by you from the
approved WorkManifest — nothing else is authoritative:

- **EPIC:** `epic.body`, then spec path (`epic.spec_path`), verify command
  (`epic.verify_command`), and a **Waves** task list (one line per wave:
  `- [ ] #{iid} W{n}` same-repo, `- [ ] {org}/{repo}#{iid} W{n}` cross-repo).
  The wave iids do not exist yet at creation, so create the EPIC with an
  empty `## Waves` heading and fill the list in with the later PUT.
- **Wave:** `work[n].body`, then for every task: id, `implements`,
  `depends_on`, exit criteria, proof (kind / command or review / expected),
  and the wave `verification` block. Do not invent or drop fields. On
  GitLab add a `Depends on: {org}/{repo}#{iid}` line per `depends_on` wave
  (full path, cross-repo safe) once those iids exist.

## Result tree

| Role | Issue | URL | On board (GitLab: group scope + initiative list) | Sub-issue of EPIC (GitLab Free: `relates_to` + task list → `linked`) | TASK ids in body | REQ / deps / exit / proof preserved |
|------|-------|-----|----------|-------------------|------------------|-------------------------------------|
| EPIC | #{n} | {url} | yes/no | — | — | — |
| W0 | #{n} | {url} | yes/no | yes/no | TASK-W0-01, … | yes/no |
| W1 | #{n} | {url} | yes/no | yes/no | TASK-W1-01, … | yes/no |

## Project fields (manual if API cannot set)

GitHub only — GitLab has no Projects v2 fields; the initiative label and
issue text carry this information there.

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
