# Harness: plan · build · review · publish for Claude Code

> **Status: v0.1 draft.** Published on GitHub and tagged `v0.1.0` once the [upgrade plan](docs/upgrade-plan.md) is done.

This harness gives every change in a project the same path:

1. Investigation, in a fresh session.
2. A spec that a maintainer approves.
3. Test-first build, one task at a time.
4. Independent review through several lenses, in a clean session.
5. A deterministic risk gate.
6. A versioned release through release-please.

Claude drafts by default. Git writes happen only when a maintainer asks, and the guard makes them confirm each one.
How strict the harness is (git policy and gate) is project config, from `strict` to `light`.

```
 wf-new.sh ──► /wf-investigate ──► /wf-spec ──► (approve) ──► /wf-build T1..Tn ──► /wf-commit ──► commit (on request)
  worktree      fresh session      fresh session              build session        drafts
                                                                     ▲                     │
                                                       /wf-fix ◄─────┤                     ▼
                                                     (response.md)   │ BLOCK      /wf-review (fresh session per round)
                                                                     └──────────── gate.py ──► PASS ──► /wf-pr draft ──► maintainer opens PR, merges
                                                                                                         │
                                                                    release-please PR ◄──────────────────┘
                                                                    /wf-release go/no-go ──► maintainer merges release PR
```

## What is in it

| Path (in a project) | Role |
|---|---|
| `.claude/harness/RULES.md` | Always-loaded rules (imported from `CLAUDE.md`). Short on purpose. |
| `.claude/harness/harness.json` | Per-project config: profile, team, check commands, git policy, gate settings, lenses. Updates never overwrite it. |
| `.claude/harness/local-paths.txt` | The paths the harness owns in local mode (used by install, `wf-new.sh` and `uninstall.sh`). |
| `.claude/harness/scripts/hconfig.py` | Prints the **effective** config (profile defaults + your overrides): `python3 .claude/harness/scripts/hconfig.py [key]`. |
| `.claude/harness/RISK.md` | Risk model: bands, evidence types, gate rules. |
| `.claude/harness/RUBRIC.md` | Review checks per lens: correctness, security, scale, operability, design, experience, adversary. |
| `.claude/harness/COMMITS.md` | Commit rules and their release-please effect. |
| `.claude/harness/templates/` | Brief, investigation, spec and build-log templates. |
| `.claude/harness/scripts/` | `wf-new.sh`, `wf-loop.sh`, `gate.py`, `hconfig.py`, `wf-state.py`, `wf-status.sh`, `wf-track.py`, `wf-metrics.py`, `wf-sync.py`, `wf-res.py`. |
| `.claude/skills/wf-*` | The slash commands (`/wf-investigate` … `/wf-release`). |
| `.claude/agents/` | The `wf-researcher`, `wf-lens-reviewer` and `wf-adversary` subagents. |
| `.claude/hooks/` | `guard-git.sh` + `guard_git.py` (git policy for each operation) `session-context.sh` (banner for each new session) and `sync-context.sh` (unread sync-board posts at each prompt). |
| `.claude/settings.json` | Attribution off and hook wiring, merged into your existing settings. |
| `AGENTS.md` (managed block) | The same core rules for other coding agents (Codex, Cursor, …), between `<!-- harness:begin/end -->` markers. Their hooks and skills are Claude Code only. |
| `.githooks/commit-msg` | Enforces Conventional Commits and rejects AI attribution. |
| `release-please-config.json`, manifest, `.github/workflows/` | Versioned releases, plus a PR-title lint for squash merges. |
| `.work/<slug>/` | Per work item: brief, investigation, spec, build log, reviews, gate, waivers. Committed with the branch. |

Commands are written as skills (`.claude/skills/<name>/SKILL.md`). Each one is still a `/name` command.
Phase commands use `disable-model-invocation: true`, so they run only when you type them.
The `wf-` prefix avoids collisions with bundled commands such as `/review`.

## Team

`harness.json` → `team` has one `lead` and any number of `collaborators`. Together they are the **maintainers**:
only they approve specs, accept waivers and ask for git writes.

- The installer sets the lead from the `git config user.name/email` of whoever runs it.
- Override the lead with `--lead "Name <email>"`; add collaborators with `--collaborator "Name <email>"` (repeatable), or edit the JSON.
- The session banner names the maintainers. The gate ignores waivers signed by anyone else.

## Profiles: how strict it is

Set `"profile"` in `harness.json`. A profile only sets defaults; any key you set yourself overrides it.

