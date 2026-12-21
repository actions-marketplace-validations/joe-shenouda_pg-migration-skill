import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SERVER = process.env.MCP_SERVER_ENTRY
  ? path.resolve(process.env.MCP_SERVER_ENTRY)
  : path.resolve(HERE, "..", "dist", "index.js");
const FIXTURES = path.resolve(HERE, "..", "..", "evals", "cases");

class Client {
  constructor() {
    this.proc = spawn(process.execPath, [SERVER], { stdio: ["pipe", "pipe", "pipe"] });
    this.buffer = "";
    this.messages = [];
    this.waiters = new Map();
    this.stderr = "";
    this.proc.stdout.setEncoding("utf8");
    this.proc.stderr.setEncoding("utf8");
    this.proc.stderr.on("data", (chunk) => { this.stderr += chunk; });
    this.proc.stdout.on("data", (chunk) => {
      this.buffer += chunk;
      let newline;
      while ((newline = this.buffer.indexOf("\n")) !== -1) {
        const line = this.buffer.slice(0, newline).trim();
        this.buffer = this.buffer.slice(newline + 1);
        if (!line) continue;
        const message = JSON.parse(line);
        this.messages.push(message);
        const waiter = this.waiters.get(message.id);
        if (waiter) {
          this.waiters.delete(message.id);
          waiter(message);
        }
      }
    });
  }

  send(message) {
    this.proc.stdin.write(JSON.stringify(message) + "\n");
  }

  request(id, method, params) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.waiters.delete(id);
        reject(new Error(`Timed out waiting for ${method}. stderr: ${this.stderr}`));
      }, 20000);
      this.waiters.set(id, (message) => {
        clearTimeout(timer);
        resolve(message);
      });
      this.send({ jsonrpc: "2.0", id, method, ...(params === undefined ? {} : { params }) });
    });
  }

  close() {
    this.proc.stdin.end();
    this.proc.kill();
  }
}

