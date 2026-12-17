SET lock_timeout = '2s';
ALTER TABLE users ADD CONSTRAINT users_email_nn NOT NULL email;
