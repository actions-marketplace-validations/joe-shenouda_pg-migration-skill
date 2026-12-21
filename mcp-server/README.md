# pg-migration-skill-mcp

Local static-analysis MCP v2 stdio server for [pg-migration-skill](https://github.com/joe-shenouda/pg-migration-skill). It bundles the deterministic PostgreSQL migration analyzer, rewriter, and migration finder, and exposes six analysis tools over stdio. Effects are read-only (no file, database, or network writes); each handler executes a bundled local Python helper as a subprocess with `-B -s`, and annotations set `readOnlyHint: false` so clients may ask for confirmation.

## Requirements

- Node.js 22.20 or newer
- Python 3.10 or newer on PATH as `python3` (Linux/macOS) or `python` (Windows), or set `PG_MIGRATION_SKILL_PYTHON`

## MCP Client Configuration

```json
{
  "mcpServers": {
    "pg-migration-skill": {
      "command": "npx",
      "args": ["-y", "pg-migration-skill-mcp@0.3.0"]
    }
  }
}
```

Pin the exact version you reviewed. The self-contained package bundles `analyze_migration.py`, `rewrite_migration.py`, `migrate.py`, and `find_migrations.py` in `dist/`, so it does not need a repository clone. The server writes no files, speaks stdio only, makes no network calls, accepts no database URL, executes no SQL, and logs to stderr so stdout stays reserved for JSON-RPC. Each tool runs its bundled Python helper as a subprocess with `-B -s` (no bytecode writes, no user site-packages, no shell).

## Tools

| Tool | Input | Output |
| --- | --- | --- |
| `audit_migration_sql` | `{ filePath }` | `{ safe, count, findings }` for a local `.sql` file |
| `lint_migration_sql` | `{ sql, assumeTransaction? }` | `{ safe, count, findings }` for raw SQL text |
| `scan_migrations_directory` | `{ directory }` | `{ safe, files_scanned, total_findings, critical, high, warn, files }` |
| `rewrite_migration_sql` | `{ filePath }` or `{ sql }` (exactly one) | `{ changed, applied_fixes, remaining_count, remaining_findings, safe, rewritten_sql, unified_diff }` |
| `list_migration_rules` | `{ ruleId? }` | `{ version, rules }` for PG001-PG015 |
| `find_migration_files` | `{ root }` | `{ root, tools, count, migrations }` for Prisma/Drizzle SQL migrations |

Example finding shape:

```json
{
  "safe": false,
  "count": 1,
  "findings": [
    {
      "rule_id": "PG001",
      "severity": "CRITICAL",
      "lock_level": "SHARE (blocks all writes)",
      "line": 1,
      "statement": "CREATE INDEX ...",
      "remediation": "Use CREATE INDEX CONCURRENTLY outside a transaction block."
    }
  ]
}
```

All tools declare `inputSchema`, `outputSchema`, and `structuredContent`, and carry `readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: true`, and `openWorldHint: false`. `readOnlyHint` is intentionally false because each handler executes a local subprocess, even though the tools write no files and never execute SQL.

## Run From Source

```bash
git clone https://github.com/joe-shenouda/pg-migration-skill.git
cd pg-migration-skill/mcp-server
npm ci && npm run build
```

Then configure your MCP client with `node /absolute/path/to/pg-migration-skill/mcp-server/dist/index.js`.

## Verify Before Linking

See [docs/verify-before-you-install.md](https://github.com/joe-shenouda/pg-migration-skill/blob/main/docs/verify-before-you-install.md) for the source, lint-rule, and MCP-permission review checklist.

## License

MIT
