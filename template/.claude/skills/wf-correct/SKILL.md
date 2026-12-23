---
name: wf-correct
description: Turn a correction into something that fails — after a maintainer corrects the agent, or the same mistake shows up twice. Fixes the mistake, encodes it at the highest level that works (architecture, type, lint or check whose error names the fix, test; prose last), proves the check fails on the real mistake, and records it in the lesson table.
argument-hint: "[the correction, in a few words]"
disable-model-invocation: true
allowed-tools: Bash(git log:*), Bash(git show:*), Bash(git diff:*), Bash(python3 .claude/harness/scripts/*)
---
# Correct

Lessons: !`python3 .claude/harness/scripts/wf-lessons.py`

Make the next agent unable to repeat the mistake. Assume it sees only the files it opens, copies the nearest
example and takes the shortest path that compiles. Adapted from pstack `/correct` (Lauren Tan, MIT).

## 1. Name the mistake class
From `$ARGUMENTS`, or the correction just given in this chat. Find its real instances (git log, reverts, review
findings, the gate's `Workaround scan`, comments that explain a workaround). If the table already has the rule and
nothing enforces it, this is a repeat: it must be encoded now, not reworded.

## 2. Encode it at the highest level that works
1. **Architecture**: one owner per piece of state, one supported way per task; hide internals so the wrong import
   fails; delete the old way an agent would copy.
2. **Types**: make the bad state impossible to write.
3. **Lint or check**: if bad code still compiles, a rule whose error message names the file, type or function to
   use instead. If the pattern is already common, fail only on new occurrences.
4. **Test**: of the behaviour, one that fails when it breaks.
5. **Prose last**, only for a judgment call; nothing fails when an agent skips it.

The check runs through the project's own commands (`commands` in harness.json). In a repo where the harness is
local (`hconfig.py mode`), do not add files the team did not ask for: put the check under `.claude/harness/checks/`
and propose the harness.json `commands.lint` change that runs it. Changing project code, CI or commands is a
maintainer decision: draft it and stop if this chat did not ask for it.

## 3. Prove it
Run the new check against the real mistake (a past commit, or reintroduce it in a scratch copy): it must fail, with
an error that names the fix. Then run it on the fixed code: it must pass. Record the command and both results.

## 4. Record it
Add or update a row in the lesson table (`hconfig.py lessons.file`): next free `L-n`, the mistake, `Enforced by`
= the enforcing file (`path` or `path:line`), `Proof` = the command and commit. A judgment call keeps `prose`.
Drop a row once its mistake cannot happen at all (the old way was deleted).

## Finish with
Per class: the evidence, the level chosen and why a higher level did not work, the proof, and the drafted commit
(`/wf-commit`). Then `python3 .claude/harness/scripts/wf-lessons.py`.
