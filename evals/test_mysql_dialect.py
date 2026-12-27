#!/usr/bin/env python3
"""Unit and CLI tests for the MySQL / Vitess online DDL dialect."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYZER = ROOT / "skills" / "pg-migration-skill" / "scripts" / "analyze_migration.py"
MYSQL_CASES = ROOT / "evals" / "cases-mysql"
MYSQL_EXPECTED = ROOT / "evals" / "expected-mysql.json"


class MysqlDialectTests(unittest.TestCase):
    def run_cli(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ANALYZER), *args],
            input=stdin,
            text=True,
            encoding="utf-8",
            capture_output=True,
        )

    def test_list_rules_mysql(self) -> None:
        proc = self.run_cli("--list-rules", "--dialect", "mysql", "--format", "json")
        self.assertEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertEqual([r["rule_id"] for r in data["rules"]], [f"MY{i:03d}" for i in range(1, 7)])

    def test_all_mysql_fixtures_match_expected(self) -> None:
        expected = json.loads(MYSQL_EXPECTED.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(expected), 6)
        for name, spec in sorted(expected.items()):
            proc = self.run_cli(str(MYSQL_CASES / name), "--dialect", "mysql", "--format", "json")
            payload = json.loads(proc.stdout)
            got = sorted(f["rule_id"] for f in payload["findings"])
            self.assertEqual(got, sorted(spec["rules"]), name)
            self.assertEqual(proc.returncode, 1 if spec["critical"] else 0, name)


if __name__ == "__main__":
    unittest.main()
