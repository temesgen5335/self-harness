#!/usr/bin/env python3
"""Machine-resource hygiene for one project: what the work is using, starting and stopping the project's
services, stopping what sits idle, and what a finished work item leaves behind. Works the same on a laptop
and on a shared VPS; the limits are project config (`resources` in harness.json).

Usage: wf-res.py <command>
  status [--json]   machine load and memory, Claude sessions, this project's containers and worktrees
  banner [--touch]  one line for the session banner; never fails. --touch also records activity.
  up [service...]   start the project's services (resources.compose_file) detached, and record activity
  down [service...] stop the project's containers; containers and volumes are kept (`up` brings them back)
  reap [--dry-run]  stop the project's running containers when nothing is using them: no Claude session
                    working in the repo or its worktrees, no activity for resources.idle_minutes, and CPU
                    under resources.idle_cpu_percent. Meant for cron or a timer; inside a session use `down`.
  retire <slug>     what a finished work item leaves behind (worktree, branch, size), and the commands to
                    remove it. Removes nothing itself: discarding a worktree is a maintainer's call.
  preflight         exit 1 with a warning when available memory is under resources.min_free_mem_mb
  touch             record activity now

Only containers of this project's Compose project (label com.docker.compose.project) are ever stopped.
The Compose project is resources.compose_project, or the main checkout's directory name, so all worktrees
share one set of services instead of starting their own.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hconfig import ConfigError, load  # noqa: E402


def sh(cmd, timeout=10, cwd=None):
    """Run a command; None when it is missing or too slow."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired):
        return None


def git(*args) -> str:
    r = sh(["git", *args])
    return r.stdout.strip() if r and r.returncode == 0 else ""


# ---- where things are -------------------------------------------------------------------------------------

def repo_root() -> pathlib.Path:
    top = git("rev-parse", "--show-toplevel")
    if not top:
        raise SystemExit("wf-res: not inside a git repository")
    return pathlib.Path(top)


def common_dir(root: pathlib.Path) -> pathlib.Path:
    p = pathlib.Path(git("rev-parse", "--git-common-dir") or ".git")
    return (p if p.is_absolute() else root / p).resolve()


def main_checkout(root: pathlib.Path) -> pathlib.Path:
    c = common_dir(root)
    return c.parent if c.name == ".git" else root


def compose_project(cfg: dict, root: pathlib.Path) -> str:
    """Compose's own normalisation of a project name: lower case, [a-z0-9_-], starting with a letter or digit."""
    name = cfg["resources"].get("compose_project") or main_checkout(root).name
    return re.sub(r"^[^a-z0-9]+", "", re.sub(r"[^a-z0-9_-]", "", name.lower())) or "project"


def activity_file(root: pathlib.Path) -> pathlib.Path:
    return common_dir(root) / "harness-res" / "last-active"


def touch(root: pathlib.Path) -> None:
    f = activity_file(root)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds") + "\n")


