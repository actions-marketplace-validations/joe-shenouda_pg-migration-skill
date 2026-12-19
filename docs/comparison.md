# PostgreSQL migration tool comparison

This document expands the short comparison in the root README. It is based on the public READMEs and documentation of each project as reviewed in December 2026. Verify current behavior yourself before adopting a tool; projects change.

## Feature matrix

| Tool | Best used for | Deterministic rules | Agent rewrite playbook | Auto-rewrite | MCP tools | Runtime |
| --- | --- | --- | --- | --- | --- | --- |
| [Squawk](https://github.com/sbdchd/squawk) | CI/IDE linting, formatting, and language server with a full `libpg_query` AST | Yes | No built-in agent workflow | No (diagnostics) | No built-in MCP server documented | Single Rust binary (also npm, PyPI, Docker) |
| [strong_migrations](https://github.com/ankane/strong_migrations) | Rails ActiveRecord migrations | Yes | Ruby migration guidance | No | No | Ruby/Rails gem |
| IndieKit `@indiekitai/pg-safe-migrate` | JS/TS `check` CLI with 15 checks and an MCP server | 15 checks | No | No | 3 tools | Node.js |
| `defnotwig/pg-safe-migrate` / `futurekynngh/pg-safe-migrate` | Node.js migration engine: apply/status, advisory locks, drift, 10 rules, GitHub Action | 10 rules | No | No | No | Node.js + database driver |
| `adamblansett/pg-migration-guard-mcp` | Raw SQL linting, safe rewrites, EXPLAIN analysis, pgvector sizing | 12 rules | No | Yes (MCP rewrite) | 5 tools | Node.js |
| `saimulhasnain-dev/pg-migration-guard` | CLI + MCP server with transaction and PostgreSQL-version flags | 14+ rules | Guidance in findings | No | 2 tools | Node.js |
| **pg-migration-skill** | Agent-time audit, rewrite, and optional safe execution | **15 context-aware rules** | **Yes (`SKILL.md` + references + deterministic rewriter)** | **Yes (CLI + MCP)** | **6 tools** | **Python stdlib analyzer/rewriter/finder; `psql` for runner; Node + Python for MCP** |

## What sets pg-migration-skill apart

1. **Agent-native first:** a progressive-disclosure Agent Skill, six MCP tools, and a deterministic rewriter, not only a linter or only a runner.
2. **Context-aware rules:** 15 rules; tables created in the same migration are exempted; PG013 recognizes validated-CHECK proofs; explicit or assumed transactions are tracked; inline suppressions require a written reason.
3. **Mechanical fixes, not only warnings:** the rewriter returns a unified diff, supports opt-in `--write`, and leaves PG003, PG006, PG007-PG015 manual work visible in `remaining_findings`.
4. **Execution parity with a guarded runner:** advisory lock, SHA-256 drift detection, per-file transaction policy, dry-run, and a localhost-by-default URL guard (`--allow-remote` required otherwise). Live-tested against PostgreSQL 17 in CI.
5. **CI-native formats:** GitHub annotations, SARIF 2.1.0, Markdown reports, JSON, `--fail-on` thresholds, config ignores, and a composite GitHub Action that is self-tested in CI.
6. **Framework discovery:** Prisma and Drizzle migration folder detection, contributed through merged community PR #4.
7. **Proof over hype:** 40 deterministic fixtures with an auditable baseline, 27 unit tests, a live PostgreSQL integration job, no fabricated LLM benchmark, and zero mandatory API keys.

## Recommended combination

Use `pg-migration-skill` inside your coding agent to generate and rewrite migrations safely, keep Squawk in CI as a full-grammar AST safety net, and use the optional runner for local or staging execution with explicit approval.

## Independent projects

The projects listed above are independent and unrelated to this repository. They are not affiliated with, sponsored by, or verified by this project, and mentioning them is not an endorsement. They may have different code, lint rules, licenses, and MCP permissions. A similar name or feature set does not imply the same behavior or security posture.

See [`verify-before-you-install.md`](verify-before-you-install.md) for the general review checklist to apply to any repository or fork before linking it to an agent or MCP client.
