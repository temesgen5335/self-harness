#!/usr/bin/env python3
"""Report the lesson table (lessons.file, default .claude/harness/LESSONS.md): rules and what enforces them.

Usage: wf-lessons.py [--json]
Exit codes: 0 every rule has an existing enforcer, 1 some rule is prose-only or names a missing file, 3 config error.
A row is enforced when `Enforced by` names a file that exists (`path` or `path:line`); `prose`, empty or a
missing file is not. Nothing listed is executed: enforcers run through the project's own checks.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hconfig import ConfigError, load  # noqa: E402


def rows(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))] \
            if line.lstrip().startswith("|") else []
        if len(cells) < 4 or cells[0] in ("ID", "") or set(cells[0]) <= set("-: "):
            continue
        out.append({"id": cells[0], "rule": cells[1], "enforced_by": cells[2].strip("`"), "proof": cells[3]})
    return out


def report(root: pathlib.Path, cfg: dict) -> dict:
    path = root / cfg.get("lessons", {}).get("file", ".claude/harness/LESSONS.md")
    items = rows(path.read_text()) if path.exists() else []
    unenforced, missing, unproven = [], [], []
    for r in items:
        ref = re.split(r"::|[:#]\d|\s", r["enforced_by"].strip(), maxsplit=1)[0].strip("`")
        target = (root / ref).resolve()
        if not ref or ref.lower() in ("prose", "none", "-", "n/a"):
            unenforced.append(r["id"])
        elif root.resolve() not in (target, *target.parents) or not target.exists():
            missing.append(f"{r['id']} ({ref})")
        elif not r["proof"] or r["proof"] in ("-", "n/a"):
            unproven.append(r["id"])
    return {"file": str(path.relative_to(root)) if root in (path, *path.parents) else str(path), "rules": len(items), "unenforced": unenforced,
            "missing_enforcer": missing, "unproven": unproven}


def main() -> int:
    try:
        root = pathlib.Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
        cfg = load(root)
    except (ConfigError, subprocess.CalledProcessError) as e:
        print(f"wf-lessons: {e}", file=sys.stderr)
        return 3
    rep = report(root, cfg)
    if "--json" in sys.argv[1:]:
        print(json.dumps(rep, indent=2))
    else:
        print(f"{rep['rules']} lesson(s) in {rep['file']}")
        for k, label in (("unenforced", "prose only (nothing fails)"), ("missing_enforcer", "enforcer file missing"),
                         ("unproven", "enforced, no proof it fails on the mistake")):
            if rep[k]:
                print(f"  {label}: {', '.join(rep[k])}")
    return 1 if rep["unenforced"] or rep["missing_enforcer"] else 0


if __name__ == "__main__":
    sys.exit(main())
