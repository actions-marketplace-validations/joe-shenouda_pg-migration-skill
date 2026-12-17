# Zero-downtime patterns (expand and contract)

Use these playbooks when the analyzer reports PG002, PG003, PG007, or PG008. The common idea: every database change must be compatible with the previous and next application release.

## 1. Concurrent index build

```sql
SET lock_timeout = '2s';
SET statement_timeout = '0';

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_customer_id
  ON orders (customer_id);
```

- Run outside a transaction block.
- If the build fails, inspect `pg_index.indisvalid`. Drop an invalid index with `DROP INDEX CONCURRENTLY` and retry. Do not leave INVALID indexes in place.
- `CREATE UNIQUE INDEX CONCURRENTLY` can fail if duplicate values exist; clean duplicates first.

## 2. CHECK and FOREIGN KEY constraints

```sql
-- Migration 1: brief lock, no scan of existing rows
SET lock_timeout = '2s';
ALTER TABLE orders
  ADD CONSTRAINT orders_total_positive CHECK (total_cents > 0) NOT VALID;

-- Migration 2: scans under SHARE UPDATE EXCLUSIVE, does not block writes
SET lock_timeout = '2s';
ALTER TABLE orders VALIDATE CONSTRAINT orders_total_positive;
```

For a foreign key, verify that the referenced side has a suitable unique index before validating.

## 3. UNIQUE and PRIMARY KEY constraints

```sql
-- Migration 1: build the index without blocking writes (outside a transaction)
CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS uq_users_email_lower
  ON users (lower(email));

-- Migration 2: attach the already-built index; brief ACCESS EXCLUSIVE lock
SET lock_timeout = '2s';
ALTER TABLE users
  ADD CONSTRAINT uq_users_email_lower UNIQUE USING INDEX uq_users_email_lower;
```

If migration 1 leaves an INVALID index, drop it concurrently and retry before migration 2.

## 4. Column type change: expand, migrate, contract

Example: change `events.id` from `INTEGER` to `BIGINT` or a text column to a richer type.

1. **Expand**
   - Add a new nullable column with the target type.
   - Start dual-writing both columns in application code.
2. **Migrate data**
   - Backfill in small batches ordered by primary key or `ctid`, committing each batch. Throttle or pause if replication lag grows.
   - Add a trigger only if dual-writes cannot cover older writers; remove it after rollout.
   - Add a CHECK constraint `NOT VALID` that verifies old and new values agree, then `VALIDATE CONSTRAINT`. Stop when the validation passes and no mismatches remain.
3. **Switch reads**
   - Deploy code that reads the new column.
   - Keep dual-writing during the observation window.
4. **Contract** (separate later migration)
   - Stop writing the old column and ship that release.
   - Drop the old column with a short `lock_timeout`, then clean up triggers and constraints.

Rollback plan: before the contract step, the old column still holds the data, so reverting the application release is safe. After contract, rollback requires restoring the old column from a backup or a second expand-and-migrate.

## 5. Volatile default on a new column

Avoid this in-place rewrite:

```sql
-- BAD: rewrites every existing row
ALTER TABLE sessions ADD COLUMN token UUID DEFAULT gen_random_uuid();
```

Use separate steps:

```sql
-- 1. Expand: metadata-only
SET lock_timeout = '2s';
ALTER TABLE sessions ADD COLUMN token UUID;

-- 2. Deploy code that writes tokens for new rows.

-- 3. Backfill existing rows in batches (application job or script), not in one transaction.

-- 4. Once backfilled, set the default and NOT NULL in a later migration.
SET lock_timeout = '2s';
ALTER TABLE sessions ALTER COLUMN token SET DEFAULT gen_random_uuid();
ALTER TABLE sessions ALTER COLUMN token SET NOT NULL;
```

For `SET NOT NULL`, validate a `CHECK (token IS NOT NULL)` constraint first on PostgreSQL 12+; the planner can use that proof to skip the scan, then drop the temporary CHECK constraint.

## 6. Dropping or renaming a column

1. Ship a release that stops reading and writing the column.
2. Wait at least one full deployment and rollback window.
3. Drop (or rename) the column in a later migration with a short `lock_timeout`.

For a rename, prefer expand-and-contract: add the new column, dual-write, backfill, switch reads, then remove the old column. A direct `RENAME COLUMN` breaks every running instance of the previous release.

## 7. Batching backfills

- Select a bounded batch, for example 1,000 to 10,000 rows, ordered by primary key.
- Update only rows that still need it and commit each batch.
- Sleep briefly between batches and monitor replication lag, lock waits, and transaction duration.
- Make the job resumable; store the last processed key or query by a deterministic predicate.
- Never run a single unbounded `UPDATE` over a large table during peak traffic.

## 8. Rollback verification

For migrations with a real down script, verify idempotency on an ephemeral local database with the user's approval:

```bash
bash scripts/verify_rollback.sh path/to/up.sql path/to/down.sql
```

The script refuses non-local hosts, creates a uniquely named local database, runs up, down, and up again, and drops the database on exit. It requires `psql`.
