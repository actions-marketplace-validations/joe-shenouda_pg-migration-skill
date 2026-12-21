# Contributing to pg-migration-skill

Thanks for helping make database migrations safer. Bug reports, new rules, fixtures, and documentation fixes are all welcome.

## Ground Rules

- Everything in `skills/` and `mcp-server/` must run locally, be read-only, and require no cloud API keys or telemetry.
- Python code under `skills/` uses the standard library only (Python 3.10+).
- No `console.log()` in `mcp-server/src/`; stdout belongs to MCP JSON-RPC. Use `console.error()`.
- `SKILL.md` stays lean: frontmatter has only `name` and `description` (under 600 characters total), and the file stays under 300 lines. Deep material goes in `references/` or `assets/`.
- Never include real production data, hostnames, credentials, or destructive SQL targeted at a live system in fixtures.

## Development Setup

Requirements:

- Python 3.10 or newer
- Node.js 22.20 or newer and npm
- Optional: `psql` and a local PostgreSQL server to exercise `verify_rollback.sh`

Run the checks:

```bash
python3 evals/validate_skill_spec.py
python3 evals/run_evals.py
python3 -m unittest discover -s evals -p "test_*.py" -v
bash -n skills/pg-migration-skill/scripts/verify_rollback.sh
cd mcp-server && npm ci && npm run build && npm test
```

On Windows, use `python` if `python3` is not on PATH.

## How to Add a New Detection Rule

1. Pick the next free rule ID (currently `PG016`). Update `RULE_CATALOG` in `analyze_migration.py` as well as the rule logic and `SKILL.md`.
2. Implement the rule in `skills/pg-migration-skill/scripts/analyze_migration.py`. Keep it deterministic and stdlib-only. Prefer statement-aware matching over single-line regexes.
3. Add at least one failing fixture (`evals/cases/NN-short-name.sql`) and an entry in `evals/expected.json` with the exact expected rule IDs (including duplicates when one file triggers the same rule twice) and whether it has CRITICAL findings.
4. Add a clean or fixed counterpart fixture when the rule has an easy false-positive trap, such as keywords inside comments or strings.
5. Update the rule table in `SKILL.md`, the lock behavior in `references/lock-matrix.md` if relevant, and the README rule table.
6. Run `python3 evals/run_evals.py`. If the benchmark numbers in `README.md` or `evals/README.md` changed, update them to the exact output. Never hand-edit numbers without re-running the suite.
7. Add an entry under `[Unreleased]` in `CHANGELOG.md`.

## How to Add a Fixture or Fix a Bug

- Fixtures are numbered SQL files in `evals/cases/` and must be registered in `evals/expected.json`.
- A bug fix should add a regression fixture that fails before the fix and passes after it.
- Keep fixtures minimal and focused on one behavior so failures are easy to diagnose.

## MCP Server Changes

- Keep the tool's effects read-only (no file, database, or network writes) and stdio-only. Handlers may execute bundled local Python helpers as subprocesses with `-B -s` (no bytecode writes, no user site-packages, no shell).
- Every tool must declare an explicit `inputSchema`, an `outputSchema`, and return matching `structuredContent`.
- Keep annotations accurate: `readOnlyHint: false` while handlers execute a local subprocess (so clients do not auto-approve process execution), with `destructiveHint: false`, `idempotentHint: true`, and `openWorldHint: false`. Update annotations only if behavior genuinely changes, and keep tool descriptions disclosing subprocess execution and the no-write/no-network/no-SQL boundary.
- Run `npm test` after `npm run build`; the smoke test launches the compiled server and calls all six tools over stdio.
- Never add database or network access to the MCP server; keep tool descriptions and annotations aligned with what the handler actually does.
- `npm run build` must bundle all Python helper scripts into `dist/` via `scripts/copy-scripts.mjs`; the published npm package must work without a repository clone.
- Run `npm pack --dry-run` before a release and confirm `dist/index.js`, all bundled Python scripts, `README.md`, and `LICENSE` are included.
- Do not commit `node_modules/` or `dist/`.

## Pull Request Checklist

- [ ] `python3 evals/validate_skill_spec.py` passes
- [ ] `python3 evals/run_evals.py` passes with all fixtures matching
- [ ] `python3 -m unittest discover -s evals -p "test_*.py"` passes
- [ ] `npm ci && npm run build && npm test` passes in `mcp-server/`
- [ ] `bash -n skills/pg-migration-skill/scripts/verify_rollback.sh` passes
- [ ] README benchmark numbers match the actual eval output
- [ ] `CHANGELOG.md` updated for user-visible changes
- [ ] No network calls, telemetry, secrets, or production database URLs added

## Release Notes

- Bump the version in `mcp-server/package.json` and `SERVER_VERSION` in `mcp-server/src/index.ts`, then refresh `mcp-server/package-lock.json`.
- Update `CHANGELOG.md` and tag a release from the canonical repository only.
- Publishing the MCP server to npm requires an npm login or token with publish rights to the package; never commit tokens or put them in repository files.

## Good First Issues

Look for issues labeled `good first issue`, such as MySQL/Vitess online DDL support, Prisma and Drizzle folder auto-detection, or optional read-only catalog inspection.
