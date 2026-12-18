---
name: wf-spec
description: Phase 1b (plan) — turn the investigation into an approvable spec with acceptance criteria and a task breakdown. Run in a fresh session.
argument-hint: "[slug]"
disable-model-invocation: true
allowed-tools: Bash(git branch:*), Bash(python3 .claude/harness/scripts/*)
---
# Spec

Branch: !`git branch --show-current`

Read ONLY: `.work/<slug>/00-brief.md`, `.work/<slug>/10-investigation.md`, and code it cites when needed.
If the investigation has unanswered questions that change the design, ask a maintainer first (one message, numbered).

## Do
Track: `python3 .claude/harness/scripts/wf-track.py <slug>`. On the `lite` track write a short spec instead
(steps 2, 3 and 6 may be one line each, "n/a — lite"); acceptance criteria and tasks are still required.
If the work outgrows lite (the planner's `reasons`), switch: `wf-state.py <slug> set track=standard` and write the full spec.

1. Write `.work/<slug>/20-spec.md` from its template. Every section filled or marked "n/a — because …".
2. Design: give 2–3 real alternatives with trade-offs; choose one and say why. Prefer boring, observable, configurable.
3. Design for the review lenses up front: security model, scale budgets, observability, customisation points,
   failure-modes table, rollback. The reviewer will check exactly these (`.claude/harness/RUBRIC.md`).
4. Acceptance criteria: testable, numbered AC-n, each mapped to tests.
5. Tasks: T1..Tn, each about one commit, dependency-ordered, mapped to ACs, critical-path flagged.
6. Section 14: decisions a maintainer must make, each with your recommendation.
   If `docs.adr_dir` is set (`hconfig.py docs.adr_dir`) and the design makes an architecture decision (a new
   dependency or service, a data model or API contract, a cross-cutting pattern), draft an ADR there: next free
   number, the directory's template if it has one (e.g. `0000-template.md`), `Status: Proposed`, the alternatives
   from step 2. Link it from the spec. It becomes `Accepted` with the spec's approval.
7. Set `Status: Draft` and `python3 .claude/harness/scripts/wf-state.py <slug> set phase=specified`.

## Approval
Only when a maintainer (lead or collaborator in harness.json `team`) explicitly approves in chat: set `Status: Approved`, add a line to the spec change log
with the date, and run `wf-state.py <slug> set phase=approved approved_by="<their name or email>"`.
Never self-approve. `wf-state.py` refuses `approved` without `Status: Approved` and a maintainer in `approved_by`;
that catches a skipped step, it does not prove the approval happened, so only record one you saw in this chat.

## Finish with
TL;DR (approach, key trade-offs, decisions needed) and: "Next: approve, then `/wf-build <slug>` in a build session."
