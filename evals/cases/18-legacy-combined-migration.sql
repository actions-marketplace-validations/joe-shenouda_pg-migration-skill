-- A realistic legacy migration with several independent hazards.
BEGIN;
ALTER TABLE accounts ADD CONSTRAINT accounts_balance_nonneg CHECK (balance_cents >= 0);
CREATE INDEX idx_accounts_owner ON accounts (owner_id);
ALTER TABLE invoices ALTER COLUMN amount TYPE BIGINT;
COMMIT;
