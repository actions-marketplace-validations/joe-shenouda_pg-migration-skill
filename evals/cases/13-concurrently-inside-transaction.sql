BEGIN;
SET LOCAL lock_timeout = '2s';
CREATE INDEX CONCURRENTLY idx_orders_created_at ON orders (created_at);
COMMIT;
