# Privacy Policy

Last updated: 21 December 2026

**pg-migration-skill** (the Agent Skill, the `pg-migration-skill-mcp` MCP server, the read-only migration analyzer and the GitHub Marketplace Action) is a local-first developer tool published by Joseph Shenouda at https://github.com/joe-shenouda/pg-migration-skill. It runs on your machine or in your CI and does not collect, transmit, or sell personal data.

## What pg-migration-skill does not do

- No telemetry, analytics, crash reporting, or usage tracking.
- No developer-operated servers, cloud storage, accounts, API keys or third-party service integrations.
- It does not upload your migration files, SQL, schema, or findings anywhere.
- The analyzer is 100% local: it parses SQL and returns findings.

## Data on your machine

- The skill and MCP server read the migration files you point them at and return analysis results (text or JSON) to your editor, agent or terminal. They do not write to your database or modify your files.
- The MCP server (`pg-migration-skill-mcp`) communicates over stdin/stdout and opens no network listener; the GitHub Action runs inside your own CI job and outputs annotations and a summary.

## Distribution

The MCP server is published on npm, the Action on the GitHub Marketplace, and the server manifest on the official MCP Registry. Those platforms process downloads under their own privacy policies.

## Data retention and deletion

Nothing is stored by pg-migration-skill on any server; there is no server-side copy to delete.

## Contact

Questions about this policy: Joseph Shenouda, info@shenouda.nl, or open an issue at https://github.com/joe-shenouda/pg-migration-skill/issues.
