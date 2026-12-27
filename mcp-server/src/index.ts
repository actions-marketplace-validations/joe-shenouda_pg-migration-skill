#!/usr/bin/env node
import { McpServer } from "@modelcontextprotocol/server";
import { serveStdio } from "@modelcontextprotocol/server/stdio";
import { z } from "zod";
import { spawn } from "node:child_process";
import path from "node:path";
import fs from "node:fs";
import { fileURLToPath } from "node:url";

import {
  buildCatalogInspectionQuery,
  isAllowedCatalogQuery,
  validateLocalReadOnlyUrl,
} from "./catalog.js";

const SERVER_NAME = "pg-migration-skill";
const SERVER_VERSION = "0.3.3";
const HERE = path.dirname(fileURLToPath(import.meta.url));

const SCRIPT_NAMES = [
  "analyze_migration.py",
  "rewrite_migration.py",
  "migrate.py",
  "find_migrations.py",
] as const;
type ScriptName = (typeof SCRIPT_NAMES)[number];

function findScript(scriptName: ScriptName): string {
  const bundled = path.join(HERE, scriptName);
  if (fs.existsSync(bundled)) {
    return bundled;
  }
  let current = HERE;
  for (let depth = 0; depth < 8; depth += 1) {
    const candidate = path.join(current, "skills", "pg-migration-skill", "scripts", scriptName);
    if (fs.existsSync(candidate)) {
      return candidate;
    }
    const parent = path.dirname(current);
    if (parent === current) {
      break;
    }
    current = parent;
  }
  throw new Error(
    "Could not locate bundled " + scriptName + " in " + HERE + " or skills/pg-migration-skill/scripts/ above it"
  );
}

const SCRIPTS: Record<ScriptName, string> = {
  "analyze_migration.py": findScript("analyze_migration.py"),
  "rewrite_migration.py": findScript("rewrite_migration.py"),
  "migrate.py": findScript("migrate.py"),
  "find_migrations.py": findScript("find_migrations.py"),
};

const FindingSchema = z.object({
  rule_id: z.string(),
  severity: z.enum(["CRITICAL", "HIGH", "WARN"]),
  lock_level: z.string(),
  line: z.number().int(),
  statement: z.string(),
  remediation: z.string(),
});

const AuditOutputSchema = z.object({
  safe: z.boolean(),
  count: z.number().int(),
  findings: z.array(FindingSchema),
});

const FileAuditSchema = z.object({
  file: z.string(),
  count: z.number().int(),
  findings: z.array(FindingSchema),
});

const ScanOutputSchema = z.object({
  safe: z.boolean(),
  files_scanned: z.number().int(),
  total_findings: z.number().int(),
  critical: z.number().int(),
  high: z.number().int(),
  warn: z.number().int(),
  files: z.array(FileAuditSchema),
});

const AppliedFixSchema = z.object({
  line: z.number().int(),
  rule_id: z.string(),
  action: z.string(),
});

const RewriteOutputSchema = z.object({
  changed: z.boolean(),
  applied_fixes: z.array(AppliedFixSchema),
  remaining_count: z.number().int(),
  remaining_findings: z.array(FindingSchema),
  safe: z.boolean(),
  rewritten_sql: z.string(),
  unified_diff: z.string(),
});

const RuleSchema = z.object({
  rule_id: z.string(),
  title: z.string(),
  severity: z.enum(["CRITICAL", "HIGH", "WARN"]),
  summary: z.string(),
  remediation: z.string(),
});

const RulesOutputSchema = z.object({
  version: z.string(),
  rules: z.array(RuleSchema),
});

const FoundMigrationSchema = z.object({
  path: z.string(),
  tool: z.string(),
});

const FindMigrationsOutputSchema = z.object({
  root: z.string(),
  tools: z.array(z.string()),
  count: z.number().int(),
  migrations: z.array(FoundMigrationSchema),
});

type Finding = z.infer<typeof FindingSchema>;
type FileAudit = z.infer<typeof FileAuditSchema>;
type RunResult = { code: number | null; stdout: string; stderr: string };

function pythonCandidates(): string[] {
  const configured = process.env.PG_MIGRATION_SKILL_PYTHON?.trim();
  if (configured) {
    return [configured];
  }
  return process.platform === "win32" ? ["python", "python3"] : ["python3", "python"];
}