test("MCP server exposes six local analysis tools with disclosed subprocess execution", async () => {
  for (const name of ["analyze_migration.py", "rewrite_migration.py", "migrate.py", "find_migrations.py"]) {
    assert.ok(
      fs.existsSync(path.join(path.dirname(SERVER), name)),
      `bundled ${name} exists next to the server entry`
    );
  }
  const client = new Client();
  try {
    const init = await client.request(1, "initialize", {
      protocolVersion: "2025-06-18",
      capabilities: {},
      clientInfo: { name: "pg-migration-skill-smoke", version: "0.3.0" },
    });
    assert.ok(!init.error, JSON.stringify(init.error));
    assert.equal(init.result.serverInfo.name, "pg-migration-skill");
    assert.equal(init.result.serverInfo.version, "0.3.0");
    client.send({ jsonrpc: "2.0", method: "notifications/initialized" });

    const list = await client.request(2, "tools/list", {});
    const names = list.result.tools.map((item) => item.name).sort();
    assert.deepEqual(names, [
      "audit_migration_sql",
      "find_migration_files",
      "lint_migration_sql",
      "list_migration_rules",
      "rewrite_migration_sql",
      "scan_migrations_directory",
    ]);
    for (const tool of list.result.tools) {
      assert.equal(tool.annotations.readOnlyHint, false);
      assert.equal(tool.annotations.destructiveHint, false);
      assert.equal(tool.annotations.idempotentHint, true);
      assert.equal(tool.annotations.openWorldHint, false);
      assert.match(tool.description, /bundled local Python helper/i);
      assert.match(tool.description, /as a subprocess/i);
      assert.match(tool.description, /No file writes/i);
      assert.match(tool.description, /no network access/i);
      assert.ok(tool.outputSchema, `${tool.name} advertises an outputSchema`);
    }

    const unsafeFile = path.join(FIXTURES, "18-legacy-combined-migration.sql");
    const unsafe = await client.request(3, "tools/call", {
      name: "audit_migration_sql",
      arguments: { filePath: unsafeFile },
    });
    assert.ok(!unsafe.error, JSON.stringify(unsafe.error));
    assert.equal(unsafe.result.structuredContent.safe, false);
    assert.equal(unsafe.result.structuredContent.count, 5);
    assert.deepEqual(
      unsafe.result.structuredContent.findings.map((f) => f.rule_id).sort(),
      ["PG001", "PG002", "PG003", "PG005", "PG005"]
    );

    const safeFile = path.join(FIXTURES, "21-valid-check-constraint.sql");
    const safe = await client.request(4, "tools/call", {
      name: "audit_migration_sql",
      arguments: { filePath: safeFile },
    });
    assert.equal(safe.result.structuredContent.safe, true);
    assert.equal(safe.result.structuredContent.count, 0);

    const missing = await client.request(5, "tools/call", {
      name: "audit_migration_sql",
      arguments: { filePath: path.join(FIXTURES, "does-not-exist.sql") },
    });
    assert.equal(missing.result.isError, true);
    assert.match(missing.result.content[0].text, /Audit error:/);

    const lint = await client.request(6, "tools/call", {
      name: "lint_migration_sql",
      arguments: { sql: "CREATE INDEX idx_t_c ON t (c); CREATE INDEX CONCURRENTLY idx_t_d ON t (d);", assumeTransaction: true },
    });
    const lintIds = lint.result.structuredContent.findings.map((f) => f.rule_id).sort();
    assert.deepEqual(lintIds, ["PG001", "PG006"]);

    const rewritten = await client.request(7, "tools/call", {
      name: "rewrite_migration_sql",
      arguments: {
        sql: "CREATE INDEX idx_orders_user_id ON orders (user_id);\nALTER TABLE orders ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id);",
      },
    });
    assert.equal(rewritten.result.structuredContent.changed, true);
    assert.equal(rewritten.result.structuredContent.remaining_count, 0);
    assert.match(rewritten.result.structuredContent.rewritten_sql, /CREATE INDEX CONCURRENTLY/);
    assert.match(rewritten.result.structuredContent.rewritten_sql, /NOT VALID/);
    assert.match(rewritten.result.structuredContent.rewritten_sql, /SET lock_timeout/);

    const rules = await client.request(8, "tools/call", {
      name: "list_migration_rules",
      arguments: { ruleId: "PG013" },
    });
    assert.equal(rules.result.structuredContent.version, "0.3.0");
    assert.deepEqual(rules.result.structuredContent.rules.map((r) => r.rule_id), ["PG013"]);

    const scan = await client.request(9, "tools/call", {
      name: "scan_migrations_directory",
      arguments: { directory: FIXTURES },
    });
    assert.equal(scan.result.structuredContent.files_scanned, 40);
    assert.equal(scan.result.structuredContent.total_findings, 34);
    assert.equal(scan.result.structuredContent.safe, false);

    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "pgms-smoke-"));
    try {
      fs.mkdirSync(path.join(tmp, "prisma", "migrations", "001_init"), { recursive: true });
      fs.writeFileSync(path.join(tmp, "prisma", "migrations", "001_init", "migration.sql"), "SELECT 1;\n");
      fs.mkdirSync(path.join(tmp, "drizzle"), { recursive: true });
      fs.writeFileSync(path.join(tmp, "drizzle", "0001_users.sql"), "SELECT 1;\n");
      const found = await client.request(10, "tools/call", {
        name: "find_migration_files",
        arguments: { root: tmp },
      });
      assert.equal(found.result.structuredContent.count, 2);
      assert.deepEqual(found.result.structuredContent.tools, ["drizzle", "prisma"]);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }

    const cacheDir = path.join(path.dirname(SERVER), "__pycache__");
    assert.equal(fs.existsSync(cacheDir), false, "bundled Python helpers must not write __pycache__");
  } finally {
    client.close();
  }
});
