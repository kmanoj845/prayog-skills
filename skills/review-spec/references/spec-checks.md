# Spec review rows

`/review-spec` scores every row for the spec package: `spec.md`, the
work-manifest, the ADRs and `test-cases.md`, against the grounding
and the live PRD. Each row gets `PASS`, `FAIL` or `N/A`, a **verbatim quote**
from one of those files (copied, not paraphrased — `prayog lint spec-review` checks
it occurs), and a severity.

| Row | Check |
|---|---|
| **S1 Traceability is real** | For each in-scope REQ, the behaviour, the tasks and the test cases together do what the REQ says — not just carry its id. |
| **S2 Grounding holds** | Behaviour and interfaces agree with the as-built evidence; nothing assumes code that does not exist; out ids stay out; no REQ is widened. |
| **S3 Interfaces** | Every provided or consumed contract has its operation, inputs, outputs, errors and versioning, and agrees with the PRD contract and the other side. Read the contract's machine-readable file too (`openapi.yaml`): every header, parameter and security scheme it requires is named in the spec and exercised by a test case on the side that sends it. |
| **S4 Decisions and ADRs** | **Every** decision is scored (`covers` lists every `SDC-nn`). For each ADR: it is not something the PRD or a contract already decided; at least two of its options satisfy the PRD and the contracts and behave differently at run time — an option that breaks either is a strawman; a later initiative needs the record; it overlaps no other ADR of this initiative and supersedes, never duplicates, an existing one on the same concern. For each spec decision: nothing hard to reverse that passes the ADR test is played down to `spec-only`; each `deferred-with-default` has an observable trigger. A strawman option is `critical`; an ADR that fails the test is `should-fix`. |
| **S5 Cases assert behaviour** | Each test case, turned into a test, would fail if its behaviour were missing: its `then` is an observable outcome at the boundary; the negative paths the spec names have cases. |
| **S6 Data** | Ownership, lifetime, migrations and retention match the PRD's data flows; nothing is kept longer or wider than the PRD allows. |
| **S7 Waves are buildable** | Dependencies and order let each wave be built and proved on its own; proofs are runnable commands that exercise the wave's REQs. |
| **S8 Tasks are the right size and self-contained** | A builder loading only a task's context can do it: sections and paths are sufficient beyond the files it touches. For each task ask: what can someone see or call when it merges; and could it be joined to another task without breaking `/write-spec` § Task size (one observable behaviour, one repo, one pull request; never setup, tests, documents, user-interface checks or a single layer on its own; each split justified and cut by behaviour). If it could be joined, that is a finding. A size `FAIL` is `critical`: after the spec gate the tasks cannot be re-cut without reopening the spec. |
| **S9 Manifest honesty** | The spec prose, its manifest, the work-manifest and `test-cases.md` agree. |
| **S10 Product boundary** | No decision changes what a user sees beyond the PRD; every product item is the PM's. |

**Undecided behaviour is `critical`, never `should-fix`.** Where the package does not say what happens — an
input, a state, an error or an order left open, "to be decided", two outcomes either of which would do, a case the
spec names without its result — the row it bears on (`S1`, `S3`, `S5`, …) `FAIL`s as `critical`: the builder
would decide it, and the gate's approver signs no open question.

Build every finding from **this** package and quote it; this file names no
example.

## Severity and next step

| Severity | Meaning |
|---|---|
| `critical` | The build would go wrong or a PRD promise would break. Blocks the spec gate. |
| `should-fix` | Worth fixing; the build can proceed. Listed for the builder. |
| `none` | `PASS` or `N/A`. |

`prayog lint spec-review` derives the next step from the rows:

| Rows | `recommend.action` | Outcome → next |
|---|---|---|
| S10 `FAIL`, `cause: prd` | `stop` | `failed` → the stop "PRD rejected: re-triage": the PM re-triages the item as the next revision of its id |
| S10 `FAIL`, `cause: spec`, or any other `critical` `FAIL` | `findings` | `findings` → `/write-spec` |
| otherwise | `pass` | `pass` → the spec pull request |

S1, S7 and S10 `FAIL`s are always `critical`: S1 and S7 leave a requirement
unbuilt or unprovable (no task, no case, or a proof that never runs it), and
S10 is the product boundary. An S10 `FAIL` records its `cause` in the row: `spec` when the spec added a choice
the PRD does not make and can drop it or follow the PRD; `prd` only when the signed PRD itself is wrong, so no
spec can be right. An S10 `FAIL` is never accepted at the cap. Every reason in `recommend.reasons` cites the row
it comes from (`S1`…`S10`).
