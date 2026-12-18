# Changelog

All notable changes to this harness. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/). Nothing has been tagged yet: the first release will be
`v0.1.0` (`template/.claude/harness/VERSION`).

## [Unreleased]

### Added
- `/wf-correct` and `.claude/harness/LESSONS.md`: a correction is encoded at the highest level that works
  (architecture, type, lint or check whose error names the fix, test; prose last) and recorded with its enforcer.
  `wf-lessons.py` reports rows nothing enforces; the gate (`lessons.unenforced`) and the session banner show them.
  Reinstalls keep the table.
- `/wf-verify-setup` writes a project verify skill (launch, doctor, drive, evidence, cleanup) and a feature map, so
  `/wf-validate` and the adversary can prove behaviour in the running app. `validation.evidence_required` makes
  `validated` wait for captured evidence.
- The gate's `Workaround scan` lists added workaround comments, lint and type suppressions, skipped tests and
  `setTimeout(…, 0)` (`gate.diff_scan`: warn by default, or block / off).
- `/wf-handoff` continues a session in a fresh one, or with `--fork` starts a parallel session with its own goal.
  - The handoff file gets its facts from the script (transcript path, git state, board).
  - Claude fills the rest: constraints quoted verbatim, verified vs believed, ownership, resume steps.
- `/wf-sync` and `wf-sync.py`: parallel sessions share a board of one-line events (`DONE`, `CHANGED`, `NEW`,
  `NEED`, `DECIDED`). A `UserPromptSubmit` hook shows each session the other sessions' unread entries, capped.
- `sync.dir`: share one board between separate repos (for example a frontend and a backend repo).
- Check commands are detected from the repo on a fresh install or when a preset is applied. Sources: Makefile
  targets, package.json scripts with the lockfile's package manager, and Python (uv/poetry/pdm,
  ruff/flake8, mypy/pyright, pytest), Go and Rust conventions. Nothing is executed.
  - `install.sh --command key=value` sets a command; `--detect-commands` re-detects.
  - `detect-commands.py` lists the commands and flags any that cannot run here.
- Local mode creates an `AGENTS.md` for other coding agents (Codex, Cursor, …) when the repo has none, hidden
  through `.git/info/exclude`. A tracked or personal `AGENTS.md` is never touched.
- `/wf-pr` fills `.claude/harness/templates/pull-request.md` when the project has no PR template.
  It has What / Why / How / Testing / Screenshots / Risk and rollback, and a safety checklist.
- A pull request template for this repository.

- Resource hygiene, so that sessions, tests and services use the machine sparingly on a laptop or a shared VPS.
  - `resources` in `harness.json`: the project's Compose file, a cap on test workers, when services count as idle,
    and the memory below which heavy work gets a warning.
  - `wf-res.py`: `status`, `up` and `down` on one Compose project shared by every worktree, `reap` for idle
    services (only this project's containers, never while a Claude session works in the project), `retire` for
    a finished work item (prints the commands, removes nothing) and `preflight`.
  - The session banner adds a machine line (load, free memory, Claude sessions, running project services).
  - `RULES.md` and the `AGENTS.md` block ask agents to stop what they start and to respect the test-worker cap.
  - `/wf-tidy` proposes what to stop or remove and acts only on what a maintainer confirms.

### Changed
- `wf-state.py` refuses phase changes that skip the workflow or lack their proof: `approved` needs `Status: Approved`
  and a maintainer in `approved_by`, `passed` a PASS gate, `validated` a go result. `--force forced_by=<maintainer>`
  overrides and is recorded in the state's history; `workflow.enforce_transitions: false` turns it off. This is a
  tripwire against skipped steps, not proof of approval: the agent supplies `approved_by` itself, and with no
  `team` set in harness.json any name is accepted.
- `RULES.md` and the AGENTS.md block no longer restate what code enforces (lite-track mechanics, commit format);
  root-cause, `/wf-correct` and runtime-proof pointers take their place. Size is about the same.
- `/wf-handoff` tells you to close the old session after a continue handoff; an idle session still holds memory.
- `wf-loop.sh` warns before each round when memory is low (`wf-res.py preflight`).
- A preset's command that the repo cannot run (missing script, make target or package.json script) is replaced
  by a detected one, or cleared when none is found. Commands you set yourself are only reported.
- The installer warns when no test command is left, because the gate then requires no tests.

### Fixed
- In warn mode the session banner said "commit: ask, push: block" although the guard only warns. It now says so.
