SET lock_timeout = '2s';
ALTER TABLE customers
  ALTER COLUMN display_name SET DATA TYPE TEXT;
