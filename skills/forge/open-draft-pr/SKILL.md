---
name: open-draft-pr
description: >-
  Open or update a Draft pull request and apply projection labels from pin ⋉
  handoff.forge (human walker). Use after content skills such as spec-draft,
  prd-impact-map, or pre-implement (wave Draft PR) when the user authorizes
  publish. Orchestrators use ForgeClient on external-action nodes instead —
  do not auto-invoke this skill.
disable-model-invocation: true
---

# Open Draft PR

Human-walker equivalent of Gateflow `ForgeClient` **open/update Draft PR**
(`forge.action: open_draft_pr`).

## NON-NEGOTIABLE

1. Require a complete `handoff.forge` from the content skill (pin `requires`
   filled). Incomplete → ask or block; do not invent title/body/labels.
2. Merge pin policy with handoff: **pin wins** on `action`, `draft`,
   `apply_labels`, `remove_labels`.
3. `action` must be `open_draft_pr`. Open or update a **Draft** PR when
   `draft: true`.
4. Apply only projection labels from policy. **Never** apply `*-lgtm`.
5. When **you** (human) run this skill: explicit user confirmation before
   mutate (chat yes / UI). Content skill recommendation is not authorization
   by itself. When the pin sets `authorization: automated` on the matching
   `external-action` (`spec-pr-action`, `wave-pr-action`), **Gateflow
   ForgeClient** may open/update the Draft PR without interactive STOP —
   that path does not invoke this skill. This skill remains human-confirm.
6. Tool-neutral Forge tooling (`gh`, REST, …) — examples only. On GitLab
   the "PR" is a **merge request** (MR); see **GitLab** below.

## Inputs

1. Content-skill handoff with `external_action: true` and `forge:`
2. Pin node for the next `external-action` (`prd-pr-action`, `spec-pr-action`,
   or `wave-pr-action`)
3. Workspace files referenced by `body_path` / artifact

## Process

1. Validate `handoff.forge` against pin `requires` and label policy.
2. Ensure branch exists / matches readiness (without inventing policy).
   For `wave-pr-action`, require `head_ref` and `base_ref` from the handoff
   (wave branch → integration base).
3. Create or update Draft PR (title, body from readiness).
4. Apply `apply_labels`; remove `remove_labels` / obsolete projection labels
   per pin. Wave Draft PRs typically carry no auto labels from the pin.
5. Report PR URL; emit forge-step handoff using
   [references/output-template.md](references/output-template.md) —
   `artifact.path` is `null` (this skill has no workspace artifact); do not
   invent a note file to hold the result.
6. Never merge. Never apply `*-lgtm`. Wave merge stays human-only at
   `wave-signoff`.

## GitLab

Same process, MR vocabulary. `{PROJECT_PATH}` is `{org}/{repo}` with **every**
`/` replaced by `%2F` (nested group paths included — `{org}%2F{repo}` 404s).

- **Draft:** a GitLab MR is a draft when its title starts with `Draft: `.
  Create with that prefix; keep it on every update while `draft: true`.
- **Find existing:** `GET /projects/{PROJECT_PATH}/merge_requests?source_branch={head_ref}&state=opened`
- **Create:** `POST /projects/{PROJECT_PATH}/merge_requests` with
  `source_branch`, `target_branch`, `title` (`Draft: …`), `description`,
  `labels` (comma-separated `apply_labels`).
- **Update:** `PUT /projects/{PROJECT_PATH}/merge_requests/{iid}` (if you
  change `title`, send it with the `Draft: ` prefix again; if the existing
  title lacks the prefix and `draft: true`, add it) with
  `add_labels` / `remove_labels` (comma-separated); never send `labels` on
  update unless you intend to replace the whole set.
- **Report:** `web_url` as the URL and `iid` as the number in the result
  note and handoff (`signals.pr_url`, `signals.pr_number` — the handoff keys
  are forge-neutral).
- Projection labels (`spec-pending`, …) already exist per repo after
  `launchpad apply-gates`; GitLab also auto-creates an unknown label on use.
- Never merge; never apply `*-lgtm`.

## Workflow handoff

1. Emit the envelope from [references/output-template.md](references/output-template.md)
   in chat; stage id: `open-draft-pr`. `artifact.path: null` — there is no
   workspace file to persist for this stage.
2. Dual-write `handoff_path` when bound.
3. Not a graph node — resume programme from the content handoff’s
   `next_candidates` after successful PR action (human records auth).
