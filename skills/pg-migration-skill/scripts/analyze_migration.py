#!/usr/bin/env python3
"""Deterministic PostgreSQL migration lock-hazard analyzer (stdlib only).

This tool performs static analysis. It never connects to a database and never
executes SQL. Exit codes: 0 = no CRITICAL findings, 1 = at least one CRITICAL
finding, 2 = usage or input error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "WARN": 2}
DOLLAR_TAG_RE = re.compile(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$")
STRING_LITERAL_RE = re.compile(r"'(?:\\.|''|[^'])*'")

ALTER_TABLE_RE = re.compile(r"^ALTER\s+TABLE\b", re.IGNORECASE)
CREATE_INDEX_RE = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?!CONCURRENTLY\b)", re.IGNORECASE
)
DROP_INDEX_RE = re.compile(r"\bDROP\s+INDEX\s+(?!CONCURRENTLY\b)", re.IGNORECASE)
CONCURRENT_INDEX_RE = re.compile(
    r"\b(?:CREATE\s+(?:UNIQUE\s+)?INDEX|DROP\s+INDEX)\s+CONCURRENTLY\b",
    re.IGNORECASE,
)
ALTER_COLUMN_TYPE_RE = re.compile(
    r"\bALTER\s+(?:COLUMN\s+)?\S+\s+(?:SET\s+DATA\s+)?TYPE\b", re.IGNORECASE
)
ADD_CONSTRAINT_RE = re.compile(
    r"\bADD\s+(?:CONSTRAINT\s+\S+\s+)?"
    r"(CHECK|FOREIGN\s+KEY|UNIQUE|PRIMARY\s+KEY|EXCLUDE)\b",
    re.IGNORECASE,
)
ADD_COLUMN_DEFAULT_RE = re.compile(
    r"\bADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?!(?:CONSTRAINT|CHECK|FOREIGN|UNIQUE|PRIMARY|EXCLUDE)\b)"
    r"\S+\s+.*?\bDEFAULT\s+(.+)$",
    re.IGNORECASE,
)
VOLATILE_FUNCTION_RE = re.compile(
    r"\b(?:clock_timestamp|timeofday|random|gen_random_uuid|"
    r"uuid_generate_v1|uuid_generate_v4|nextval|txid_current|setval)\s*\(",
    re.IGNORECASE,
)
BREAKING_ALTER_RE = re.compile(
    r"\bDROP\s+(?:COLUMN\s+)?(?:IF\s+EXISTS\s+)?"
    r"(?!CONSTRAINT\b|DEFAULT\b|NOT\s+NULL\b|EXPRESSION\b|IDENTITY\b)\S+"
    r"|\bRENAME\s+(?:COLUMN\s+\S+\s+TO\s+\S+|TO\s+\S+|"
    r"(?!CONSTRAINT\b)\S+\s+TO\s+\S+)",
    re.IGNORECASE,
)
SET_LOCK_TIMEOUT_RE = re.compile(
    r"^SET\s+(?:(LOCAL|SESSION)\s+)?lock_timeout\s*(?:=|TO)\s*(.+)$",
    re.IGNORECASE,
)
RESET_LOCK_TIMEOUT_RE = re.compile(
    r"^RESET\s+(?:lock_timeout|ALL)\s*$", re.IGNORECASE
)
BEGIN_RE = re.compile(r"^(?:BEGIN(?:\s+(?:WORK|TRANSACTION))?|START\s+TRANSACTION)\s*$", re.IGNORECASE)
END_TX_RE = re.compile(
    r"^(?:COMMIT(?:\s+(?:WORK|TRANSACTION))?|END(?:\s+(?:WORK|TRANSACTION))?|ROLLBACK(?:\s+(?:WORK|TRANSACTION))?)\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    lock_level: str
    line: int
    statement: str
    remediation: str


def _blank(buf: list[str], start: int, end: int, fill: str = " ") -> None:
    """Replace a span in-place while keeping newlines intact."""
    for k in range(start, min(end, len(buf))):
        if buf[k] not in "\r\n":
            buf[k] = fill


def clean_sql(sql: str) -> str:
    """Return a same-length copy with comments and dollar bodies blanked.

    Single-quoted string literals are preserved (so SET values can be read).
    Double-quoted identifier interiors are filled with 'x' so they cannot match
    SQL keywords. Newlines are always preserved to keep line numbers exact.
    """
    out = list(sql)
    n = len(sql)
    i = 0
    while i < n:
        c = sql[i]

        # Line comment
        if c == "-" and i + 1 < n and sql[i + 1] == "-":
            j = sql.find("\n", i)
            if j == -1:
                j = n
            _blank(out, i, j)
            i = j
            continue

        # Nested block comment
        if c == "/" and i + 1 < n and sql[i + 1] == "*":
            depth = 1
            j = i + 2
            while j < n and depth:
                if sql.startswith("/*", j):
                    depth += 1
                    j += 2
                elif sql.startswith("*/", j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            _blank(out, i, j)
            i = j
            continue

        # Dollar-quoted body (PL/pgSQL, DO blocks, etc.)
        if c == "$":
            m = DOLLAR_TAG_RE.match(sql, i)
            if m:
                tag = m.group(0)
                j = sql.find(tag, m.end())
                end = n if j == -1 else j + len(tag)
                _blank(out, i, end)
                i = end
                continue

        # Single-quoted string: keep as-is; skip over contents.
        if c == "'":
            j = i + 1
            while j < n:
                if sql[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            i = j
            continue

        # Double-quoted identifier: fill interior with x, keep quotes.
        if c == '"':
            j = i + 1
            closed = False
            while j < n:
                if sql[j] == '"':
                    if j + 1 < n and sql[j + 1] == '"':
                        j += 2
                        continue
                    closed = True
                    break
                j += 1
            inner_end = j if not closed else j + 1
            _blank(out, i + 1, max(i + 1, inner_end - (1 if closed else 0)), "x")
            i = j + 1 if closed else n
            continue

        i += 1
    return "".join(out)


def _skip_single(cleaned: str, i: int) -> int:
    n = len(cleaned)
    j = i + 1
    while j < n:
        if cleaned[j] == "\\" and j + 1 < n:
            j += 2
            continue
        if cleaned[j] == "'":
            if j + 1 < n and cleaned[j + 1] == "'":
                j += 2
                continue
            return j + 1
        j += 1
    return n


def _skip_double(cleaned: str, i: int) -> int:
    n = len(cleaned)
    j = i + 1
    while j < n:
        if cleaned[j] == '"':
            if j + 1 < n and cleaned[j + 1] == '"':
                j += 2
                continue
            return j + 1
        j += 1
    return n


def split_statements(cleaned: str) -> list[tuple[int, int]]:
    """Split cleaned SQL on top-level semicolons; return (start, end) offsets."""
    spans: list[tuple[int, int]] = []
    n = len(cleaned)
    start = 0
    i = 0
    while i < n:
        c = cleaned[i]
        if c == "'":
            i = _skip_single(cleaned, i)
            continue
        if c == '"':
            i = _skip_double(cleaned, i)
            continue
        if c == ";":
            spans.append((start, i))
            start = i + 1
        i += 1
    spans.append((start, n))
    return spans


def split_top_level(text: str) -> list[str]:
    """Split on commas that are not inside parentheses."""
    parts: list[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return parts


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _mask_literals(text: str) -> str:
    return STRING_LITERAL_RE.sub("'s'", text)


def _display(sql: str, start: int, end: int, limit: int = 160) -> str:
    snippet = _normalize(sql[start:end])
    if len(snippet) <= limit:
        return snippet
    return snippet[: limit - 3].rstrip() + "..."


def _finding(
    rule_id: str,
    severity: str,
    lock_level: str,
    line: int,
    statement: str,
    remediation: str,
) -> Finding:
    return Finding(rule_id, severity, lock_level, line, statement, remediation)


def analyze_sql(sql: str) -> list[Finding]:
    """Return lock-hazard findings for a PostgreSQL migration script."""
    cleaned = clean_sql(sql)
    findings: list[Finding] = []

    in_transaction = False
    lock_timeout_active = False
    lock_timeout_is_local = False

    for start, end in split_statements(cleaned):
        raw_clean = cleaned[start:end]
        if not raw_clean.strip():
            continue
        leading = len(raw_clean) - len(raw_clean.lstrip())
        pos = start + leading
        # End offset should cover the statement but not trailing whitespace.
        stmt_clean = raw_clean.strip()
        stmt_end = pos + len(stmt_clean)
        line = sql.count("\n", 0, pos) + 1
        statement = _display(sql, pos, stmt_end)
        kw = _normalize(_mask_literals(stmt_clean))
        clean_norm = _normalize(stmt_clean)
        upper = kw.upper()

        # --- Transaction boundary and session-state tracking ---
        if BEGIN_RE.match(clean_norm):
            in_transaction = True
            continue
        if END_TX_RE.match(clean_norm):
            in_transaction = False
            if lock_timeout_is_local:
                lock_timeout_active = False
                lock_timeout_is_local = False
            continue

        m_set = SET_LOCK_TIMEOUT_RE.match(clean_norm)
        if m_set:
            scope = (m_set.group(1) or "SESSION").upper()
            value = m_set.group(2).strip().strip("'\"").lower()
            is_disabled = value in {"0", "0ms", "0s", "default"}
            if scope == "LOCAL" and not in_transaction:
                lock_timeout_active = False
                lock_timeout_is_local = False
            elif is_disabled:
                lock_timeout_active = False
                lock_timeout_is_local = False
            else:
                lock_timeout_active = True
                lock_timeout_is_local = scope == "LOCAL"
            continue
        if RESET_LOCK_TIMEOUT_RE.match(clean_norm):
            lock_timeout_active = False
            lock_timeout_is_local = False
            continue

        is_alter_table = bool(ALTER_TABLE_RE.match(kw))
        is_concurrent_index = bool(CONCURRENT_INDEX_RE.search(kw))

        # --- PG001: non-concurrent CREATE INDEX (SHARE lock, blocks writes) ---
        if CREATE_INDEX_RE.search(kw):
            findings.append(
                _finding(
                    "PG001",
                    "CRITICAL",
                    "SHARE (blocks all writes)",
                    line,
                    statement,
                    "Use CREATE INDEX CONCURRENTLY outside a transaction block.",
                )
            )

        # --- PG002: ADD CONSTRAINT without NOT VALID / USING INDEX ---
        if is_alter_table:
            for chunk in split_top_level(kw):
                m_con = ADD_CONSTRAINT_RE.search(chunk)
                if not m_con:
                    continue
                con_type = _normalize(m_con.group(1)).upper()
                tail = chunk[m_con.end() :]
                if con_type in {"CHECK", "FOREIGN KEY"}:
                    if re.search(r"\bNOT\s+VALID\b", tail, re.IGNORECASE):
                        continue
                    remediation = (
                        "Add the constraint with NOT VALID first, then run "
                        "ALTER TABLE ... VALIDATE CONSTRAINT ... as a separate statement."
                    )
                    lock_level = (
                        "ACCESS EXCLUSIVE (validates existing rows while blocking)"
                        if con_type == "CHECK"
                        else "SHARE ROW EXCLUSIVE (blocks writes; validates existing rows)"
                    )
                else:
                    remediation = (
                        "Build the index first with CREATE UNIQUE INDEX CONCURRENTLY, "
                        "then attach it with ALTER TABLE ... ADD CONSTRAINT ... USING INDEX. "
                        "NOT VALID is not supported for this constraint type."
                    )
                    lock_level = "ACCESS EXCLUSIVE (builds index while blocking)"
                findings.append(
                    _finding(
                        "PG002",
                        "CRITICAL",
                        lock_level,
                        line,
                        statement,
                        remediation,
                    )
                )

            # --- PG003: column type change ---
            if ALTER_COLUMN_TYPE_RE.search(kw):
                findings.append(
                    _finding(
                        "PG003",
                        "CRITICAL",
                        "ACCESS EXCLUSIVE (table rewrite / index rebuild review)",
                        line,
                        statement,
                        "Review the cast before deploying. Binary-coercible widenings such as "
                        "varchar(50) to varchar(100) or text may avoid a heap rewrite but still "
                        "take ACCESS EXCLUSIVE and may rebuild indexes. True rewrites such as "
                        "integer to bigint need expand-and-contract: add a new column, dual-write, "
                        "backfill in batches, switch reads, then remove the old column.",
                    )
                )

            # --- PG007: volatile DEFAULT on ADD COLUMN forces a table rewrite ---
            for chunk in split_top_level(kw):
                m_default = ADD_COLUMN_DEFAULT_RE.search(chunk)
                if not m_default:
                    continue
                default_expr = m_default.group(1)
                if VOLATILE_FUNCTION_RE.search(default_expr):
                    findings.append(
                        _finding(
                            "PG007",
                            "CRITICAL",
                            "ACCESS EXCLUSIVE (full table rewrite from volatile default)",
                            line,
                            statement,
                            "Add the column nullable, backfill in batches, then set the "
                            "default and NOT NULL in later steps.",
                        )
                    )

            # --- PG008: breaking DROP COLUMN / RENAME for rolling deployments ---
            if BREAKING_ALTER_RE.search(kw):
                findings.append(
                    _finding(
                        "PG008",
                        "HIGH",
                        "ACCESS EXCLUSIVE (breaking change for running app versions)",
                        line,
                        statement,
                        "Use expand-and-contract: stop using the old column and ship that "
                        "release before dropping or renaming it in a later migration.",
                    )
                )

            # --- PG005: ALTER TABLE without an active lock_timeout ---
            if not lock_timeout_active:
                findings.append(
                    _finding(
                        "PG005",
                        "HIGH",
                        "ACCESS EXCLUSIVE (lock-queue pile-up hazard)",
                        line,
                        statement,
                        "Set lock_timeout before DDL, e.g. SET lock_timeout = '2s' "
                        "(and a matching statement_timeout) so blocked DDL fails fast.",
                    )
                )

        # --- PG004: non-concurrent DROP INDEX ---
        if DROP_INDEX_RE.search(kw):
            findings.append(
                _finding(
                    "PG004",
                    "HIGH",
                    "ACCESS EXCLUSIVE (blocks reads and writes)",
                    line,
                    statement,
                    "Use DROP INDEX CONCURRENTLY outside a transaction block.",
                )
            )

        # --- PG006: CONCURRENTLY inside an explicit transaction block ---
        if is_concurrent_index and in_transaction:
            findings.append(
                _finding(
                    "PG006",
                    "CRITICAL",
                    "N/A (statement fails inside a transaction block)",
                    line,
                    statement,
                    "Run CREATE/DROP INDEX CONCURRENTLY as its own migration outside "
                    "BEGIN ... COMMIT and disable transactional migration wrapping for it.",
                )
            )

    findings.sort(key=lambda f: (f.line, SEVERITY_ORDER.get(f.severity, 9), f.rule_id))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze PostgreSQL migrations for lock hazards (read-only, local)."
    )
    parser.add_argument("file", type=Path, help="Path to a .sql migration file")
    parser.add_argument(
        "--format", choices=["json", "text"], default="json", help="Output format"
    )
    args = parser.parse_args()

    if not args.file.is_file():
        print(json.dumps({"error": f"File not found: {args.file}"}), file=sys.stderr)
        return 2
    try:
        sql = args.file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(json.dumps({"error": f"Could not read {args.file}: {exc}"}), file=sys.stderr)
        return 2

    findings = analyze_sql(sql)
    if args.format == "json":
        payload = {
            "file": str(args.file),
            "count": len(findings),
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        if not findings:
            print(f"PASS: 0 findings in {args.file}")
        for f in findings:
            print(f"[{f.severity}] {f.rule_id} (line {f.line}): {f.lock_level}")
            print(f"  {f.statement}")
            print(f"  -> {f.remediation}")

    return 1 if any(f.severity == "CRITICAL" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
