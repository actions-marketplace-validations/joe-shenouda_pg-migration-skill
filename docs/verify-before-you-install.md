# Verify before you install or link any repository

This guide is general security hygiene for linking an Agent Skill or MCP server to your coding agent, local IDE, or database tooling. It applies to this project, its forks, and any other young or third-party repository. Review source, lint rules, and MCP permissions yourself before granting access.

## Canonical source

- **Canonical repository:** https://github.com/joe-shenouda/pg-migration-skill, maintained under the GitHub account `joe-shenouda`.
- Releases and tags published in that repository are the only ones maintained by this project.
- Forks and other repositories, including independent projects with similar names or goals, are third-party code. They are not affiliated with, sponsored by, or verified by this project.

## Independent projects with similar names or goals

The projects below are **independent and unrelated** to this project. They are listed for context only: they are not affiliated with, sponsored by, or verified by this project, and mentioning them is not an endorsement. They may have different code, lint rules, licenses, and MCP permissions.

- `futurekynngh/pg-safe-migrate` - Node.js migration engine with built-in rules, drift detection, and advisory locks.
- `defnotwig/pg-safe-migrate` - Node.js migration engine with advisory locks, drift detection, checksum verification, lint rules, and a GitHub Action.
- `adamblansett/pg-migration-guard-mcp` and `saimulhasnain-dev/pg-migration-guard` - independent Pg Migration Guard MCP server and CLI projects.

Established tools in a related space include **Squawk** (`sbdchd/squawk`) for full-AST CI and IDE linting, and **strong_migrations** (`ankane/strong_migrations`) for Rails ActiveRecord migrations.

## General security hygiene before linking any repository

The checklist below is general hygiene for any repository, fork, or third-party MCP server. It is not a claim that any project listed above is unsafe.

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

Open `skills/pg-migration-skill/SKILL.md`, `AGENTS.md`, and the files in `skills/pg-migration-skill/references/`.

Check for instructions that:

- fetch or execute remote content;
- read credentials, browser profiles, SSH keys, or unrelated files;
- run broad shell commands or modify files outside the target migration;
- claim a migration is verified without running the bundled analyzer;
- ask the agent to connect to a production database.

### 3. Read the executable code before running it

```bash
# Python imports should be standard library only
grep -nE "^(import|from) " skills/pg-migration-skill/scripts/analyze_migration.py

# The analyzer should not contain network, subprocess, or dynamic execution calls
grep -nE "subprocess|socket|http|urllib|requests|os\.system|eval\(|exec\(" skills/pg-migration-skill/scripts/analyze_migration.py

# The skill directory should have no outbound network patterns
grep -rnE "(curl |wget |requests\.|urllib\.request|http\.client|fetch\()" skills/
```

The third command should print nothing. For `verify_rollback.sh`, confirm that it refuses non-local hosts, uses randomized temporary database names, and drops only that database on exit. For `migrate.py`, confirm that it refuses non-local URLs unless `--allow-remote` is passed, takes an advisory lock, checks SHA-256 drift before applying, and supports `--dry-run`. For `rewrite_migration.py`, confirm that it writes files only with `--write`. Never run database helpers against production or SQL files you have not reviewed.

### 4. Review the MCP server and its permissions

Open `mcp-server/src/index.ts` and confirm:

- only the six documented local analysis tools are registered: `audit_migration_sql`, `lint_migration_sql`, `scan_migrations_directory`, `rewrite_migration_sql`, `list_migration_rules`, and `find_migration_files`;
- `inputSchema`, `outputSchema`, and `structuredContent` match what the tool actually returns;
- annotations intentionally set `readOnlyHint: false` (subprocess execution), `destructiveHint: false`, `idempotentHint: true`, and `openWorldHint: false`;
- child processes only call bundled Python scripts with argument arrays (no shell) using `-B -s` (no bytecode or user-site writes); the database runner `migrate.py` is not exposed over MCP;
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
- If any tool asks for broader permissions than it needs, do not connect it. Revoke existing permissions, remove the configuration, and report security concerns in that project's own repository.

## What this repository never asks for

- No cloud API keys, npm publish tokens, or database URLs for the analyzer, skill, or `audit_migration_sql` tool.
- No telemetry or outbound network calls from `skills/`.
- No shell-interpolated subprocess calls.
- No database writes from the analyzer, rewriter, finder, or MCP server.
- The optional database-touching components are `verify_rollback.sh` (strictly localhost-only, no remote override) and `migrate.py` (refuses non-local hosts unless `--allow-remote` is explicitly passed); the agent skill requires user approval before running either.
