# Verify before you install or link this repository

This project combines an Agent Skill with an MCP server. Before you connect any young repository, fork, or similarly named project to a coding agent, local IDE, or database tooling, review its source, lint rules, and MCP permissions yourself.

## Canonical source

- **Canonical repository:** https://github.com/joe-shenouda/pg-safe-migrate, maintained under the GitHub account `joe-shenouda`.
- Releases and tags published in that repository are the only ones maintained by this project.
- Forks and repositories with similar names are independent third-party code. They are not reviewed, endorsed, or supported by this project.

## Similar and lookalike projects

Other independent projects share the `pg-safe-migrate` name or solve a related problem, including:

- `futurekynngh/pg-safe-migrate` - Node.js migration engine with built-in rules, drift detection, and advisory locks.
- `defnotwig/pg-safe-migrate` - Node.js migration engine with advisory locks, drift detection, checksum verification, lint rules, and a GitHub Action.
- `adamblansett/pg-migration-guard-mcp` and `saimulhasnain-dev/pg-migration-guard` - Pg Migration Guard MCP server and CLI projects.

Established tools in the same space include **Squawk** (`sbdchd/squawk`) for full-AST CI and IDE linting, and **strong_migrations** (`ankane/strong_migrations`) for Rails ActiveRecord migrations.

Mentioning these projects is not an endorsement. A similar name does not mean the same code, rule set, dependencies, license, or security posture.

## Five-minute review checklist

### 1. Identify the exact source and commit

```bash
git clone --depth 1 https://github.com/OWNER/REPO.git review-repo
cd review-repo
git log -1 --format="%H %cs %s"
```

- Confirm the owner and repository name match the source you intended to use.
- Prefer a tagged release or a pinned commit over a moving branch.
- Compare the reviewed commit with the release page before wiring it into an agent or MCP client.

### 2. Read what the agent will be told

Open `skills/pg-safe-migrate/SKILL.md`, `AGENTS.md`, and the files in `skills/pg-safe-migrate/references/`.

Check for instructions that:

- fetch or execute remote content;
- read credentials, browser profiles, SSH keys, or unrelated files;
- run broad shell commands or modify files outside the target migration;
- claim a migration is verified without running the bundled analyzer;
- ask the agent to connect to a production database.

### 3. Read the executable code before running it

```bash
# Python imports should be standard library only
grep -nE "^(import|from) " skills/pg-safe-migrate/scripts/analyze_migration.py

# The analyzer should not contain network, subprocess, or dynamic execution calls
grep -nE "subprocess|socket|http|urllib|requests|os\.system|eval\(|exec\(" skills/pg-safe-migrate/scripts/analyze_migration.py

# The skill directory should have no outbound network patterns
grep -rnE "(curl |wget |requests\.|urllib\.request|http\.client|fetch\()" skills/
```

The third command should print nothing. For `verify_rollback.sh`, confirm that it refuses non-local hosts, uses randomized temporary database names, and drops only that database on exit. Never run it against production or shared SQL files you have not reviewed.

### 4. Review the MCP server and its permissions

Open `mcp-server/src/index.ts` and confirm:

- only the intended tools are registered (this project registers one: `audit_migration_sql`);
- `inputSchema`, `outputSchema`, and `structuredContent` match what the tool actually returns;
- annotations say `readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`, and `openWorldHint: false`;
- the only child process is `execFile` calling the bundled `analyze_migration.py` with an argument array (no shell);
- there are no database URLs, API keys, network clients, or `console.log()` calls on stdout.

```bash
grep -nE "registerTool|readOnlyHint|destructiveHint|idempotentHint|openWorldHint|outputSchema|structuredContent" mcp-server/src/index.ts
grep -nE "console\.log|fetch\(|https?://|node:net|node:http|node:https|node:dns" mcp-server/src/index.ts
```

The second command should print nothing in the canonical source.

When you add the server to an MCP client:

- use only a local command and local file paths;
- do not pass unrelated secrets or production database URLs in its environment;
- if you install from npm, pin the exact reviewed version, inspect the package contents with `npm pack --dry-run`, and check the registry integrity value;
- remove the MCP entry and restart the client if anything changes unexpectedly.

### 5. Run the local gates

```bash
python3 evals/validate_skill_spec.py
python3 evals/run_evals.py
cd mcp-server && npm ci && npm run build && npm test
```

The first command checks the skill specification and scans `skills/` for network patterns. The second runs all deterministic fixtures. The third builds the MCP server and runs its stdio smoke test.

### 6. Pin, diff, and re-review

- Pin tags or commit SHAs in your MCP configuration or deployment scripts.
- Before updating, read `git diff <old-tag>..<new-tag>` and re-run the local gates.
- Review lockfile changes under `mcp-server/package-lock.json`; run `npm audit` if your environment allows registry access.
- If a tool or fork asks for broader permissions than it needs, do not connect it. Revoke existing permissions, remove the configuration, and report concerns privately through the canonical repository's security advisories.

## What this repository never asks for

- No cloud API keys, npm publish tokens, or database URLs for the analyzer, skill, or `audit_migration_sql` tool.
- No telemetry or outbound network calls from `skills/`.
- No shell-interpolated subprocess calls.
- No database writes from the analyzer or MCP server.
- The only optional database-touching component is `verify_rollback.sh`, which must only be pointed at localhost and migration files you trust.
