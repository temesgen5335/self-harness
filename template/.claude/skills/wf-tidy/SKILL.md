---
name: wf-tidy
description: Free machine resources at the end of a task or a work item - stop idle project services and background processes, list finished worktrees and reclaimable Docker space, and remove them only after the maintainer confirms.
argument-hint: "[slug]"
disable-model-invocation: true
allowed-tools: Bash(python3 .claude/harness/scripts/wf-res.py status:*), Bash(python3 .claude/harness/scripts/wf-res.py retire:*), Bash(python3 .claude/harness/scripts/wf-res.py reap --dry-run), Bash(docker system df), Bash(git worktree list:*)
---
# Tidy machine resources

!`python3 .claude/harness/scripts/wf-res.py status`

## 1. Report
In at most 8 lines: memory and load, Claude sessions, this project's running services, worktrees whose branch is
merged, and what `docker system df` says is reclaimable. Name each thing you would stop or remove, and why.

## 2. Propose, then act only on what the maintainer confirms
Ask once, as one list the maintainer can pick from:
- **Background processes this session started** (dev servers, watchers, test UIs): stop them.
- **Project services** no other work item needs right now: `python3 .claude/harness/scripts/wf-res.py down`.
  Data and containers are kept; `wf-res.py up` brings them back.
- **Finished work items** (`$ARGUMENTS`, or each merged worktree): run `wf-res.py retire <slug>` and show its
  commands. Removing a worktree or a branch goes through the git guard; never work around it.
- **Docker space** over 2 GB reclaimable: print `docker image prune` and `docker builder prune` for the
  maintainer to run. They are machine-wide, so they are the maintainer's call. Never suggest `docker system prune -a`
  or `--volumes`: volumes hold databases.
- **Other Claude sessions** that look finished: tell the maintainer to close them (`/exit`). Never kill one.

Never stop, remove or prune anything yourself outside this project's Compose project and worktrees.

## 3. Close
Run `wf-res.py status` again and give the before and after in one line (memory free, containers running).
