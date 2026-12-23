---
name: wf-verify-setup
description: Generate the project's verification skill — a scripted way for an agent to launch the real app, drive it the way a user does, and capture evidence (screenshots, transcripts, responses) — plus a feature map. Use once per project, when /wf-validate has no way to prove behaviour in a running app, or when the map is out of date.
argument-hint: "[app surface to focus on]"
disable-model-invocation: true
allowed-tools: Bash(git log:*), Bash(ls:*), Bash(python3 .claude/harness/scripts/*)
---
# Set up runtime verification

Target: !`python3 .claude/harness/scripts/hconfig.py validation.verify_skill`
Mode: !`python3 .claude/harness/scripts/hconfig.py mode`

Review the diff, and also prove the behaviour: an agent that can run the app and show what happened catches what
a diff review misses. You write for the next agent, which reads this cold, mid-task, and has never seen the app.
Adapted from pstack `/create-verification-skill` (Lauren Tan, MIT).

## 1. Interview the repo, not the user
From the code and docs; ask a maintainer only what you cannot observe.
- **Surface**: what a user touches (web UI, CLI/TUI, desktop, API, mobile, library). Pick the primary one.
- **Run**: the repo's own dev command (Makefile, package scripts, README), ports, env var *names*, seed data, auth.
  Never read `.env` or real credentials; test data is synthetic.
- **Drive**: existing harnesses first (Playwright/Cypress, HTTP clients, PTY/expect helpers), then a generic recipe:
  browser automation for web, a PTY/tmux session for CLI/TUI, plain HTTP for services.
- **Observe**: screenshots, terminal transcripts, response bodies, logs, exit codes, database state.
- **Isolate**: can a second instance run beside the user's (ports, data dirs)? If not, the skill refuses to drive
  a shared instance.

If the app does not start as is, report exactly why and stop: a skill written against a broken start teaches wrong steps.

## 2. Write the skill at the target path
`SKILL.md` with frontmatter (`name` = the directory name, a `description` naming the app, surface and when to use it)
and these sections, each with the real commands and selectors from this repo, no placeholders:
- **Launch**: the command, how to tell it is *usable* (not just a port answering), and teardown.
- **Doctor**: one read-only check that the instance is ours, up, and the right build.
- **Drive**: stable handles (ARIA labels, data attributes, routes, prompt strings), not coordinates.
- **Evidence**: capture the action and the resulting state and side effects (rows, files, messages), on the real
  user path, not test-only endpoints. Evidence goes to `.work/<slug>/evidence/` and survives cleanup.
- **Cleanup**: stop only what this run started; never kill by process name.

## 3. Seed the feature map
`features/README.md` (index) and one file per user-facing feature (start with the top 3–5), each with:
`Sub-features`, `How to get to it (user POV)`, `Driving it`, `Gotchas`. The map gives agents and people one
vocabulary ("the export button on Orders", not "the thingy on the left"). A journey the seed data cannot satisfy
fails and the reason goes in `Gotchas`; never weaken a journey to make it pass.

## 4. Prove it before handing it over
Run the skill once end to end: launch, doctor, drive ONE mapped feature, capture evidence, clean up, and confirm the
evidence still exists. A skill that was never run is a draft. Report what you ran and what it showed.

## Finish with
The path written, the features mapped, the proof run, and: "`/wf-validate` uses it for the cases it can drive.
Keep the map current when features change (re-run `/wf-verify-setup <feature>`)." Draft the commit with
`/wf-commit` (in local mode the skill stays out of git).