function spawnPython(python: string, script: string, args: string[], input?: string): Promise<RunResult> {
  return new Promise((resolve, reject) => {
    const childEnv: NodeJS.ProcessEnv = {
      ...process.env,
      PYTHONDONTWRITEBYTECODE: "1",
      PYTHONNOUSERSITE: "1",
    };
    // -B disables .pyc writes; -s ignores the user site-packages directory.
    const child = spawn(python, ["-B", "-s", script, ...args], {
      stdio: ["pipe", "pipe", "pipe"],
      windowsHide: true,
      env: childEnv,
    });
    let stdout = "";
    let stderr = "";
    let settled = false;
    const MAX_OUTPUT = 32 * 1024 * 1024;
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    child.stdout.on("data", (chunk: string) => {
      if (stdout.length < MAX_OUTPUT) stdout += chunk;
    });
    child.stderr.on("data", (chunk: string) => {
      if (stderr.length < MAX_OUTPUT) stderr += chunk;
    });
    child.on("error", (error) => {
      if (!settled) {
        settled = true;
        reject(error);
      }
    });
    child.on("close", (code) => {
      if (!settled) {
        settled = true;
        resolve({ code, stdout, stderr });
      }
    });
    if (input !== undefined) {
      child.stdin.end(input, "utf8");
    } else {
      child.stdin.end();
    }
  });
}

async function runPython(scriptName: ScriptName, args: string[], input?: string): Promise<RunResult> {
  const candidates = pythonCandidates();
  let lastError: NodeJS.ErrnoException | undefined;
  for (let index = 0; index < candidates.length; index += 1) {
    const python = candidates[index] as string;
    try {
      return await spawnPython(python, SCRIPTS[scriptName], args, input);
    } catch (error: unknown) {
      const execError = error as NodeJS.ErrnoException;
      if (execError.code === "ENOENT" && index < candidates.length - 1) {
        lastError = execError;
        continue;
      }
      throw new Error("Python execution failed (" + python + "): " + (execError.message || String(error)));
    }
  }
  throw new Error(
    "No usable Python interpreter (" + candidates.join(", ") + "). Set PG_MIGRATION_SKILL_PYTHON. " +
      (lastError?.message ?? "")
  );
}

function parseJson<T>(result: RunResult, label: string): T {
  if (!result.stdout.trim()) {
    throw new Error(
      label + " failed (exit " + String(result.code) + "): " + (result.stderr.trim() || "no output")
    );
  }
  try {
    return JSON.parse(result.stdout) as T;
  } catch {
    throw new Error(
      label + " returned invalid JSON (exit " + String(result.code) + "): " +
        (result.stderr.trim() || result.stdout.slice(0, 300))
    );
  }
}

type AnalyzerPayload = { file?: string; count: number; findings: Finding[] };
type RewritePayload = {
  changed: boolean;
  applied_fixes: { line: number; rule_id: string; action: string }[];
  remaining_count: number;
  remaining_findings: Finding[];
  safe: boolean;
  rewritten_sql: string;
  unified_diff: string;
};
type RulesPayload = { version: string; rules: z.infer<typeof RuleSchema>[] };
type FoundPayload = z.infer<typeof FindMigrationsOutputSchema>;

function auditFromPayload(parsed: AnalyzerPayload): { safe: boolean; count: number; findings: Finding[] } {
  if (!parsed || !Array.isArray(parsed.findings)) {
    throw new Error("Analyzer returned an unexpected payload");
  }
  return {
    safe: !parsed.findings.some((finding) => finding.severity === "CRITICAL"),
    count: parsed.count,
    findings: parsed.findings,
  };
}

// Tools have read-only effects (no file, database, or network writes), but each
// handler executes a bundled local Python helper as a subprocess. We deliberately
// set readOnlyHint: false so MCP clients do not auto-approve process execution
// based on a static annotation, and so annotations match the disclosed behaviour.
const LOCAL_TOOL_ANNOTATIONS = {
  readOnlyHint: false,
  destructiveHint: false,
  idempotentHint: true,
  openWorldHint: false,
};

