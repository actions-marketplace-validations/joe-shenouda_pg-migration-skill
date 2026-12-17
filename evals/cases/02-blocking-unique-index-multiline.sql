-- Multi-line statement: line-by-line scanners miss this.
CREATE UNIQUE INDEX idx_users_email_lower
    ON users (lower(email));
