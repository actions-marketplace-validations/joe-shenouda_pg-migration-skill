# pg-safe-migrate-mcp

Read-only MCP v2 stdio server for [pg-safe-migrate](https://github.com/joe-shenouda/pg-safe-migrate). It exposes one tool, `audit_migration_sql`, which runs the bundled deterministic PostgreSQL DDL analyzer on a local `.sql` file and returns structured findings.

## Requirements

- Node.js 22.20 or newer
- Python 3.10 or newer on PATH as `python3` (Linux/macOS) or `python` (Windows), or set `PG_SAFE_MIGRATE_PYTHON`

## MCP client configuration

Once this package is published to npm:

```json
{
  "mcpServers": {
    "pg-safe-migrate": {
      "command": "npx",
      "args": ["-y", "pg-safe-migrate-mcp@0.1.1"]
    }
  }
}
```

Pin the exact version you reviewed. The server is read-only, speaks stdio only, makes no network calls, accepts no database URL, and logs to stderr so stdout stays reserved for JSON-RPC.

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

The server bundles `analyze_migration.py` so it does not need a repository clone. Review the source and permissions before linking any young repo or fork: see [docs/verify-before-you-install.md](https://github.com/joe-shenouda/pg-safe-migrate/blob/main/docs/verify-before-you-install.md).

## License

MIT
