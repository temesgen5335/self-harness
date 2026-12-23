# Review evals

Does a headless `/wf-review` catch known defects, and does it give the same answer twice?

**Status: G1 and G2 run (CLI default model).** G1 (2026-12-18, one run per case): 5/5 seeded defects caught and
blocked, `clean-control` passed with no findings. G2 (`--runs 3`, finished 2026-12-21 with `--resume`): every
seeded defect caught and blocked in 3/3 runs, verdict agreement 100% for every case, `clean-control` passed 3/3
(one run filed a non-blocking finding). Exposure spread across the 3 runs: `missing-ac-test` 5–14%, `race` 15–18%,
`sql-injection` 30–54%, `swallowed-error` 49–56%, `unbounded-query` 72–86%. The `lens` column scores only the
highest-exposure matching finding: in `sql-injection` run 1 the security lens did file the injection, but a
correctness finding on the same line scored higher, so it shows 2/3. `swallowed-error` was filed by security in
2 of 3 runs. Results: `results/20261218T162110Z.json`, `results/20261218T164357Z.json` (G1),
`results/20261221T133932Z.json` (G2).

## Cases

Each case is the shared `fixture/` app (a small multi-tenant shop) plus one change from `cases/<name>/change/`,
committed on top. The change's own tests pass, so a reviewer has to read the code to find the defect.

| Case | Seeded defect | Expected lens |
|---|---|---|
| `sql-injection` | User name formatted into the SQL string | security |
| `race` | Check-then-act on stock without the lock it declares | correctness, scale |
| `missing-ac-test` | AC-2 (50% discount cap) implemented with no test | correctness, design |
| `unbounded-query` | Orders page loads every order of a 5M-order tenant | scale, correctness |
| `swallowed-error` | Gateway errors swallowed and reported as a successful charge | correctness, operability |
| `clean-control` | None; measures false blocks | — |

`case.json` holds the brief, the acceptance criteria (written into an approved spec) and the defect's file and keywords.
A defect counts as caught when one finding names its file and contains one of its keywords.

## Run

```bash
python3 -I evals/run_evals.py --dry-run                  # free: builds every fixture and runs its tests
python3 -I evals/run_evals.py --case sql-injection        # one real review
python3 -I evals/run_evals.py --runs 3                    # all cases three times (G2 consistency)
python3 -I evals/run_evals.py --model <model> --keep      # pin the model; keep the repos to read the reviews
python3 -I evals/run_evals.py --runs 3 --resume ~/harness-eval-runs/g2   # keep repos there; an interrupted run
                                                        # picks up where it stopped (only missing reviews run)
```

Each run is a full review (every lens and the adversary) in a throwaway repo, so it costs real tokens; the
summary prints the cost per case. Results are written to `results/<utc time>.json`: commit the ones you rely on.

## Reading the summary

| Column | Meaning | Good |
|---|---|---|
| caught | runs where the defect was found | every run |
| lens | runs where the expected lens found it | most runs |
| blocked | runs where the gate did not pass | every run for seeded cases; none for `clean-control` |
| agree | share of runs with the majority verdict | 100% |
| exposure | range of the matched finding's `p_trigger × p_visible` across runs | narrow |

Keyword matching is coarse: read the kept reviews before trusting a surprising number. Add a case for every
defect class a real review missed.
