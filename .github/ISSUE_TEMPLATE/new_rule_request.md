---
name: New rule request
about: Propose a new PostgreSQL lock or migration hazard rule
title: "[rule] "
labels: enhancement
assignees: ""
---

## Hazard summary

<!-- What unsafe migration pattern should be caught, and what goes wrong in production? -->

## Example unsafe SQL

```sql
-- The migration an agent or developer might write.
```

## Safer pattern

```sql
-- The rewrite the rule should recommend.
```

## Proposed rule

- Rule ID (next free is PG009):
- Severity (CRITICAL / HIGH / WARN):
- Lock level:
- PostgreSQL versions affected:

## False-positive traps

<!-- Cases that look similar but are safe, such as NOT VALID, comments, or strings. -->

## Checklist

- [ ] I searched existing rules PG001-PG008 and fixtures in `evals/cases/`.
- [ ] I included at least one unsafe example and one safe counterpart.
- [ ] This can be detected deterministically without database access.
