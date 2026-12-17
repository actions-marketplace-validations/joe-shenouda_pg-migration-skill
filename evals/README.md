# Evals

This folder contains the deterministic benchmark suite for `pg-migration-skill`. Everything is local, offline, and reproducible in about a second.

## Run It

```bash
python3 evals/run_evals.py
```

Optional machine-readable output:

```bash
python3 evals/run_evals.py --json
```

The runner exits non-zero if any fixture's actual rule IDs or exit code disagree with `evals/expected.json`. It invokes the real CLI for every fixture, so exit codes, JSON parsing, and output shape are tested too.

## Current Results

Environment: Python 3.15.2 locally; CI runs Python 3.12. Fixtures: 25 (13 with CRITICAL findings, 5 with HIGH-only rollout findings, 7 clean).

```text
Fixtures: 25 | analyzer mismatches: 0
Verdicts correct (CRITICAL vs non-CRITICAL): analyzer 25/25 | baseline 19/25
Expected rule detections recalled: analyzer 22/22 | baseline 14/22
Clean fixtures with zero findings: analyzer 7/7 | baseline 7/7
Unexpected extra findings: analyzer 0 | baseline 0
RESULT: PASS
```

## What the Baseline Is

The "naive single-line regex baseline" is a deterministic five-rule scanner defined in `evals/run_evals.py`. It mirrors the prototype style the skill replaces: each line is matched independently for PG001 through PG005, with no statement splitting, no multi-line constraint handling, no transaction tracking, and no PG006 through PG008 checks. It is not an LLM benchmark. Its purpose is to make the value of statement-aware checks measurable and auditable without network calls.

## Fixture Coverage

| Rule | Meaning | Unsafe fixture(s) | Clean counterpart |
| --- | --- | --- | --- |
| PG001 | Blocking CREATE INDEX | 01, 02, 03, 18 | 19, 20 |
| PG002 | Immediate constraint validation | 04, 05, 06, 07, 18 | 21, 22 |
| PG003 | Column type change | 08, 09, 18 | none (always needs expand-and-contract) |
| PG004 | Blocking DROP INDEX | 10, 11 | 25 |
| PG005 | ALTER TABLE without lock_timeout | 12, 18 | 21, 22, 23, 24 |
| PG006 | CONCURRENTLY inside a transaction | 13, 14 | 20, 25 |
| PG007 | Volatile default on ADD COLUMN | 15 | 24 |
| PG008 | Breaking DROP COLUMN / RENAME | 16, 17 | none (requires a later contract migration) |

Fixture 18 intentionally triggers PG001, PG002, PG003, and PG005 twice. Fixture 09 uses `SET DATA TYPE`; fixture 06 mixes one `NOT VALID` constraint with one unsafe constraint on separate lines. Fixture 19 includes hazards only inside comments; fixture 24 checks that a string literal default is not misclassified as volatile.

## Adding Fixtures

1. Add `evals/cases/NN-short-name.sql`.
2. Add an entry to `evals/expected.json`:

```json
{
  "26-example.sql": {
    "critical": false,
    "rules": ["PG004"]
  }
}
```

3. Run `python3 evals/run_evals.py` and update the benchmark numbers in this file and in the top-level README if they changed.

## What Is Not in the Offline Eval

The rollback verifier (`skills/pg-migration-skill/scripts/verify_rollback.sh`) needs `psql` and a local PostgreSQL server. It is intentionally excluded from the offline eval and from the numbers above. Its syntax can be checked with `bash -n`; full execution requires a local database.
