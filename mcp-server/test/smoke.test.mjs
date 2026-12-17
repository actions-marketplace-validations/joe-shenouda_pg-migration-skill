import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import fs from "node:fs";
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
      }, 15000);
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

test("MCP server initializes, lists the tool, audits CRITICAL and safe files, and handles errors", async () => {
  assert.ok(
    fs.existsSync(path.join(path.dirname(SERVER), "analyze_migration.py")),
    "bundled analyze_migration.py exists next to the server entry"
  );
  const client = new Client();
  try {
    const init = await client.request(1, "initialize", {
      protocolVersion: "2025-06-18",
      capabilities: {},
      clientInfo: { name: "pg-migration-skill-smoke", version: "0.2.0" },
    });
    assert.ok(!init.error, JSON.stringify(init.error));
    assert.equal(init.result.serverInfo.name, "pg-migration-skill");
    client.send({ jsonrpc: "2.0", method: "notifications/initialized" });

    const list = await client.request(2, "tools/list", {});
    const tool = list.result.tools.find((item) => item.name === "audit_migration_sql");
    assert.ok(tool, "audit_migration_sql tool is listed");
    assert.equal(tool.annotations.readOnlyHint, true);
    assert.ok(tool.outputSchema, "tool advertises an outputSchema");

    const unsafeFile = path.join(FIXTURES, "18-legacy-combined-migration.sql");
    const unsafe = await client.request(3, "tools/call", {
      name: "audit_migration_sql",
      arguments: { filePath: unsafeFile },
    });
    assert.ok(!unsafe.error, JSON.stringify(unsafe.error));
    assert.equal(unsafe.result.structuredContent.safe, false);
    assert.equal(unsafe.result.structuredContent.count, 5);
    const ids = unsafe.result.structuredContent.findings.map((f) => f.rule_id).sort();
    assert.deepEqual(ids, ["PG001", "PG002", "PG003", "PG005", "PG005"]);

    const safeFile = path.join(FIXTURES, "21-valid-check-constraint.sql");
    const safe = await client.request(4, "tools/call", {
      name: "audit_migration_sql",
      arguments: { filePath: safeFile },
    });
    assert.ok(!safe.error, JSON.stringify(safe.error));
    assert.equal(safe.result.structuredContent.safe, true);
    assert.equal(safe.result.structuredContent.count, 0);

    const missing = await client.request(5, "tools/call", {
      name: "audit_migration_sql",
      arguments: { filePath: path.join(FIXTURES, "does-not-exist.sql") },
    });
    assert.equal(missing.result.isError, true);
    assert.match(missing.result.content[0].text, /Audit error:/);
  } finally {
    client.close();
  }
});
