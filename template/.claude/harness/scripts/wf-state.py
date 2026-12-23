#!/usr/bin/env python3
"""Read/update .work/<slug>/state.json. Phase changes follow the workflow (workflow.enforce_transitions).

Usage: wf-state.py <slug> get [key]
       wf-state.py <slug> set key=value [key=value ...] [--force forced_by=<maintainer>]

A phase change is refused (exit 2) when it skips the workflow or its proof is missing:
  approved   20-spec.md says `Status: Approved` and approved_by=<maintainer> names someone in harness.json team
  passed     50-gate.md says `Verdict: PASS` (when gate.mode is enforce; advisory and off do not stop work)
  validated  validation=go or validation=go-with-risk in the same call, and evidence/ is not empty when
             validation.evidence_required
--force with forced_by=<maintainer> overrides a refusal; it is recorded in the state's history.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hconfig import ConfigError, is_team_member, load, team_members  # noqa: E402

# from-phase -> phases it may move to (staying in the same phase is always allowed)
TRANSITIONS = {
    "new": {"investigated"},
    "investigated": {"specified"},
    "specified": {"approved", "investigated"},
    "approved": {"building", "specified"},
    "building": {"built", "specified"},
    "built": {"reviewed", "building"},
    "reviewed": {"fixing", "passed", "specified"},  # specified: ESCALATE sends the work back to the spec
    "fixing": {"built", "reviewed", "specified"},
    "passed": {"validated", "validation-hold", "released", "fixing", "reviewed"},
    "validation-hold": {"fixing"},
    "validated": {"released", "fixing"},
    "released": set(),
}
LITE_SKIPS = {("new", "specified")}  # a lite work item may go straight to its short spec


def refusal(state: dict, new: dict, work: pathlib.Path, cfg: dict) -> str | None:
    cur, nxt = state.get("phase"), new.get("phase")
    if nxt is None or nxt == cur:
        return None
    if nxt not in TRANSITIONS:
        return f"unknown phase '{nxt}' (one of: {', '.join(TRANSITIONS)})"
    if cur in TRANSITIONS and nxt not in TRANSITIONS[cur] \
            and not ((cur, nxt) in LITE_SKIPS and state.get("track") == "lite"):
        allowed = ", ".join(sorted(TRANSITIONS[cur])) or "none"
        return f"phase {cur} -> {nxt} skips the workflow (from {cur}: {allowed})"
    if nxt == "approved":
        spec = work / "20-spec.md"
        if not spec.exists() or not re.search(r"^Status:\s*Approved\b", spec.read_text(), re.M):
            return "approved needs `Status: Approved` in 20-spec.md, set on a maintainer's explicit approval"
        who = str(new.get("approved_by", "")).strip()
        if not who:
            return "approved needs approved_by=<maintainer>"
        if team_members(cfg) and not is_team_member(cfg, who):
            return f"approved_by '{who}' is not a maintainer (team in harness.json)"
    if nxt == "passed" and cfg.get("gate", {}).get("mode", "enforce") == "enforce":
        gate = work / "50-gate.md"
        if not gate.exists() or not re.search(r"^\*\*Verdict: PASS\*\*", gate.read_text(), re.M):
            return "passed needs a PASS verdict in 50-gate.md (run gate.py)"
    if nxt == "validated" and new.get("validation") not in ("go", "go-with-risk"):
        return "validated needs validation=go or validation=go-with-risk in the same call"
    if nxt == "validated" and cfg.get("validation", {}).get("evidence_required"):
        ev = work / "evidence"
        if not ev.is_dir() or not any(f.is_file() for f in ev.rglob("*")):
            return "validated needs captured evidence in evidence/ (validation.evidence_required)"
    return None


def main() -> int:
    argv = [a for a in sys.argv[1:] if a != "--force"]
    force = "--force" in sys.argv[1:]
    if len(argv) < 2 or argv[1] not in ("get", "set"):
        print(__doc__, file=sys.stderr); return 3
    slug, op, rest = argv[0], argv[1], argv[2:]
    root = pathlib.Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    try:
        cfg = load(root)
    except ConfigError as e:
        print(f"wf-state: {e}", file=sys.stderr); return 3
    work = root / cfg.get("work_dir", ".work") / slug
    p = work / "state.json"
    state = json.loads(p.read_text()) if p.exists() else {"slug": slug}
    if op == "get":
        print(json.dumps(state.get(rest[0]) if rest else state, indent=2)); return 0
    new: dict = {}
    for kv in rest:
        k, _, v = kv.partition("=")
        try: new[k] = json.loads(v)
        except json.JSONDecodeError: new[k] = v
    if cfg.get("workflow", {}).get("enforce_transitions", True):
        why = refusal(state, new, work, cfg)
        if why and not force:
            print(f"wf-state: refused: {why}", file=sys.stderr); return 2
        if why:
            by = str(new.pop("forced_by", "")).strip()
            if not by or (team_members(cfg) and not is_team_member(cfg, by)):
                print("wf-state: --force needs forced_by=<maintainer in harness.json team>", file=sys.stderr); return 2
            new.setdefault("history", state.get("history", []))
            new["history"] = list(new["history"]) + [{"forced": why, "by": by, "date": dt.date.today().isoformat()}]
    new.pop("forced_by", None)
    if "phase" in new and new["phase"] != state.get("phase"):
        hist = list(new.get("history", state.get("history", [])))
        hist.append({"from": state.get("phase"), "to": new["phase"],
                     "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
        new["history"] = hist
    state.update(new)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2) + "\n")
    return 0


sys.exit(main())
