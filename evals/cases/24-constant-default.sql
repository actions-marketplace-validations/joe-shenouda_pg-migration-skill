SET lock_timeout = '2s';
ALTER TABLE users ADD COLUMN signup_source TEXT DEFAULT 'organic';
