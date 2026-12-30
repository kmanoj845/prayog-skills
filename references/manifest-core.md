# Manifest core (every lane)

Every artifact a skill writes ends with `## manifest`: one fenced `json` block
that declares the decisions the prose makes (see
[prompt-architecture.md](prompt-architecture.md)). Each skill's own schema adds
its fields; these are shared by all of them. The vocabularies live in
`delivery-contract.yaml` (`lanes`, `decision_kinds`, `manifest`, `handoff`) and
reach the validators through `delivery-contract.lock.json`.

## Stamp

The frontmatter carries the contract `stamp.fields`, including **`lane`** —
the lane of the skill that wrote the artifact (a contract `lanes` key). A stamp whose `skill` or `lane` disagrees with the contract is
`bad-stamp-lane`. A paper whose `skill-version` (or `contract-version`) is newer
than this repo's prayog-skills pin is `newer-paper`: this pin cannot judge
rules it does not know — raise the repo's pin, never edit the stamp.

## Ids

Artifact ids are three letters, a hyphen and a number of at least two digits
that grows past them (`CAP-01`, `REQ-100`, `TSK-W1-03`); every prefix, its name and the skill that mints it are in
`prayog-skills/references/ids.md`, generated from the contract's `ids`.
Validators build their id patterns from the same block (`bad-id`).

## includable

A pull-request step's `handoff.forge.includable` carries what the step
produced, plus earlier artifacts the gate this pull request leads to reads
and drops — the decider's evidence (at promote: the readiness report and
question log, dropped at the prd gate). Anything else is `bad-forge`.

## Shared fields

| Key | Rule |
|---|---|
| `read` | every file read, within the skill's read scope (`borrowed-answer`); the skill's own package (`prayog-skills/skills/{skill}/…`), `prayog-skills/references/*` and the contract are always in scope — declare them; another skill's package, the skills repo's `tests/` and the validators' source never are (§ Reads outside the scope) |
| `decisions[]` | `{id, kind, source_stage, q}`. `kind` is a contract `decision_kinds` key; `source_stage` is a contract `manifest.source_stages` key; `q` names the question that settled it |
| questions | the skill's question log or `questions[]`: each question carries the contract `records.question.fields`, including `applies-to` (the candidate `n`s an answer binds) |
| `estimate` | (a lane that sizes the work) `{weeks, calendar}`, each part optional and best effort: `weeks` whole weeks, `calendar` an ISO week range written start–end (`2027-W05–2027-W12`). A missing estimate reads "not estimated"; only a malformed one is refused (`malformed-weeks`). The gate summary shows the appetite, every lane's estimate and the actual weeks side by side; nothing compares them, and a mismatch is never refused. The actual weeks are never written: they come from merge dates on the forge |
| `handoff` | `{stage, outcome}` — `stage` is this skill, `outcome` is what the artifact says. Never `next`: where an outcome leads is the contract's, derived (`bad-handoff`) |

## Reads outside the scope

A declared read outside the step's read scope is refused (`borrowed-answer`)
only when it is another item's paper, another task's record, a review file (a
review, a readiness report or an evaluation), a saved copy of an earlier run's
output (under a `_compare/` folder), a chat transcript (a sub-agent's too),
another agent chat store, or an agent's memory or plan note, however the path
is spelled. So is a folder or wildcard over a repo's `.claude/` that could take
in memory, transcripts or plan notes, and one that reaches into or above
`docs/` or `contracts/` where records, reviews or another item's papers can
lie, this item's own included, or above or outside the repo (`$HOME`, `/home`,
a temporary session folder), unless it is exactly a pattern the scope names.
An absolute path into this repo or a clone beside it is judged as the relative
one. A wildcard that names only file types no paper or transcript has
(`**/*.py`, `*.{ts,tsx}`) takes in no paper, and a `docs/` or `contracts/`
folder inside installed dependencies or build output (`node_modules`, `.venv`,
`.next`, `dist` and the like) holds none. A sub-agent's transcript and a saved
command output share a temporary `tasks/` folder, and a path does not say
reliably which is which or whose session it is: every `tasks/*.output` there
is refused.
Any other read outside the scope (a saved copy of your own command
output under `tool-results/`, a `CLAUDE.md`, one named file under `.claude/`
such as another skill's `SKILL.md`) is a warning
(`read-outside-scope`): the check passes and lists it, and it is answered as
below. Read only what the scope names all the same.

| Paper (`prayog lint …`) | Who answers its warnings |
|---|---|
| `outline` | `/run-readiness` |
| `prd` | `/run-readiness` (and `/evaluate-prd` for the candidates it compares) |
| `impact` | `/review-solution` |
| `solution` | `/review-solution` (and `/evaluate-solution` for the candidates, a no-rival record too) |
| `contract` | `/review-contract` |
| `ground` | `/review-spec` |
| `spec` | `/review-spec` |
| `tests` | `/review-spec` |
| `task` | `/review-change` |
| `readiness` | the prd gate's decider |
| `evaluate` | the prd gate's decider |
| `evaluate-solution` | the solution gate's decider |
| `solution-review` | the solution gate's decider |
| `contract-review` | the contract gate's decider |
| `spec-review` | the spec gate's decider |

A judge never answers for its own report: it puts those warnings in its
end-of-run reply, and the gate's decider answers each on the gate's pull
request before approving.

## Decision ownership

Each decision kind has an owner persona and a lane (`decision_kinds`). Kinds
with `ask: always` are made **only by their owner**: through a question the
owner answered (`q`), or — for `promote` — by the owner naming the candidate.
A skill in another lane, or the lane's own drafting step, that decides such a
kind has decided for the owner (`unasked-owner-decision`). A draft may record
it as pending (e.g. candidate 2's `source_stage: write-prd-red`) only until the judge
puts it to the owner. Kinds with `ask: on-fail` may be proposed by the lane
and are put to the owner when the judge finds them wrong.

## Lanes

The lanes, their personas, skills and judge are the contract's `lanes`.

**Roles and deciders.** A role (`roles.core`) does a lane's work and owns its
decisions (`decision_kinds.<kind>.owner`). A decider (`roles.deciders`) signs a
gate; the delivery file binds each decider to a team. A judge is never a
separate title: it is the lane's own role in a fresh context, never the author.

## Routing an open item (spec lane)

Every open item a spec-lane skill finds takes one contract `route`:
`product` (user-visible behaviour or scope) and `domain` (the business source
of truth) go to the PM as questions; `engineering` stays in the lane as a
decision in the spec; `auto-fix` is a mechanical correction, noted and made.
An engineering item put to the PM, or a product item decided in the spec, is
`misrouted`.
