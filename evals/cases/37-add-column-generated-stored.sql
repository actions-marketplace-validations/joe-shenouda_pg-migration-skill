SET lock_timeout = '2s';
ALTER TABLE events ADD COLUMN doubled INTEGER GENERATED ALWAYS AS (id * 2) STORED;
