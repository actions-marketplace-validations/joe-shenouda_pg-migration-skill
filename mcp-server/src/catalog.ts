/**
 * Strict local-only read-only catalog inspection guards for opt-in
 * PG_SAFE_MIGRATE_READONLY_URL support. Zero external dependencies.
 */

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "::1", "[::1]"]);
const IDENT_RE = /^[A-Za-z_][A-Za-z0-9_$]{0,62}$/;
const FORBIDDEN_SQL_RE =
  /\b(?:INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|COPY|EXECUTE|CALL|DO|VACUUM|REINDEX|CLUSTER|LOCK|SET\s+ROLE)\b/i;
const ALLOWED_CATALOG_RE =
  /\b(?:pg_class|pg_stat_user_tables|pg_index|pg_indexes|pg_attribute|pg_constraint|pg_namespace|information_schema\.\w+)\b/i;

export function validateLocalReadOnlyUrl(rawUrl: string): URL {
  const trimmed = (rawUrl || "").trim();
  if (!trimmed) {
    throw new Error("PG_SAFE_MIGRATE_READONLY_URL is empty");
  }
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    throw new Error("PG_SAFE_MIGRATE_READONLY_URL is not a valid URL");
  }
  if (parsed.protocol !== "postgres:" && parsed.protocol !== "postgresql:") {
    throw new Error(
      `Unsupported scheme '${parsed.protocol}': only postgres:// or postgresql:// is allowed`
    );
  }
  const host = parsed.hostname.toLowerCase();
  if (!LOCAL_HOSTS.has(host)) {
    throw new Error(
      `Refusing non-local host '${host}': PG_SAFE_MIGRATE_READONLY_URL only permits localhost, 127.0.0.1, or ::1`
    );
  }
  return parsed;
}

export function isAllowedCatalogQuery(sql: string): boolean {
  const trimmed = (sql || "").trim();
  if (!trimmed) return false;
  // Disallow multi-statement queries (allow optional single trailing semicolon)
  const withoutTrailing = trimmed.endsWith(";") ? trimmed.slice(0, -1).trim() : trimmed;
  if (withoutTrailing.includes(";")) return false;
  if (!/^SELECT\b/i.test(withoutTrailing)) return false;
  if (FORBIDDEN_SQL_RE.test(withoutTrailing)) return false;
  return ALLOWED_CATALOG_RE.test(withoutTrailing);
}

export function buildCatalogInspectionQuery(schema: string, table: string): string {
  if (!IDENT_RE.test(schema)) {
    throw new Error(`Invalid schema identifier: ${schema}`);
  }
  if (!IDENT_RE.test(table)) {
    throw new Error(`Invalid table identifier: ${table}`);
  }
  const query =
    `SELECT json_build_object(` +
    `'schema', n.nspname, ` +
    `'table', c.relname, ` +
    `'estimated_rows', GREATEST(c.reltuples::bigint, 0), ` +
    `'total_bytes', pg_total_relation_size(c.oid), ` +
    `'index_count', (SELECT count(*) FROM pg_index i WHERE i.indrelid = c.oid)` +
    `) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace ` +
    `WHERE n.nspname = '${schema}' AND c.relname = '${table}' AND c.relkind IN ('r','p')`;
  if (!isAllowedCatalogQuery(query)) {
    throw new Error("Constructed catalog query failed allowlist verification");
  }
  return query;
}
