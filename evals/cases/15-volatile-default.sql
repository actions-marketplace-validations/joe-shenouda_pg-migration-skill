SET lock_timeout = '2s';
ALTER TABLE sessions ADD COLUMN token UUID DEFAULT gen_random_uuid();