function createServer(): McpServer {
  const server = new McpServer({ name: SERVER_NAME, version: SERVER_VERSION });

  server.registerTool(
    "audit_migration_sql",
    {
      title: "Audit Migration File",
      description:
        "Executes the bundled local Python helper analyze_migration.py as a subprocess to statically inspect a local PostgreSQL or MySQL/Vitess .sql migration file for blocking locks, table rewrites, transaction-invalid concurrent indexes, breaking column changes, destructive statements, and missing lock_timeout guards. No file writes, no SQL execution, no database connection, no network access.",
      inputSchema: z.object({
        filePath: z.string().min(1).describe("Path to the local .sql migration file (absolute path recommended)"),
        dialect: z.enum(["postgres", "mysql"]).optional().describe("SQL dialect: postgres (default) or mysql"),
      }),
      outputSchema: AuditOutputSchema,
      annotations: LOCAL_TOOL_ANNOTATIONS,
    },
    async ({ filePath, dialect }) => {
      try {
        const resolvedFile = path.resolve(filePath);
        const args = [resolvedFile, "--format", "json"];
        if (dialect) args.push("--dialect", dialect);
        const result = await runPython("analyze_migration.py", args);
        if (result.code === 2) {
          throw new Error(result.stderr.trim() || "Analyzer input error");
        }
        const structuredContent = auditFromPayload(parseJson<AnalyzerPayload>(result, "Analyzer"));
        return {
          content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
          structuredContent,
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        console.error("[" + SERVER_NAME + "] audit_migration_sql failed:", message);
        return { isError: true as const, content: [{ type: "text" as const, text: "Audit error: " + message }] };
      }
    }
  );

  server.registerTool(
    "lint_migration_sql",
    {
      title: "Lint Raw Migration SQL",
      description:
        "Executes the bundled local Python helper analyze_migration.py as a subprocess on raw SQL text using deterministic lock-hazard rules (PostgreSQL or MySQL/Vitess). Optionally assumes the migration runner wraps the script in a transaction so CONCURRENTLY statements are flagged as PG006. No file writes, no SQL execution, no database connection, no network access.",
      inputSchema: z.object({
        sql: z.string().min(1).describe("Migration SQL text to analyze"),
        assumeTransaction: z
          .boolean()
          .optional()
          .describe("Treat the script as wrapped in a transaction (flags CONCURRENTLY as PG006)"),
        dialect: z.enum(["postgres", "mysql"]).optional().describe("SQL dialect: postgres (default) or mysql"),
      }),
      outputSchema: AuditOutputSchema,
      annotations: LOCAL_TOOL_ANNOTATIONS,
    },
    async ({ sql, assumeTransaction, dialect }) => {
      try {
        const args = ["-", "--format", "json"];
        if (assumeTransaction) args.push("--assume-transaction");
        if (dialect) args.push("--dialect", dialect);
        const result = await runPython("analyze_migration.py", args, sql);
        if (result.code === 2) {
          throw new Error(result.stderr.trim() || "Analyzer input error");
        }
        const structuredContent = auditFromPayload(parseJson<AnalyzerPayload>(result, "Analyzer"));
        return {
          content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
          structuredContent,
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        console.error("[" + SERVER_NAME + "] lint_migration_sql failed:", message);
        return { isError: true as const, content: [{ type: "text" as const, text: "Audit error: " + message }] };
      }
    }
  );

  server.registerTool(
    "scan_migrations_directory",
    {
      title: "Scan Migrations Directory",
      description:
        "Executes the bundled local Python helper analyze_migration.py as a subprocess to recursively find .sql files in a directory (skipping .git, node_modules, virtualenvs, dist, and build) and audit each one with all 15 rules. No file writes, no SQL execution, no database connection, no network access.",
      inputSchema: z.object({
        directory: z.string().min(1).describe("Directory containing .sql migration files (absolute path recommended)"),
      }),
      outputSchema: ScanOutputSchema,
      annotations: LOCAL_TOOL_ANNOTATIONS,
    },
    async ({ directory }) => {
      try {
        const resolvedDir = path.resolve(directory);
        const result = await runPython("analyze_migration.py", [resolvedDir, "--format", "json", "--fail-on", "never"]);
        if (result.code === 2) {
          throw new Error(result.stderr.trim() || "Analyzer input error");
        }
        const parsed = parseJson<AnalyzerPayload & { files?: FileAudit[] }>(result, "Analyzer");
        const files: FileAudit[] = Array.isArray(parsed.files)
          ? parsed.files.map((item) => ({ file: item.file, count: item.count, findings: item.findings }))
          : [{ file: parsed.file ?? resolvedDir, count: parsed.count, findings: parsed.findings }];
        const allFindings = files.flatMap((item) => item.findings);
        const structuredContent = {
          safe: !allFindings.some((f) => f.severity === "CRITICAL"),
          files_scanned: files.length,
          total_findings: allFindings.length,
          critical: allFindings.filter((f) => f.severity === "CRITICAL").length,
          high: allFindings.filter((f) => f.severity === "HIGH").length,
          warn: allFindings.filter((f) => f.severity === "WARN").length,
          files,
        };
        return {
          content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
          structuredContent,
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        console.error("[" + SERVER_NAME + "] scan_migrations_directory failed:", message);
        return { isError: true as const, content: [{ type: "text" as const, text: "Scan error: " + message }] };
      }
    }
  );

  server.registerTool(
    "rewrite_migration_sql",
    {
      title: "Rewrite Safe PostgreSQL Migration",
      description:
        "Executes the bundled local Python helper rewrite_migration.py as a subprocess to deterministically apply mechanical zero-downtime fixes (CONCURRENTLY for indexes, NOT VALID for CHECK/FOREIGN KEY constraints, lock_timeout header) to raw SQL or a local file, returning the rewritten SQL, applied fixes, and remaining manual findings. Returns text only: no file writes, no SQL execution, no database connection, no network access.",
      inputSchema: z.object({
        filePath: z.string().min(1).optional().describe("Path to a local .sql file to rewrite"),
        sql: z.string().optional().describe("Raw SQL text to rewrite instead of a file"),
      }),
      outputSchema: RewriteOutputSchema,
      annotations: LOCAL_TOOL_ANNOTATIONS,
    },
    async ({ filePath, sql }) => {
      try {
        if ((filePath ? 1 : 0) + (sql ? 1 : 0) !== 1) {
          throw new Error("Provide exactly one of filePath or sql");
        }
        let result: RunResult;
        if (filePath) {
          result = await runPython("rewrite_migration.py", [path.resolve(filePath), "--format", "json"]);
        } else {
          result = await runPython("rewrite_migration.py", ["-", "--format", "json"], sql);
        }
        if (result.code === 2) {
          throw new Error(result.stderr.trim() || "Rewriter input error");
        }
        const parsed = parseJson<RewritePayload>(result, "Rewriter");
        const structuredContent = {
          changed: parsed.changed,
          applied_fixes: parsed.applied_fixes.map((fix) => ({
            line: fix.line,
            rule_id: fix.rule_id,
            action: fix.action,
          })),
          remaining_count: parsed.remaining_count,
          remaining_findings: parsed.remaining_findings,
          safe: parsed.safe,
          rewritten_sql: parsed.rewritten_sql,
          unified_diff: parsed.unified_diff,
        };
        return {
          content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
          structuredContent,
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        console.error("[" + SERVER_NAME + "] rewrite_migration_sql failed:", message);
        return { isError: true as const, content: [{ type: "text" as const, text: "Rewrite error: " + message }] };
      }
    }
  );

  server.registerTool(
    "list_migration_rules",
    {
      title: "List Migration Rules",
      description:
        "Executes the bundled local Python helper analyze_migration.py --list-rules as a subprocess to list deterministic PostgreSQL (PG001-PG015) or MySQL/Vitess (MY001-MY006) migration rules with severity, summary, and remediation. Optionally filter to a single rule ID. No file writes, no SQL execution, no database connection, no network access.",
      inputSchema: z.object({
        ruleId: z.string().optional().describe("Optional rule ID to explain, for example PG006 or MY001"),
        dialect: z.enum(["postgres", "mysql"]).optional().describe("SQL dialect: postgres (default) or mysql"),
      }),
      outputSchema: RulesOutputSchema,
      annotations: LOCAL_TOOL_ANNOTATIONS,
    },
    async ({ ruleId, dialect }) => {
      try {
        const args = ["--list-rules", "--format", "json"];
        if (dialect) args.push("--dialect", dialect);
        const result = await runPython("analyze_migration.py", args);
        const parsed = parseJson<RulesPayload>(result, "Rule list");
        let rules = parsed.rules;
        if (ruleId) {
          const wanted = ruleId.trim().toUpperCase();
          rules = rules.filter((rule) => rule.rule_id.toUpperCase() === wanted);
        }
        const structuredContent = { version: parsed.version, rules };
        return {
          content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
          structuredContent,
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        console.error("[" + SERVER_NAME + "] list_migration_rules failed:", message);
        return { isError: true as const, content: [{ type: "text" as const, text: "Rule list error: " + message }] };
      }
    }
  );

  server.registerTool(
    "find_migration_files",
    {
      title: "Find Prisma and Drizzle Migrations",
      description:
        "Executes the bundled local Python helper find_migrations.py as a subprocess to safely discover generated SQL migration files in conventional Prisma (prisma/migrations) and Drizzle (drizzle, src/db/migrations, db/migrations) folders under a project root. No file writes, no SQL execution, no database connection, no network access.",
      inputSchema: z.object({
        root: z.string().min(1).describe("Project root directory to scan (absolute path recommended)"),
      }),
      outputSchema: FindMigrationsOutputSchema,
      annotations: LOCAL_TOOL_ANNOTATIONS,
    },
    async ({ root }) => {
      try {
        const result = await runPython("find_migrations.py", ["--root", path.resolve(root)]);
        if (result.code !== 0) {
          throw new Error(result.stderr.trim() || result.stdout.trim() || "Migration discovery failed");
        }
        const parsed = parseJson<FoundPayload>(result, "Migration finder");
        const structuredContent = {
          root: parsed.root,
          tools: parsed.tools,
          count: parsed.count,
          migrations: parsed.migrations.map((item) => ({ path: item.path, tool: item.tool })),
        };
        return {
          content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
          structuredContent,
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        console.error("[" + SERVER_NAME + "] find_migration_files failed:", message);
        return { isError: true as const, content: [{ type: "text" as const, text: "Find error: " + message }] };
      }
    }
  );

  const readOnlyUrlEnv = process.env.PG_SAFE_MIGRATE_READONLY_URL?.trim();
  if (readOnlyUrlEnv) {
    const CatalogOutputSchema = z.object({
      schema: z.string(),
      table: z.string(),
      estimated_rows: z.number().int(),
      total_bytes: z.number().int(),
      index_count: z.number().int(),
    });
    server.registerTool(
      "inspect_table_catalog",
      {
        title: "Inspect Local Read-Only PostgreSQL Table Catalog",
        description:
          "Opt-in local read-only catalog inspection via psql subprocess using PG_SAFE_MIGRATE_READONLY_URL (strictly localhost/127.0.0.1/::1 only, enforces default_transaction_read_only = on, catalog SELECT allowlist only). No file writes, no remote connections.",
        inputSchema: z.object({
          schema: z.string().default("public").describe("PostgreSQL schema name"),
          table: z.string().min(1).describe("PostgreSQL table name"),
        }),
        outputSchema: CatalogOutputSchema,
        annotations: LOCAL_TOOL_ANNOTATIONS,
      },
      async ({ schema, table }) => {
        try {
          const parsedUrl = validateLocalReadOnlyUrl(readOnlyUrlEnv);
          const query = buildCatalogInspectionQuery(schema, table);
          if (!isAllowedCatalogQuery(query)) {
            throw new Error("Query blocked by catalog allowlist");
          }
          const env: NodeJS.ProcessEnv = { ...process.env, PGOPTIONS: "-c default_transaction_read_only=on" };
          if (parsedUrl.password) {
            env.PGPASSWORD = decodeURIComponent(parsedUrl.password);
          }
          const connUrl = new URL(parsedUrl.toString());
          connUrl.password = "";
          const out = await new Promise<RunResult>((resolve, reject) => {
            const child = spawn(
              "psql",
              ["-X", "-A", "-t", "-v", "ON_ERROR_STOP=1", connUrl.toString(), "-c", query],
              { stdio: ["ignore", "pipe", "pipe"], windowsHide: true, env }
            );
            let stdout = "";
            let stderr = "";
            child.stdout.setEncoding("utf8");
            child.stderr.setEncoding("utf8");
            child.stdout.on("data", (c: string) => { stdout += c; });
            child.stderr.on("data", (c: string) => { stderr += c; });
            child.on("error", reject);
            child.on("close", (code) => resolve({ code, stdout, stderr }));
          });
          if (out.code !== 0 || !out.stdout.trim()) {
            throw new Error(out.stderr.trim() || "Table not found or psql query failed");
          }
          const structuredContent = CatalogOutputSchema.parse(JSON.parse(out.stdout.trim()));
          return {
            content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
            structuredContent,
          };
        } catch (error: unknown) {
          const message = error instanceof Error ? error.message : String(error);
          return { isError: true as const, content: [{ type: "text" as const, text: "Catalog error: " + message }] };
        }
      }
    );
  }

  return server;
}

console.error("[" + SERVER_NAME + "] MCP server v" + SERVER_VERSION + " listening on stdio (local, no file writes; runs bundled Python subprocesses)");

const handle = serveStdio(createServer, {
  onerror: (error) => {
    console.error("[" + SERVER_NAME + "] Transport error:", error.message);
  },
});

function shutdown(): void {
  void handle.close().finally(() => process.exit(0));
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
