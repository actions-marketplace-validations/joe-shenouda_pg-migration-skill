---
name: Bug report
about: Report a wrong finding, crash, or broken workflow
title: "[bug] "
labels: bug
assignees: ""
---

## What happened

<!-- Describe the wrong result or crash. Include the exact command or tool call. -->

## Minimal SQL reproduction

```sql
-- Paste the smallest migration that reproduces the problem.
```

## Expected result

<!-- Which rule ID or verdict did you expect, and why? -->

## Actual output

```json
<!-- Paste the analyzer JSON, MCP structuredContent, or error text. -->
```

## Environment

- pg-migration-skill version:
- Python version:
- Node version (for MCP issues):
- OS:
- PostgreSQL version targeted (if relevant):
- Agent or MCP client (if relevant):

## Checklist

- [ ] I removed credentials, production hostnames, and customer data from this report.
- [ ] I ran `python3 evals/run_evals.py` (or `python evals/run_evals.py`) locally.
- [ ] This is not a private security report (those go to SECURITY.md).
