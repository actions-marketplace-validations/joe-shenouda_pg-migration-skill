-- We used to run: CREATE INDEX idx_users_email ON users (email);
-- and: ALTER TABLE users DROP COLUMN legacy;
SET lock_timeout = '2s';
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_users_email ON users (email);
