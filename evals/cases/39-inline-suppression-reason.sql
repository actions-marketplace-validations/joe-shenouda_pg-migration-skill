-- pg-migration-skill: ignore-next-line PG001 reason: staging_import is recreated nightly and empty
CREATE INDEX idx_staging_import_id ON staging_import (id);
