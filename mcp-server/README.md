# pg-migration-skill-mcp

Read-only MCP v2 stdio server for [pg-migration-skill](https://github.com/joe-shenouda/pg-migration-skill). It exposes one tool, `audit_migration_sql`, which runs the bundled deterministic PostgreSQL DDL analyzer on a local `.sql` file and returns structured findings.

## Requirements

- Node.js 22.20 or newer
- Python 3.10 or newer on PATH as `python3` (Linux/macOS) or `python` (Windows), or set `PG_MIGRATION_SKILL_PYTHON`

## Run From Source (Current Install Path)

The npm package is prepared and self-contained, but it is **not published to the npm registry yet**. Until it is published, run the server from a local clone:

```bash
git clone https://github.com/joe-shenouda/pg-migration-skill.git
cd pg-migration-skill/mcp-server
npm ci && npm run build
```

Add the compiled server to your MCP client configuration (use the absolute path to your clone; forward slashes work on Windows):

```json
{
  "mcpServers": {
    "pg-migration-skill": {
      "command": "node",
      "args": ["/absolute/path/to/pg-migration-skill/mcp-server/dist/index.js"]
    }
  }
}
```

The server is read-only, speaks stdio only, makes no network calls, accepts no database URL, and logs to stderr so stdout stays reserved for JSON-RPC.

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

## npm Status

The package is prepared as `pg-migration-skill-mcp@0.2.0` and is self-contained: `npm run build` bundles `analyze_migration.py` into `dist/`, so an npm install will not need a repository clone. Do not use `npx pg-migration-skill-mcp` until the package page exists on npmjs.com. Once published, the configuration becomes `npx -y pg-migration-skill-mcp@0.2.0`; pin the exact version you reviewed.

The server bundles `analyze_migration.py` so it does not need a repository clone. Review the source and permissions before linking any repository or fork: see [docs/verify-before-you-install.md](https://github.com/joe-shenouda/pg-migration-skill/blob/main/docs/verify-before-you-install.md).

## License

MIT
