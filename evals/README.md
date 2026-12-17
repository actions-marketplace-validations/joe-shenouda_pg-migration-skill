# Evals

This folder contains the deterministic benchmark suite and unit tests for `pg-migration-skill`. Everything is local, offline, and reproducible in about a second.

## Run It

```bash
python3 evals/run_evals.py

# Machine-readable output
python3 evals/run_evals.py --json

# Unit and CLI tests (analyzer, rewriter, runner planning, finder)
python3 -m unittest discover -s evals -p "test_*.py" -v
```

The fixture runner exits non-zero if any fixture's actual rule IDs or exit code disagree with `evals/expected.json`. It invokes the real CLI for every fixture, so exit codes, JSON parsing, and output shape are tested too.

## Current Results

Fixtures: **40** (18 with CRITICAL findings, 12 with HIGH-only rollout findings, 10 clean). Unit tests: **24**.

```text
Fixtures: 40 | analyzer mismatches: 0
Verdicts correct (CRITICAL vs non-CRITICAL): analyzer 40/40 | baseline 28/40
Expected rule detections recalled: analyzer 34/34 | baseline 15/34
Clean fixtures with zero findings: analyzer 10/10 | baseline 8/10
Unexpected extra findings: analyzer 0 | baseline 3
RESULT: PASS
```

## What the Baseline Is

The "naive single-line regex baseline" is a deterministic five-rule scanner defined in `evals/run_evals.py`. It mirrors the prototype style the skill replaces: each line is matched independently for PG001 through PG005, with no statement splitting, no multi-line constraint handling, no transaction tracking, no context exemptions, no inline suppression handling, and no PG006 through PG015 checks. It is not an LLM benchmark. Its purpose is to make the value of statement-aware, context-aware checks measurable without network calls.

## Fixture Coverage

| Rule | Meaning | Unsafe / trigger fixtures | Clean or proof counterpart |
| --- | --- | --- | --- |
| PG001 | Blocking CREATE INDEX | 01, 02, 03, 18 | 19, 20, 35, 39 |
| PG002 | Immediate constraint validation | 04, 05, 06, 07, 18, 38 | 21, 22, 31 |
| PG003 | Column type change | 08, 09, 18 | none (always needs rewrite review) |
| PG004 | Blocking DROP INDEX | 10, 11 | 25 |
| PG005 | ALTER TABLE without lock_timeout | 12, 18 | 21-24, 31 |
| PG006 | CONCURRENTLY inside a transaction | 13, 14 | 20, 25 |
| PG007 | Table-rewriting ADD COLUMN (volatile default, SERIAL, stored generated) | 15, 36, 37 | 24, 35 |
| PG008 | Breaking DROP COLUMN / RENAME | 16, 17 | 35 (fresh table) |
| PG009 | Destructive DROP TABLE | 26 | none |
| PG010 | Blocking TRUNCATE | 27 | none |
| PG011 | Full-table UPDATE / DELETE without WHERE | 28, 40 | none |
| PG012 | ADD COLUMN NOT NULL without DEFAULT | 29 | 35 (fresh table) |
| PG013 | SET NOT NULL without validated CHECK proof | 30 | 31 (validated CHECK proof) |
| PG014 | Blocking REINDEX | 32 | none |
| PG015 | VACUUM FULL / CLUSTER | 33, 34 | none |

Fixture 18 intentionally triggers PG001, PG002, PG003, and PG005 twice. Fixture 31 proves the validated-CHECK pattern for PG013. Fixture 35 checks same-migration fresh-table exemptions. Fixture 39 checks inline suppression with a required reason. Fixture 06 mixes a `NOT VALID` constraint with an unsafe constraint on separate lines.

## Adding Fixtures or Rules

1. Add `evals/cases/NN-short-name.sql`.
2. Add an entry to `evals/expected.json`:

```json
{
  "41-example.sql": {
    "critical": false,
    "rules": ["PG004"]
  }
}
```

3. If needed, add a unit test in `evals/test_*.py`.
4. Run `python3 evals/run_evals.py` and `python3 -m unittest discover -s evals -p "test_*.py"`, then update the benchmark numbers in this file and the top-level README if they changed.

## What Is Not in the Offline Eval

The rollback verifier (`verify_rollback.sh`) and migration runner (`migrate.py`) need `psql` and a PostgreSQL server, so they are intentionally excluded from the offline fixture eval and from the numbers above. Their pure planning, drift, transaction-policy, host-guard, and script-building logic is covered by `evals/test_migrate.py`, and both are exercised against a live PostgreSQL 17 service in the CI `postgres-integration` job.
