# pg-migration-skill-mcp

Read-only MCP v2 stdio server for [pg-migration-skill](https://github.com/joe-shenouda/pg-migration-skill). It exposes one tool, `audit_migration_sql`, which runs the bundled deterministic PostgreSQL DDL analyzer on a local `.sql` file and returns structured findings.

## Requirements

- Node.js 22.20 or newer
- Python 3.10 or newer on PATH as `python3` (Linux/macOS) or `python` (Windows), or set `PG_MIGRATION_SKILL_PYTHON`

## MCP Client Configuration

```json
{
  "mcpServers": {
    "pg-migration-skill": {
      "command": "npx",
      "args": ["-y", "pg-migration-skill-mcp@0.2.1"]
    }
  }
}
```

Pin the exact version you reviewed. The self-contained package bundles `analyze_migration.py` in `dist/`, so it does not need a repository clone. The server is read-only, speaks stdio only, makes no network calls, accepts no database URL, and logs to stderr so stdout stays reserved for JSON-RPC.

## Tool

`audit_migration_sql({ filePath })` returns:

```json
{
  "safe": false,
  "count": 5,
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
