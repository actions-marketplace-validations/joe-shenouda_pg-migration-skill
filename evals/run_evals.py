#!/usr/bin/env python3
"""Run the pg-migration-skill fixture suite and compare against a naive baseline.

Stdlib only. Exits 1 if any fixture disagrees with evals/expected.json.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYZER = ROOT / "skills" / "pg-migration-skill" / "scripts" / "analyze_migration.py"
CASES_DIR = ROOT / "evals" / "cases"
EXPECTED_PATH = ROOT / "evals" / "expected.json"
CRITICAL_RULES = {"PG001", "PG002", "PG003", "PG006", "PG007"}


def baseline_scan(sql: str) -> list[str]:
    """Naive single-line regex scan (the kind of prototype the skill replaces).

    Only five lock rules, evaluated one line at a time. No statement splitting,
    no comment/string awareness across lines, no transaction tracking.
    """
    cleaned = re.sub(r"/\*[\s\S]*?\*/", "", sql)
    lines = [re.sub(r"--[^\n]*", "", line) for line in cleaned.splitlines()]
    has_lock_timeout = bool(
        re.search(r"\bSET\s+(?:LOCAL\s+)?lock_timeout\b", "\n".join(lines), re.I)
    )
    hits: list[str] = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if re.search(r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?!CONCURRENTLY\b)", s, re.I):
            hits.append("PG001")
        if (
            re.search(r"\bALTER\s+TABLE\b", s, re.I)
            and re.search(r"\bADD\s+CONSTRAINT\b", s, re.I)
            and not re.search(r"\bNOT\s+VALID\b", s, re.I)
        ):
            hits.append("PG002")
        if (
            re.search(r"\bALTER\s+TABLE\b", s, re.I)
            and re.search(r"\bALTER\s+COLUMN\b", s, re.I)
            and re.search(r"\bTYPE\b", s, re.I)
        ):
            hits.append("PG003")
        if re.search(r"\bDROP\s+INDEX\s+(?!CONCURRENTLY\b)", s, re.I):
            hits.append("PG004")
        if re.search(r"\bALTER\s+TABLE\b", s, re.I) and not has_lock_timeout:
            hits.append("PG005")
    return sorted(hits)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run fixture evals.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable results")
    args = parser.parse_args()

    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    case_files = {p.name for p in CASES_DIR.glob("*.sql")}
    if case_files != set(expected):
        missing = sorted(set(expected) - case_files)
        extra = sorted(case_files - set(expected))
        print(f"Manifest mismatch. missing={missing} extra={extra}", file=sys.stderr)
        return 1

    rows = []
    ok_all = True
    expected_detections = analyzer_matched = baseline_matched = 0
    analyzer_verdict_ok = baseline_verdict_ok = 0
    clean_total = analyzer_clean = baseline_clean = 0
    analyzer_extra = baseline_extra = 0

    for name in sorted(expected):
        exp = expected[name]
        exp_ids = sorted(exp["rules"])
        exp_critical = bool(exp["critical"])
        sql = (CASES_DIR / name).read_text(encoding="utf-8")

        proc = subprocess.run(
            [sys.executable, str(ANALYZER), str(CASES_DIR / name), "--format", "json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError:
            print(f"[FAIL] {name}: analyzer did not return JSON")
            print(proc.stderr.strip())
            ok_all = False
            continue

        got_ids = sorted(f["rule_id"] for f in payload["findings"])
        exp_exit = 1 if exp_critical else 0
        analyzer_critical = proc.returncode == 1
        case_ok = (
            got_ids == exp_ids
            and analyzer_critical == exp_critical
            and proc.returncode == exp_exit
        )
        ok_all = ok_all and case_ok

        base_ids = baseline_scan(sql)
        base_critical = any(rule in CRITICAL_RULES for rule in base_ids)
        base_ok = base_critical == exp_critical

        analyzer_verdict_ok += int(analyzer_critical == exp_critical)
        baseline_verdict_ok += int(base_ok)
        analyzer_rule_ok = sum(
            (Counter(got_ids) & Counter(exp_ids)).values()
        )
        base_rule_ok = sum((Counter(base_ids) & Counter(exp_ids)).values())
        analyzer_matched += analyzer_rule_ok
        baseline_matched += base_rule_ok
        expected_detections += len(exp_ids)
        analyzer_extra += sum((Counter(got_ids) - Counter(exp_ids)).values())
        baseline_extra += sum((Counter(base_ids) - Counter(exp_ids)).values())

        if not exp_ids:
            clean_total += 1
            analyzer_clean += int(len(got_ids) == 0)
            baseline_clean += int(len(base_ids) == 0)

        rows.append(
            {
                "fixture": name,
                "expected": exp_ids,
                "analyzer": got_ids,
                "baseline": base_ids,
                "ok": case_ok,
                "critical": exp_critical,
            }
        )

    if args.json:
        print(
            json.dumps(
                {
                    "fixtures": len(rows),
                    "rows": rows,
                    "metrics": {
                        "expected_detections": expected_detections,
                        "analyzer_matched": analyzer_matched,
                        "baseline_matched": baseline_matched,
                        "analyzer_verdicts_correct": analyzer_verdict_ok,
                        "baseline_verdicts_correct": baseline_verdict_ok,
                        "clean_fixtures": clean_total,
                        "analyzer_clean": analyzer_clean,
                        "baseline_clean": baseline_clean,
                        "analyzer_extra": analyzer_extra,
                        "baseline_extra": baseline_extra,
                    },
                    "ok": ok_all,
                },
                indent=2,
            )
        )
    else:
        for row in rows:
            status = "PASS" if row["ok"] else "FAIL"
            exp = ",".join(row["expected"]) or "-"
            got = ",".join(row["analyzer"]) or "-"
            base = ",".join(row["baseline"]) or "-"
            print(f"[{status}] {row['fixture']:<48} expected={exp:<30} got={got:<30} baseline={base}")
        print()
        print(f"Fixtures: {len(rows)} | analyzer mismatches: {sum(1 for r in rows if not r['ok'])}")
        print(
            f"Verdicts correct (CRITICAL vs non-CRITICAL): "
            f"analyzer {analyzer_verdict_ok}/{len(rows)} | baseline {baseline_verdict_ok}/{len(rows)}"
        )
        print(
            f"Expected rule detections recalled: "
            f"analyzer {analyzer_matched}/{expected_detections} | baseline {baseline_matched}/{expected_detections}"
        )
        print(
            f"Clean fixtures with zero findings: "
            f"analyzer {analyzer_clean}/{clean_total} | baseline {baseline_clean}/{clean_total}"
        )
        print(
            f"Unexpected extra findings: "
            f"analyzer {analyzer_extra} | baseline {baseline_extra}"
        )
        print(f"RESULT: {'PASS' if ok_all else 'FAIL'}")

    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
