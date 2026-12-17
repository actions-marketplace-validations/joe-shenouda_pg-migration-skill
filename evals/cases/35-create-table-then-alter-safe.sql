CREATE TABLE audit_events (
  id BIGINT PRIMARY KEY,
  payload JSONB,
  created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX idx_audit_events_created_at ON audit_events (created_at);
ALTER TABLE audit_events ADD COLUMN actor_id BIGINT NOT NULL;