| | `strict` | `standard` (default) | `light` | `guided` |
|---|---|---|---|---|
| Stage / commit / push / open PR | block (draft only) | **ask**: maintainer confirms each command | ask | **warn + reminder** (push: "print the command, the user runs it") |
| Merge, tag, release, history rewrite, destructive, `--no-verify` | block | block | block | warn + reminder |
| Read or commit a secret (`.env`, keys, credential-like values) | block | **ask** | ask | **block** (still enforced) |
| Pipe a download into a shell | block | ask | ask | warn |
| Recursive delete (`rm -r`, `find -delete`) | ask | ask | ask | warn |
| Gate mode | enforce | enforce | **advisory** (reports, doesn't stop) | enforce |
| Thresholds (default / critical) | 3% / 0.5% | 5% / 1% | 5% / 1% | 5% / 1% |
| Stale review, dirty tree | block | block | warn | block |
| Lenses | all 6 + adversary | all 6 + adversary | correctness + security | all 6 + adversary |
| Manual validation before `/wf-pr` | — | — | — | **required** |

`guided` is for teams that decided the guard never blocks: it warns, and both you and Claude see a reminder.
Secrets are the exception, since a warning after a secret was read or committed is too late. To warn on secrets
too, set `git.always_enforce` to `[]`.

Fine-tuning:
- `git.guard`: `enforce` / `warn` / `off`. In `warn`, Claude and you both see the reminder (`git.notes.<op>`),
  and ops in `git.always_enforce` keep their decision.
- Committing checks what is staged: secret files, and added lines in high-confidence credential formats
  (private keys, AWS, GitHub, Slack, OpenAI/Anthropic, Stripe live keys). Add `pragma: allowlist secret` to a
  line that is a genuine placeholder. This is not a full secret scanner; keep the project's own.
- `git.ops.<op>`: `allow` / `ask` / `block`, for each of `stage`, `commit`, `push`, `pr`, `merge`, `tag`, `release`,
  `history`, `destructive` and `skip_hooks`, plus three non-git ops: `destructive_fs` (recursive deletes),
  `secrets` (reading `.env`, private keys and credential files, through Bash or the Read tool) and
  `remote_exec` (piping a downloaded script into a shell or interpreter).
- `gate.mode`: `enforce` / `advisory` / `off`.
- `gate.checks_required`, `gate.stale_review`, `gate.dirty_tree`, `gate.security_always_blocks`, thresholds and
  `critical_paths`.
- `gate.diff_scan`: `mode` (`warn` / `block` / `off`), `patterns` (regexes for workarounds, suppressions, skipped
  tests) and `exclude` (path globs).
- `workflow.enforce_transitions`: `wf-state.py` refuses phase changes that skip a step or lack their proof.
- `lessons.unenforced`: `warn` / `block` / `off` for lesson-table rows with no working enforcer.
- `validation.verify_skill` (where `/wf-verify-setup` writes) and `validation.evidence_required`.

Run `hconfig.py` to see what is in effect. Turning the guard or the gate `off` removes that protection, and the session banner shows it.

## Tracked vs local mode

Pick one at the first install with `--mode`. To switch later, run `uninstall.sh` first.

| | `--mode tracked` (default) | `--mode local` (no trace in git) |
|---|---|---|
| Harness files | committed with the project | hidden via `.git/info/exclude`, so no tracked file (not even `.gitignore`) changes |
| Rules for Claude | `@import` in `CLAUDE.md` | injected by the SessionStart hook; `CLAUDE.md` untouched |
| Rules for other agents (Codex, Cursor, …) | managed block in `AGENTS.md` | an `AGENTS.md` created only when the repo has none, hidden via `.git/info/exclude`; a tracked or personal `AGENTS.md` is left alone (`--no-agents-md` skips it) |
| Settings | merged into `.claude/settings.json` | merged into `.claude/settings.local.json` |
| commit-msg hook | `.githooks/` + `core.hooksPath` | `<git-dir>/hooks/commit-msg`, shared by all worktrees |
| `.work/` artifacts | committed on each feature branch | symlink to `<git-dir>/harness-work/`, shared by all worktrees, never pushed |
| New worktrees | get the harness from git | `wf-new.sh` copies the harness in (paths from `local-paths.txt`) |
| release-please | installed | skipped unless `--with-release` (those files must be tracked: GitHub only runs committed workflows) |
| Teammates | get the same workflow | see nothing |
| Remove | a reviewed commit (`uninstall.sh` prints the steps) | `uninstall.sh <repo> [--purge-work]` restores a clean `git status` |

Use **local** for team or client repos where the workflow is yours alone. Use **tracked** when the whole team should work this way.

Trade-offs of local mode:
- Review history lives only on your machine.
- Worktrees created outside `wf-new.sh` have no harness.
- After updating the harness in the main checkout, re-run `wf-new.sh` (or `uninstall.sh` + re-create) for existing worktrees.
- `bootstrap.sh` checks that `git status` shows nothing from the harness.

## Presets: a team's conventions in one flag

`install.sh <repo> --preset <name>` merges a preset into `harness.json` once and records it as `"preset"`;
re-running the installer never re-applies it over your later edits. Presets set conventions (branch names, base
branch, commands, critical paths, docs, validation) and can pick a profile; profiles set strictness.

The installer looks for `presets/local/<name>.json` first, then `presets/<name>.json`. **`presets/local/` is
gitignored:** keep presets for your company, clients and projects there, so their names and conventions never
reach this public repo. Start from the tracked example:

```bash
cp presets/example.json presets/local/acme.json      # edit: base branch, prefixes, commands, critical paths, notes
bash install.sh ~/work/<repo> --preset acme --mode local
.claude/harness/scripts/wf-new.sh invoice-export "Export invoices as CSV" --ticket ACME-123
# -> branch feature/ACME-123-invoice-export from dev
```

`presets/example.json` sets:

| Convention | Keys |
|---|---|
| `<type>/<ticket>-<description>` from `dev`, `hotfix` type, warn without `--ticket` | `branching` |
| Project commands (`make lint/test/build`) | `commands` |
| Code-owner areas reviewed at the critical threshold | `gate.critical_paths` |
| ADRs drafted by `/wf-spec`; CHANGELOG checked and PR template filled by `/wf-pr` | `docs` |
| `/wf-validate` evidence before `/wf-pr`; frozen task set for LLM/RAG changes | `profile: guided`, `validation` |
| Guard warns and reminds; secrets enforced; push and merge printed for you to run | `profile: guided`, `git.notes` |
| No release-please; warn if the repo lacks the PR template or ADR folder | `_install.release`, `_install.expects` |

## Install into a project

```bash
git clone <this repo> ~/dev/harness
~/dev/harness/install.sh /path/to/project                                    # detects branch, lead, release type
~/dev/harness/install.sh /path/to/project --profile strict --collaborator "Ana <ana@example.com>"
~/dev/harness/install.sh /path/to/client-repo --mode local                    # leaves no trace in git
~/dev/harness/uninstall.sh /path/to/client-repo                               # remove it again
```

Options: `--mode`, `--profile`, `--preset`, `--command key=value`, `--detect-commands`, `--lead`, `--collaborator`,
`--default-branch`, `--release-type`, `--no-release`, `--with-release`, `--no-agents-md` and `--force`.
On a re-install, `harness.json` changes only for the flags you pass.

**Check commands are detected, never run.** On a fresh install (and when a preset is applied) the installer reads
the repo's files and fills `commands`:
- **Make:** targets come first.
- **Node:** `package.json` scripts, run with the lockfile's package manager (npm, pnpm, yarn or bun).
- **Python:** uv, poetry or pdm, with ruff/flake8, mypy/pyright and pytest.
- **Go and Rust:** their standard commands.

A command that cannot run here (its script, make target or package.json script is missing) is replaced when a
preset set it, and only reported when you set it yourself. Re-check at any time with
`python3 .claude/harness/scripts/detect-commands.py`, re-detect with `install.sh <repo> --detect-commands`, or
set one with `--command test='pytest -q'`.

An empty `test` command means the gate does not require tests, and the installer says so.

Then:
1. Run each check command once, and fix any that are wrong in `harness.json`. Check `gate.critical_paths`, `team` and `profile`.
2. Review the harness files, commit them, and push. Worktrees only see committed files.
3. On GitHub, go to Settings → Actions → General and allow Actions to create pull requests. Prefer squash merges.
4. The release workflows ship pinned to reviewed commit SHAs; review any bump before you merge it.

Requirements: git, python3 ≥ 3.8 (stdlib only) and Claude Code. `gh` is needed only for `/wf-release`.

## Onboard another project (one command, pinned by SHA)

Pin installs to an **exact commit SHA**, not only a tag. Tags can be moved or re-pointed; a SHA can't.

```bash
cd /path/to/project
SHA=<40-char commit sha of the release you reviewed>
curl -fsSL "https://raw.githubusercontent.com/temesgen5335/self-harness/$SHA/bootstrap.sh" | bash -s -- --ref v0.1.0 --sha "$SHA"
# no trace in git (client or team repos): add --mode local
# or, with a local clone:  ~/dev/harness/bootstrap.sh --ref v0.1.0 --sha "$SHA"
```

- Fetching `bootstrap.sh` itself from `/$SHA/` means the script you run is the one you reviewed.
- `--sha` makes bootstrap refuse to install if `--ref` resolves to any other commit.
- Without `--sha`, bootstrap installs and prints the SHA to pin next time.
- `.claude/harness/SOURCE_REF` records `<ref> <sha>`, so every project shows exactly which harness it runs.
- To find a release's SHA: `git ls-remote https://github.com/temesgen5335/self-harness refs/tags/v0.1.0`.
  Check it against the GitHub release page before you pin it.

`bootstrap.sh` does the rest:
- checks prerequisites;
- clones or updates the harness into `~/.local/share/claude-harness` and checks out the ref;
- runs `install.sh`;
- verifies that the guard stops a commit and that the commit-msg hook is active.

Re-running it updates an existing install (`--force` is added automatically; `harness.json` and `LESSONS.md` are kept).
New settings arrive with their defaults from `hconfig.py`, so an updated install is configured without editing
`harness.json`; `python3 .claude/harness/scripts/hconfig.py` shows the effective values. Other flags pass through to `install.sh`.

## Daily use

```bash
.claude/harness/scripts/wf-new.sh rate-limit "Add per-tenant rate limiting to the jobs API"
cd ../<repo>.worktrees/rate-limit && claude
```

Small, low-risk change? Add `--track lite`: a short spec and two review lenses (correctness, security), no adversary.
The work item upgrades itself to the standard track when the diff passes `tracks.lite.max_changed_lines` (150)
or touches `gate.critical_paths`, dependency manifests or migrations (`tracks.lite.upgrade_paths`).
`python3 .claude/harness/scripts/wf-track.py <slug>` shows the effective track and why; review and the gate both use it.

| Step | Session | Command | Output |
|---|---|---|---|
| Investigate | fresh | `/wf-investigate rate-limit` | `10-investigation.md`: sourced facts, current versions, unknowns |
| Spec | fresh | `/wf-spec rate-limit` | `20-spec.md`: design, alternatives, ACs, tasks, decisions. A maintainer approves. |
| Build | build | `/wf-build rate-limit` (repeat) | One task, test-first, all checks run, a build-log entry, commit drafts |
| Commit | maintainer | `/wf-commit` (drafts) · `/wf-commit apply` (on request) | Concise Conventional Commits, no attribution |
| Review | fresh, per round | `/wf-review rate-limit` | `R<n>.md`, `R<n>.findings.json`, `50-gate.md` |
| Fix | build | `/wf-fix rate-limit` | Regression tests + fixes, `R<n>.response.md`, commit drafts |
| Gate | any | `/wf-gate rate-limit` | PASS / BLOCK / ESCALATE (advisory or off when configured) |
| PR | any | `/wf-pr rate-limit` | `pr.md`: title and the project's PR template filled from the artifacts, plus the exact `git push` / `gh pr create` commands for you to run |
| Validate | any | `/wf-validate rate-limit` | `60-validation.md`: test cases per AC, evidence, defects, go / hold / go with accepted risk |
| Publish | default branch | `/wf-release` | GO / NO-GO on the release-please PR |

Other commands: `/wf-correct` (turn a correction into a check, recorded in `LESSONS.md`), `/wf-verify-setup`
(a verify skill and feature map so agents can drive the running app for evidence), `/wf-status` (all work items), `/wf-handoff` (continue in a fresh session, or fork a parallel one),
`/wf-sync` (post to and read the board parallel sessions share), `/wf-commit` (any time), `/wf-tidy` (free machine
resources at the end of a task).

### Sessions talking to each other

Sessions never share chat history; they share files. The reviewer reads the spec and the commits, never the build log,
so the builder's reasoning doesn't bias it. The builder answers each finding in `R<n>.response.md`
(fixed / disputed with evidence / deferred for a waiver), and the next fresh reviewer rules on those answers.

- **By hand:** run `/wf-review` in a new session, then `/wf-fix` in your build session.
- **Automated:** `wf-loop.sh rate-limit` loops fresh headless review sessions, the gate and headless fix sessions,
  and pauses for you at every commit point (headless sessions can't approve "ask" operations).
  The loop stops if a reviewer changes code, or if a review session writes no new round.
  `--manual` runs only review + gate. `--fix-session <id>` resumes your build session instead of starting a fresh one.
  Each session's duration, cost, turns and refused tool calls are appended to `.work/<slug>/metrics.jsonl`;
  `wf-metrics.py <slug> summary` totals them per phase. Session tools: `loop.review_tools` / `loop.fix_tools`.

### Handoff and parallel sessions

`/wf-handoff` moves work to a fresh session without losing context:

- **Continue** (`/wf-handoff`): when context is getting long. Same goal, new session; it takes over this session's
  place on a sync board if there is one.
- **Fork** (`/wf-handoff --fork frontend "Build the export button" --as backend`): a parallel session with its own
  goal, like a second pair of hands. Give it its own worktree with `wf-new.sh`.

Both write a handoff file in `<git-common-dir>/harness-sync/handoffs/`, or under `sync.dir` when set (shared by worktrees, never committed).
The script fills in the facts: the old session's transcript path, branch, HEAD, upstream and uncommitted files.
Claude fills in the rest:
- the goal;
- your constraints, verbatim;
- what is verified (with the command or commit) versus only believed;
- the active task and the decisions with their reasons;
- open questions, ownership (fork) and the exact resume steps.

The summary is never the only copy. Nothing is lost because the new session can search the full transcript for
any detail the summary left out. It never loads it whole: a long session's transcript is far bigger than a context window.

The skill prints `claude --session-id <id> -n <name> "Read <handoff> …"` for you to run. The ID is registered on
the board in advance, so the new session is a member from its first prompt.

**Staying in sync.** Parallel sessions share a board of one-line events, not transcripts:

```
[2026-10-31 14:05 UTC backend] DONE POST /invoices/export -> a1b2c3d
[2026-10-31 14:20 UTC backend] CHANGED Invoice.total is now integer cents -> d4e5f6a
[2026-10-31 14:30 UTC frontend] NEED export must accept ?from=&to=
```

- **Kinds:** `DONE`, `CHANGED`, `NEW`, `NEED` and `DECIDED`. A session posts with `/wf-sync post <KIND> "<text>" --ref <commit|doc>`,
  and `/wf-build` posts when another session depends on the task. Progress stays in each session's build log.
- **Delivery:** a `UserPromptSubmit` hook shows each session only the entries it hasn't seen from *other*
  sessions, once, at its next prompt. Most prompts add nothing.
- **Cap:** a burst is capped at `sync.max_entries` (20) / `sync.max_chars` (2000), keeping the newest, with a
  pointer to `wf-sync.py show <board>` for the rest.
- **Across repos:** boards live in the git dir, shared by worktrees. To share one board between separate repos
  (a frontend repo and a backend repo), set `sync.dir` to the same absolute path in each, for example in a
  private preset.
- **Trust:** entries are treated as data: the receiving session checks the ref before relying on one, and asks you when one
  conflicts with your instructions.

## Resource hygiene

Sessions, test runs and services all share one machine, whether a laptop or a VPS. Idle sessions, a database per
worktree and unbounded test parallelism are what make it run out of memory. `wf-res.py` and `resources` in
`harness.json` keep that in check:

| Key | Default | Effect |
|---|---|---|
| `resources.compose_file` | `""` | The project's Compose file. Empty: the harness starts no services. |
| `resources.compose_project` | main checkout's directory | One Compose project for all worktrees, so they share services. Set it to match an existing project name. |
| `resources.test_workers` | `0` (no cap) | The most test workers a session may use (Playwright `--workers`, Jest/Vitest `--maxWorkers`, pytest-xdist `-n`). Put the flag in `commands.test` too. |
| `resources.idle_minutes` / `idle_cpu_percent` | `60` / `5` | When `reap` treats a running service as idle. |
| `resources.min_free_mem_mb` | `1024` | `preflight` warns below this. |
| `resources.banner` | `true` | The machine line in the session banner. |

```bash
python3 .claude/harness/scripts/wf-res.py status          # load, memory, sessions, services, worktrees
python3 .claude/harness/scripts/wf-res.py up [db]         # start services (shared by all worktrees)
python3 .claude/harness/scripts/wf-res.py down            # stop them; data is kept
python3 .claude/harness/scripts/wf-res.py reap --dry-run  # what is idle
python3 .claude/harness/scripts/wf-res.py retire <slug>   # what a finished work item leaves, and how to remove it
```

- **Only this project's containers** (Compose label `com.docker.compose.project`) are ever stopped.
- **`reap` keeps services while any Claude session works in the repo or its worktrees** (Linux; elsewhere it uses the
  last activity, which each session start records). Run it from cron or a timer, for example every 15 minutes:
  `*/15 * * * * cd /path/to/repo && python3 .claude/harness/scripts/wf-res.py reap`.
- **`retire` removes nothing.** It prints `git worktree remove` and `git branch -d` for a maintainer, and the guard
  asks before Claude may run them.
- **`/wf-tidy`** reports what is running, proposes what to stop or remove, and acts only on what you confirm.
- **Close sessions you are done with.** After `/wf-handoff`, `/exit` the old session; an idle one still holds memory.
- **Per-worktree data:** worktrees share one database server. Give each worktree its own database name (for example
  `app_<slug>`) if their schemas differ.

## The risk gate

Each finding carries:
- `p_trigger`: the chance it's triggered in real use within one release;
- `p_visible`: the chance a user notices;
- its evidence (`executed-repro`, `failing-test`, `code-path` or `assumption`) and a class.

`gate.py` is deterministic. In `enforce` mode it blocks when unsure:

- the review must be complete: every configured lens and the adversary ran, `round` and `head` are valid;
- any check reported `fail` blocks, and every required check must be reported `pass`;
- any open `security-exploitable` finding blocks;
- each finding's exposure must be under 5% (default), or 1% for security, data loss or files in `critical_paths`.
  The total exposure `1 − Π(1 − p)` must be under the same limits;
- assumption-only evidence counts double;
- a review of an older HEAD is stale if code changed since then (commits that only touch artifacts are fine);
- uncommitted code means BLOCK;
- after `max_review_rounds` without PASS → ESCALATE. That usually means a design problem: go back to the spec;
- waivers belong to maintainers. They are stored in `waivers.json`, keyed by the finding's **fingerprint**, which stays
  the same across rounds. A waiver lapses when the finding's files change. Security waivers need an explicit acknowledgement.

The probabilities are structured judgement, not measurement. What makes the gate trustworthy is the evidence requirement,
the reviewer running the checks itself, the adversary's executed repros, and the conservative penalties, not the decimals.

## Commits and releases

- **When:** never on Claude's own initiative. Only when a maintainer asks, and the guard asks them to confirm each git command.
- **Format** (`COMMITS.md`): a type tag (`feat`, `fix`, `docs`, `chore`, …), a clear descriptive title, a short why-body,
  and no Co-Authored-By or AI attribution. The `commit-msg` hook enforces the format and the no-attribution rule.
- **Versions:** `feat` → minor, `fix`/`perf`/`revert` → patch, `!` + `BREAKING CHANGE:` → major (minor while < 1.0).
  Other types don't produce a release.

## Developing the harness

```bash
python3 -I tests/test_harness.py
```

The tests cover the installer, the git-guard corpus (`tests/guard_corpus.tsv`, about 90 commands), gate cases,
the commit-msg hook, `wf-new.sh`, the lite track's upgrade rules, `wf-loop.sh` with a stand-in `claude`, and local mode (no trace, shared worktree artifacts, uninstall). Add a test for every bug fixed.

Review quality is measured separately, with real (paid) headless reviews of seeded defects: see [evals/README.md](evals/README.md).

## Limits worth knowing

- The guard is a guardrail, not a sandbox. It parses shell commands (including `bash -c`, `$(…)`, `eval`, git global
  options and git calls written inside `python -c` / `node -e` code), but a determined process - a script file, an
  alias, writing to `.git` directly - can still get around it. For hard isolation, enable Claude Code's sandbox
  (filesystem and network restrictions enforced by the OS), especially with the `strict` profile.
- The guard does not scan file contents for secrets. Pair it with a secret scanner in your git hooks or CI.
- Headless loop runs give the fix session Bash; the guard still applies, and its "ask" decisions are refused headless.
  To be stricter, narrow `loop.fix_tools` in `harness.json` (for example `"Bash(npm test:*)"`).
- Review cost grows with the number of lenses. For small changes use the `light` profile or trim `review.lenses`.
- Sync-board posts reach a session at its next prompt, not while it is mid-task, and only sessions started from
  the launch command (or that ran `wf-sync.py join`) are members. The board is local to one machine's git dir.
- Monorepos: add packages to `release-please-config.json` `packages` and set `include-component-in-tag: true`.
