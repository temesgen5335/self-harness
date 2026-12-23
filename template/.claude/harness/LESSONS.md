# Lessons: each correction and what enforces it

Project data: install updates never overwrite this file. Add rows with `/wf-correct`.
`Enforced by` names the file that makes the mistake fail (type, lint, test, script, hook), optionally `path:line`;
`prose` means nothing fails yet. `Proof` is how the check was shown to fail on the real mistake (commit, command).
`wf-lessons.py` reads this table; the gate and the session banner report rows without an enforcer.

| ID | Mistake it prevents | Enforced by | Proof |
|---|---|---|---|