def idle_minutes(root: pathlib.Path):
    """Minutes since the last recorded activity, or None when none was recorded."""
    try:
        t = datetime.datetime.fromisoformat(activity_file(root).read_text().strip())
    except (OSError, ValueError):
        return None
    return (datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() / 60


# ---- the machine ------------------------------------------------------------------------------------------

def memory_mb():
    """(available, total) in MB, or (None, None) when this OS is not supported."""
    try:
        info = dict(l.split(":", 1) for l in pathlib.Path("/proc/meminfo").read_text().splitlines() if ":" in l)
        kb = lambda k: int(info[k].split()[0])  # noqa: E731
        return kb("MemAvailable") // 1024, kb("MemTotal") // 1024
    except (OSError, KeyError, ValueError):
        pass
    total, vm = sh(["sysctl", "-n", "hw.memsize"], 3), sh(["vm_stat"], 3)  # macOS
    if not (total and vm and total.returncode == 0 and vm.returncode == 0):
        return None, None
    page = int((re.search(r"page size of (\d+)", vm.stdout) or [0, 4096])[1])
    pages = sum(int(m) for m in re.findall(r"Pages (?:free|inactive|speculative):\s+(\d+)", vm.stdout))
    return pages * page // 2**20, int(total.stdout.strip()) // 2**20


def claude_sessions():
    """[(pid, cwd or None)] for running Claude Code processes. The cwd is known on Linux only."""
    out = []
    proc = pathlib.Path("/proc")
    if (proc / "self/comm").exists():
        for p in proc.iterdir():
            if not p.name.isdigit():
                continue
            try:
                if (p / "comm").read_text().strip() != "claude":
                    continue
                out.append((int(p.name), os.readlink(p / "cwd")))
            except OSError:
                continue
        return out
    r = sh(["ps", "-A", "-o", "pid=,comm="], 5)
    for line in (r.stdout.splitlines() if r and r.returncode == 0 else []):
        pid, _, comm = line.strip().partition(" ")
        if os.path.basename(comm.strip()) == "claude":
            out.append((int(pid), None))
    return out


def under(path: str, root: pathlib.Path) -> bool:
    try:
        pathlib.Path(path).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


# ---- the project ------------------------------------------------------------------------------------------

def containers(project: str):
    """This project's containers as dicts (id, name, state, status), or None when docker is unavailable."""
    r = sh(["docker", "ps", "-a", "--filter", f"label=com.docker.compose.project={project}",
            "--format", "{{.ID}}\t{{.Names}}\t{{.State}}\t{{.Status}}"], 10)
    if not r or r.returncode != 0:
        return None
    rows = [l.split("\t") for l in r.stdout.splitlines() if l.strip()]
    return [dict(zip(("id", "name", "state", "status"), row)) for row in rows if len(row) == 4]


def cpu_percent(ids):
    r = sh(["docker", "stats", "--no-stream", "--format", "{{.ID}}\t{{.CPUPerc}}", *ids], 30)
    out = {}
    for line in (r.stdout.splitlines() if r and r.returncode == 0 else []):
        cid, _, pct = line.partition("\t")
        try:
            out[cid.strip()[:12]] = float(pct.strip().rstrip("%"))
        except ValueError:
            pass
    return out


def worktrees():
    out, cur = [], {}
    for line in git("worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if cur:
                out.append(cur)
            cur = {}
        elif line.startswith("worktree "):
            cur["path"] = line[9:]
        elif line.startswith("branch "):
            cur["branch"] = line[7:].replace("refs/heads/", "", 1)
    return out


def base_branch(cfg: dict) -> str:
    return cfg.get("branching", {}).get("base") or cfg["default_branch"]


def merged(branch: str, base: str) -> bool:
    for ref in (f"origin/{base}", base):
        if git("rev-parse", "--verify", "--quiet", ref):
            r = sh(["git", "merge-base", "--is-ancestor", branch, ref])
            if r and r.returncode == 0:
                return True
    return False


# ---- commands ---------------------------------------------------------------------------------------------

def gb(mb) -> str:
    return "?" if mb is None else f"{mb / 1024:.1f} GB"


def snapshot(cfg, root) -> dict:
    avail, total = memory_mb()
    load1 = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
    project = compose_project(cfg, root)
    conts = containers(project)
    roots = [pathlib.Path(w["path"]) for w in worktrees()] or [root]
    sessions = claude_sessions()
    here = [s for s in sessions if s[1] and any(under(s[1], r) for r in roots)]
    return {"load": load1, "cpus": os.cpu_count(), "mem_available_mb": avail, "mem_total_mb": total,
            "claude_sessions": len(sessions), "claude_sessions_here": len(here), "project": project,
            "containers": conts, "idle_minutes": idle_minutes(root)}


def cmd_status(cfg, root, args) -> int:
    s = snapshot(cfg, root)
    wts = worktrees()
    base = base_branch(cfg)
    for w in wts:
        w["merged"] = bool(w.get("branch")) and w["branch"] != base and merged(w["branch"], base)
    if "--json" in args:
        print(json.dumps({**s, "worktrees": wts}, indent=2))
        return 0
    res = cfg["resources"]
    load = "?" if s["load"] is None else f"{s['load']:.1f}"
    print(f"machine   load {load} on {s['cpus']} CPUs · {gb(s['mem_available_mb'])} free of {gb(s['mem_total_mb'])}")
    here = f" ({s['claude_sessions_here']} in this project)" if s["claude_sessions_here"] else ""
    print(f"claude    {s['claude_sessions']} session(s) running{here}")
    if s["containers"] is None:
        print(f"services  docker not available (Compose project '{s['project']}')")
    else:
        print(f"services  Compose project '{s['project']}': "
              f"{sum(c['state'] == 'running' for c in s['containers'])} running of {len(s['containers'])}")
        for c in s["containers"]:
            print(f"          {c['name']:<32} {c['status']}")
    idle = s["idle_minutes"]
    print(f"activity  {'none recorded' if idle is None else f'{idle:.0f} min ago'} "
          f"(reap after {res['idle_minutes']} min)")
    print(f"worktrees {len(wts)}")
    for w in wts:
        tag = " · merged into " + base if w["merged"] else ""
        print(f"          {w['path']}  [{w.get('branch', 'detached')}{tag}]")
    if res.get("test_workers"):
        print(f"tests     run with at most {res['test_workers']} workers (resources.test_workers)")
    return 0


def cmd_banner(cfg, root, args) -> int:
    try:
        if "--touch" in args:
            touch(root)
        res = cfg["resources"]
        if not res.get("banner", True):
            return 0
        s = snapshot(cfg, root)
        parts = []
        if s["load"] is not None:
            parts.append(f"load {s['load']:.1f}/{s['cpus']}")
        if s["mem_available_mb"] is not None:
            low = " (LOW)" if s["mem_available_mb"] < res["min_free_mem_mb"] else ""
            parts.append(f"{gb(s['mem_available_mb'])} free{low}")
        parts.append(f"{s['claude_sessions']} Claude session(s)")
        if s["containers"]:
            parts.append(f"{sum(c['state'] == 'running' for c in s['containers'])} project container(s) running")
        if res.get("test_workers"):
            parts.append(f"test workers ≤ {res['test_workers']}")
        print(f"[harness] machine: {' · '.join(parts)} · stop what you started before you finish (wf-res.py)")
    except Exception:  # the banner must never break a session start
        pass
    return 0


def compose(cfg, root, verb, services):
    f = cfg["resources"].get("compose_file")
    if not f:
        return None
    path = root / f
    if not path.exists():
        print(f"wf-res: resources.compose_file {f} not found in {root}", file=sys.stderr)
        return 3
    r = sh(["docker", "compose", "-p", compose_project(cfg, root), "-f", str(path), *verb, *services], 600)
    if r is None:
        print("wf-res: docker compose is not available", file=sys.stderr)
        return 3
    sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
    return r.returncode


def cmd_up(cfg, root, args) -> int:
    code = compose(cfg, root, ["up", "-d"], args)
    if code is None:
        print("wf-res: set resources.compose_file in harness.json to let the harness start services", file=sys.stderr)
        return 3
    if code == 0:
        touch(root)
    return code


def cmd_down(cfg, root, args) -> int:
    code = compose(cfg, root, ["stop"], args)
    if code is not None:
        return code
    conts = containers(compose_project(cfg, root))  # no compose file: stop by label
    if conts is None:
        print("wf-res: docker not available; nothing stopped", file=sys.stderr)
        return 3
    ids = [c["id"] for c in conts if c["state"] == "running" and (not args or c["name"] in args)]
    if not ids:
        print("nothing running")
        return 0
    r = sh(["docker", "stop", *ids], 120)
    print(f"stopped {len(ids)} container(s)" if r and r.returncode == 0 else "wf-res: docker stop failed")
    return 0 if r and r.returncode == 0 else 1


def cmd_reap(cfg, root, args) -> int:
    res, dry = cfg["resources"], "--dry-run" in args
    project = compose_project(cfg, root)
    conts = containers(project)
    if conts is None:
        print("wf-res: docker not available; nothing to reap")
        return 0
    running = [c for c in conts if c["state"] == "running"]
    if not running:
        print(f"nothing running in Compose project '{project}'")
        return 0
    roots = [pathlib.Path(w["path"]) for w in worktrees()] or [root]
    busy = [pid for pid, cwd in claude_sessions() if cwd and any(under(cwd, r) for r in roots)]
    if busy:
        print(f"kept: {len(busy)} Claude session(s) working in this project (pid {', '.join(map(str, busy))})")
        return 0
    idle = idle_minutes(root)
    if idle is not None and idle < res["idle_minutes"]:
        print(f"kept: last activity {idle:.0f} min ago (idle after {res['idle_minutes']} min)")
        return 0
    cpu = cpu_percent([c["id"] for c in running])
    stop = [c for c in running if cpu.get(c["id"][:12], 0.0) < res["idle_cpu_percent"]]
    for c in running:
        if c not in stop:
            print(f"kept: {c['name']} is busy ({cpu.get(c['id'][:12], 0):.1f}% CPU)")
    if not stop:
        return 0
    names = ", ".join(c["name"] for c in stop)
    if dry:
        print(f"would stop: {names}")
        return 0
    r = sh(["docker", "stop", *[c["id"] for c in stop]], 120)
    if not (r and r.returncode == 0):
        print(f"wf-res: docker stop failed for {names}", file=sys.stderr)
        return 1
    print(f"stopped (idle): {names} · start again with wf-res.py up")
    return 0


def cmd_retire(cfg, root, args) -> int:
    if not args:
        print("usage: wf-res.py retire <slug>", file=sys.stderr)
        return 3
    slug, base = args[0], base_branch(cfg)
    main = main_checkout(root).resolve()
    match = [w for w in worktrees() if pathlib.Path(w["path"]).resolve() != main and (
        pathlib.Path(w["path"]).name == slug or re.search(rf"(^|[/-]){re.escape(slug)}$", w.get("branch", "")))]
    if not match:
        print(f"no worktree for '{slug}' (git worktree list)")
        return 3
    for w in match:
        path, branch = w["path"], w.get("branch", "")
        du = sh(["du", "-sk", path], 60)
        size = f"{int(du.stdout.split()[0]) / 1024:.0f} MB" if du and du.returncode == 0 and du.stdout else "?"
        dirty = len([l for l in git("-C", path, "status", "--porcelain").splitlines() if l.strip()])
        is_merged = bool(branch) and merged(branch, base)
        print(f"{slug}: worktree {path} ({size}) · branch {branch or 'detached'} · merged into {base}: "
              f"{'yes' if is_merged else 'not detected (a squash merge is not detected; check the PR)'}")
        if dirty:
            print(f"  {dirty} uncommitted file(s): `git worktree remove` refuses until they are committed or discarded")
        if under(os.getcwd(), pathlib.Path(path)):
            print("  you are inside this worktree: run the commands from the main checkout")
        print("  A maintainer removes it (the guard asks before Claude may):")
        print(f"    git worktree remove \"{path}\"")
        if branch:
            print(f"    git branch {'-d' if is_merged else '-D'} {branch}"
                  + ("" if is_merged else "   # only once its PR is merged or closed"))
    print("Shared services are not touched; stop them with wf-res.py down when no other work item needs them.")
    return 0


def cmd_preflight(cfg, root, args) -> int:
    avail, _ = memory_mb()
    need = cfg["resources"]["min_free_mem_mb"]
    if avail is None or avail >= need:
        return 0
    s = snapshot(cfg, root)
    running = [c["name"] for c in (s["containers"] or []) if c["state"] == "running"]
    print(f"wf-res: low memory: {avail} MB available, resources.min_free_mem_mb is {need}. "
          f"{s['claude_sessions']} Claude session(s) running"
          + (f"; project containers running: {', '.join(running)}" if running else "")
          + ". Close finished sessions and stop idle services (wf-res.py status) before heavy work.")
    return 1


COMMANDS = {"status": cmd_status, "banner": cmd_banner, "up": cmd_up, "down": cmd_down, "reap": cmd_reap,
            "retire": cmd_retire, "preflight": cmd_preflight}


def main(argv) -> int:
    if not argv or argv[0] not in (*COMMANDS, "touch"):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 3
    try:
        root = repo_root()
        if argv[0] == "touch":
            touch(root)
            return 0
        cfg = load(root)
    except ConfigError as e:
        if argv[0] == "banner":
            return 0
        print(f"wf-res: {e}", file=sys.stderr)
        return 3
    return COMMANDS[argv[0]](cfg, root, argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
