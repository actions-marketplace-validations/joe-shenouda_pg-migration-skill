import test from "node:test";
import assert from "node:assert/strict";
import {
  buildCatalogInspectionQuery,
  isAllowedCatalogQuery,
  validateLocalReadOnlyUrl,
} from "../src/catalog.ts";

test("validateLocalReadOnlyUrl permits localhost/127.0.0.1/::1 postgres URLs only", () => {
  assert.equal(
    validateLocalReadOnlyUrl("postgresql://dev:pass@localhost:5432/app").hostname,
    "localhost"
  );
  assert.equal(
    validateLocalReadOnlyUrl("postgres://127.0.0.1:5432/app").hostname,
    "127.0.0.1"
  );
  assert.equal(
    validateLocalReadOnlyUrl("postgresql://[::1]:5432/app").hostname,
    "[::1]"
  );

  assert.throws(
    () => validateLocalReadOnlyUrl("postgresql://prod.db.internal:5432/app"),
    /Refusing non-local host/
  );
  assert.throws(
    () => validateLocalReadOnlyUrl("mysql://localhost:3306/app"),
    /Unsupported scheme/
  );
  assert.throws(() => validateLocalReadOnlyUrl("not-a-url"), /not a valid URL/);
});

test("isAllowedCatalogQuery allows single-statement catalog SELECTs and blocks DML/DDL", () => {
  assert.equal(
    isAllowedCatalogQuery("SELECT relname, reltuples FROM pg_class WHERE relname = 'orders'"),
    true
  );
  assert.equal(
    isAllowedCatalogQuery("SELECT * FROM pg_class; DROP TABLE users;"),
    false
  );
  assert.equal(isAllowedCatalogQuery("DELETE FROM pg_class"), false);
  assert.equal(isAllowedCatalogQuery("SELECT * FROM users"), false);
  assert.equal(isAllowedCatalogQuery("UPDATE pg_class SET reltuples = 0"), false);
});

test("buildCatalogInspectionQuery validates identifiers and produces allowlisted SQL", () => {
  const sql = buildCatalogInspectionQuery("public", "orders");
  assert.equal(isAllowedCatalogQuery(sql), true);
  assert.match(sql, /pg_class/);
  assert.throws(() => buildCatalogInspectionQuery("public; DROP TABLE x", "orders"));
  assert.throws(() => buildCatalogInspectionQuery("public", "orders'--"));
});
