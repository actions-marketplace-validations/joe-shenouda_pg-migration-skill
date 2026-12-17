---
name: pg-migration-skill
description: Audit, rewrite, and verify PostgreSQL schema migrations for zero-downtime safety. Use when asked to create, review, refactor, or validate SQL, Prisma, Drizzle, Alembic, or Rails migrations, or when modifying production database tables, indexes, constraints, or columns.
---

# PostgreSQL Zero-Downtime Migration Workflow

Follow this exact 4-step procedure whenever creating or reviewing a PostgreSQL migration. Never skip the deterministic script audit.

## Step 1: Run Deterministic Lock Hazard Analysis

Do not rely on visual inspection alone. From this skill's directory, run the bundled analyzer on every target migration file:
If the target `.sql` file path is not specified, first run `python3 scripts/find_migrations.py --root <project-root>` to locate generated Prisma or Drizzle SQL migrations, then pass each discovered `.sql` file to `scripts/analyze_migration.py`.

```bash
python3 scripts/analyze_migration.py <path/to/migration.sql> --format json
```

Target range: PostgreSQL 14 through 18. On Windows, use `python` if `python3` is not on PATH. The analyzer reads `.sql` files only. For Prisma, Drizzle, Alembic, or Rails migrations, first render or export the generated SQL to a temporary `.sql` file, then analyze that file; never claim non-SQL source files were parsed. The analyzer is read-only, uses only the Python standard library, and never connects to a database.

Inspect the returned JSON. Every finding includes `rule_id`, `severity` (`CRITICAL`, `HIGH`, or `WARN`), `lock_level`, `line`, `statement`, and `remediation`. Exit code `1` means at least one CRITICAL finding is present; exit code `2` means a usage or file error.

| Rule | Severity | Catches |
| --- | --- | --- |
| PG001 | CRITICAL | `CREATE INDEX` without `CONCURRENTLY` (blocks writes) |
| PG002 | CRITICAL | `ADD CONSTRAINT` CHECK/FK without `NOT VALID`, or UNIQUE/PK/EXCLUDE without `USING INDEX` |
| PG003 | CRITICAL | `ALTER COLUMN ... TYPE` (ACCESS EXCLUSIVE; review heap rewrite and index rebuild risk) |
| PG004 | HIGH | `DROP INDEX` without `CONCURRENTLY` |
| PG005 | HIGH | `ALTER TABLE` without an active `lock_timeout` |
| PG006 | CRITICAL | `CREATE/DROP INDEX CONCURRENTLY` inside an explicit transaction block |
| PG007 | CRITICAL | Volatile `DEFAULT` on `ADD COLUMN` (forces a full table rewrite) |
| PG008 | HIGH | `DROP COLUMN` or `RENAME` (breaking for running app versions) |

## Step 2: Consult Targeted Reference Rules (Only If Triggered)

Keep context lean. Load reference files only when relevant to the findings:

- If any finding reports an ACCESS EXCLUSIVE, SHARE, SHARE ROW EXCLUSIVE, or lock-timeout hazard, read `references/lock-matrix.md`.
- If the migration drops or renames columns, changes column data types, adds volatile defaults, adds or tightens NOT NULL constraints, or backfills data, read `references/zero-downtime-patterns.md` and switch to an expand-and-contract, multi-deployment plan.

## Step 3: Rewrite Unsafe Statements

Apply these mandatory safety transformations before finalizing any migration:

- **Timeouts:** Prepend DDL migrations with fail-fast timeouts so blocked statements cannot pile up behind an ACCESS EXCLUSIVE wait queue:

```sql
SET lock_timeout = '2s';
SET statement_timeout = '5s';
```

  Tune the values for the step; validation and backfill should run separately with their own budgets.

- **Indexes:** Replace blocking `CREATE INDEX` and `DROP INDEX` with `CREATE INDEX CONCURRENTLY` and `DROP INDEX CONCURRENTLY`. Ensure the migration runner executes each concurrent statement outside a `BEGIN ... COMMIT` transaction block. A failed concurrent build can leave an `INVALID` index; check `pg_index.indisvalid`, drop it concurrently, and retry.
- **CHECK and FOREIGN KEY constraints:** Add with `NOT VALID`, then validate in a separate statement: `ALTER TABLE ... VALIDATE CONSTRAINT ...`. Validation takes a lighter lock but still scans the table, so run it outside peak traffic (`CHECK ... NOT VALID` briefly takes ACCESS EXCLUSIVE; `FOREIGN KEY ... NOT VALID` takes SHARE ROW EXCLUSIVE, which still blocks writes).
- **NOT NULL constraints:** On PostgreSQL 18+, add `NOT NULL` as a table constraint with `NOT VALID`, then validate it separately. On PostgreSQL 14 through 17, add a `CHECK (column IS NOT NULL)` constraint `NOT VALID`, validate it, run `SET NOT NULL` (which can use the valid CHECK to skip the scan), then drop the temporary CHECK.
- **UNIQUE and PRIMARY KEY constraints:** Build the index first with `CREATE UNIQUE INDEX CONCURRENTLY`, then attach it with `ALTER TABLE ... ADD CONSTRAINT ... UNIQUE USING INDEX ...` (or `PRIMARY KEY USING INDEX`). `NOT VALID` is not supported for these constraint types.
- **Volatile defaults:** Constant and other non-volatile defaults are metadata-only on PostgreSQL 11+, so they do not trigger this rule. Never set a volatile default such as `gen_random_uuid()`, `random()`, `clock_timestamp()`, or `nextval()` on `ADD COLUMN` in place. Add the column nullable, backfill in small batches, then set the default and `NOT NULL` in later steps.
- **Column type changes:** Review the cast before deploying. Binary-coercible widenings such as `varchar(50)` to `varchar(100)` or `text` may avoid a heap rewrite, but still take ACCESS EXCLUSIVE and may rebuild indexes. For true rewrites such as `integer` to `bigint`, add a new column, dual-write in application code, backfill in batches, switch reads, then drop the old column in a later release.
- **Drops and renames:** Use expand-and-contract. Stop reading and writing the old column and ship that release before dropping or renaming it in a later migration.

## Step 4: Verify and Output the Report

Re-run the analyzer on every rewritten migration and confirm zero CRITICAL findings remain. If a local PostgreSQL URL or Docker is available, and the user approves running tests, verify idempotency on an ephemeral local database:

```bash
bash scripts/verify_rollback.sh <path/to/up.sql> <path/to/down.sql>
```

The script creates and drops a temporary local database, refuses non-local hosts, and runs up, down, then up again. Do not point it at production or shared infrastructure.

Present the final summary using the structure in `assets/migration-report-template.md`. Clearly separate **Blocked (CRITICAL)**, **Requires Multi-Phase Rollout**, and **Safe to Deploy Now**, and include the analyzer's exact rule IDs and line numbers.

## Hard Boundaries

- Never execute DDL, DML, or `EXPLAIN ANALYZE` against a production database URL.
- Never recommend disabling foreign key checks, triggers, or constraint validation globally.
- Never claim a migration is safe after only reading it; the deterministic script must pass with zero CRITICAL findings.
- If the analyzer cannot inspect syntax, for example dynamic SQL inside `DO` blocks, function bodies, or non-PostgreSQL dialects, say so explicitly and do not claim those sections are verified.
- Static analysis narrows risk; it does not replace staged testing against a production-like dataset.
