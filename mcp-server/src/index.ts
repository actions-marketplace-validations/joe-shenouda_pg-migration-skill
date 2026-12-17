#!/usr/bin/env node
import { McpServer } from "@modelcontextprotocol/server";
import { serveStdio } from "@modelcontextprotocol/server/stdio";
import { z } from "zod";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import path from "node:path";
import fs from "node:fs";
import { fileURLToPath } from "node:url";

const execFileAsync = promisify(execFile);
const SERVER_NAME = "pg-migration-skill";
const SERVER_VERSION = "0.2.1";
const HERE = path.dirname(fileURLToPath(import.meta.url));

function findAnalyzer(startDir: string): string {
  // Published npm package: analyzer is bundled next to dist/index.js.
  const bundled = path.join(startDir, "analyze_migration.py");
  if (fs.existsSync(bundled)) {
    return bundled;
  }
  // Repository checkout: analyzer lives under skills/pg-migration-skill/scripts/.
  let current = startDir;
  for (let depth = 0; depth < 8; depth += 1) {
    const candidate = path.join(
      current,
      "skills",
      "pg-migration-skill",
      "scripts",
      "analyze_migration.py"
    );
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
    `Could not locate bundled analyze_migration.py in ${startDir} or skills/pg-migration-skill/scripts/ above it`
  );
}

const ANALYZER_PATH = findAnalyzer(HERE);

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

type Finding = z.infer<typeof FindingSchema>;
type AnalyzerPayload = { file?: string; count: number; findings: Finding[] };

type ExecError = {
  code?: number | string;
  stdout?: string;
  stderr?: string;
  message?: string;
};

function pythonCandidates(): string[] {
  const configured = process.env.PG_MIGRATION_SKILL_PYTHON?.trim();
  if (configured) {
    return [configured];
  }
  return process.platform === "win32" ? ["python", "python3"] : ["python3", "python"];
}

async function runAnalyzer(filePath: string): Promise<string> {
  const candidates = pythonCandidates();
  let lastError: ExecError | undefined;

  for (let index = 0; index < candidates.length; index += 1) {
    const python = candidates[index] as string;
    try {
      const result = await execFileAsync(
        python,
        [ANALYZER_PATH, filePath, "--format", "json"],
        { encoding: "utf8", maxBuffer: 10 * 1024 * 1024, windowsHide: true }
      );
      return result.stdout;
    } catch (error: unknown) {
      const execError = error as ExecError;
      if (execError.code === 1 && typeof execError.stdout === "string" && execError.stdout.trim()) {
        // Exit code 1 means CRITICAL findings exist; stdout is still valid JSON.
        return execError.stdout;
      }
      if (execError.code === "ENOENT" && index < candidates.length - 1) {
        lastError = execError;
        continue;
      }
      const detail = execError.stderr?.trim() || execError.message || "Unknown analyzer error";
      throw new Error(`Analyzer failed (${python}): ${detail}`);
    }
  }

  throw new Error(
    `No usable Python interpreter (${candidates.join(", ")}). Set PG_MIGRATION_SKILL_PYTHON. ${lastError?.message ?? ""}`.trim()
  );
}

function createServer(): McpServer {
  const server = new McpServer({
    name: SERVER_NAME,
    version: SERVER_VERSION,
  });

  server.registerTool(
    "audit_migration_sql",
    {
      title: "Audit PostgreSQL Migration SQL",
      description:
        "Statically inspects a local PostgreSQL migration file for blocking locks, table rewrites, transaction-invalid concurrent indexes, breaking column changes, and missing lock_timeout guards. Read-only; never executes SQL.",
      inputSchema: z.object({
        filePath: z
          .string()
          .min(1)
          .describe("Path to the local .sql migration file to inspect (absolute path recommended)"),
      }),
      outputSchema: AuditOutputSchema,
      annotations: {
        readOnlyHint: true,
        destructiveHint: false,
        idempotentHint: true,
        openWorldHint: false,
      },
    },
    async ({ filePath }) => {
      const resolvedFile = path.resolve(filePath);
      try {
        const stdout = await runAnalyzer(resolvedFile);
        const parsed = JSON.parse(stdout) as AnalyzerPayload;
        if (!parsed || !Array.isArray(parsed.findings)) {
          throw new Error("Analyzer returned an unexpected payload");
        }
        const structuredContent = {
          safe: !parsed.findings.some((finding) => finding.severity === "CRITICAL"),
          count: parsed.count,
          findings: parsed.findings,
        };
        return {
          content: [{ type: "text" as const, text: JSON.stringify(structuredContent, null, 2) }],
          structuredContent,
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        console.error(`[${SERVER_NAME}] Audit failed:`, message);
        return {
          isError: true as const,
          content: [{ type: "text" as const, text: `Audit error: ${message}` }],
        };
      }
    }
  );

  return server;
}

console.error(`[${SERVER_NAME}] MCP server v${SERVER_VERSION} listening on stdio (local, read-only)`);

const handle = serveStdio(createServer, {
  onerror: (error) => {
    console.error(`[${SERVER_NAME}] Transport error:`, error.message);
  },
});

function shutdown(): void {
  void handle.close().finally(() => process.exit(0));
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
