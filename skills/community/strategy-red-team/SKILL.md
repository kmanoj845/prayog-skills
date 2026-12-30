---
name: strategy-red-team
description: >-
  Curated community skill (wrapper). Attack the load-bearing claims a PRD or solution
  candidate rests on: steelman each, then attack that version; rank the
  failure modes by impact × likelihood × cheapness to test; say plainly what
  holds. Findings only, in the reply: it writes no file, asks nothing, and
  signs no gate. Use from /write-prd-red or /write-solution-red, on candidate 1.
---

# Strategy red-team (curated wrapper)

This is a thin wrapper around a pinned upstream skill. Read
[upstream/strategy-red-team.md](upstream/strategy-red-team.md) and follow its
method, with the overrides below. Where the two disagree, this file wins.
Provenance, pin and review notes are in `skills/community/registry.yaml`; the
upstream license is in `upstream/LICENSE`.

## Overrides

1. **One caller per lane.** Used by `/write-prd-red` on PRD candidate 1
   `docs/prd/{id}/1.md`, as readiness passed it, and by `/write-solution-red`
   on solution candidate 1 `docs/solution/{id}/1.md`, as its judge passed it.
   The plan upstream calls `$ARGUMENTS` is that candidate; there is no other
   input. Below, "the caller" is the step that ran you.
2. **Single model.** Skip the upstream cross-model mode (step 7).
3. **Findings only, in the reply.** Write no file, ask the person nothing,
   never sign a gate or set a label. The caller owns the record, the
   ids, the question format and `prayog ask`: it checks each finding against
   the brief and candidate 1, and writes the rival or the no-rival record in
   candidate 2's manifest; any decision a finding raises goes through its own
   questions.
4. **Claims from the candidate.** Take the load-bearing claims from the
   candidate's `assumptions` (`ASM-*`), its kill threshold and its chosen
   shape; cite each by id. A claim the candidate already backs with
   `observed` evidence is listed under what holds unless the attack names
   what the evidence misses. On a solution candidate the claims are its
   decisions (`SLD-*`) and contracts, by id.
