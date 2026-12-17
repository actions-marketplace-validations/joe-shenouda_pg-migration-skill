#!/usr/bin/env python3
"""Unit and CLI tests for the upgraded analyzer."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYZER = ROOT / "skills" / "pg-migration-skill" / "scripts" / "analyze_migration.py"
spec = importlib.util.spec_from_file_location("analyze_migration", ANALYZER)
assert spec and spec.loader
analyzer = importlib.util.module_from_spec(spec)
sys.modules["analyze_migration"] = analyzer
spec.loader.exec_module(analyzer)


def ids(sql: str, **kwargs):
    return [f.rule_id for f in analyzer.analyze_sql(sql, **kwargs)]


class AnalyzerRuleTests(unittest.TestCase):
    def test_new_destructive_and_write_rules(self) -> None:
        self.assertEqual(ids("DROP TABLE t;"), ["PG009"])
        self.assertEqual(ids("TRUNCATE TABLE t;"), ["PG010"])
        self.assertEqual(ids("UPDATE t SET x = 1;"), ["PG011"])
        self.assertEqual(ids("DELETE FROM t WHERE TRUE;"), ["PG011"])
        self.assertEqual(ids("DELETE FROM t WHERE id = 5;"), [])
        self.assertEqual(ids("SET lock_timeout = '2s'; ALTER TABLE t ADD COLUMN x int NOT NULL;"), ["PG012"])
        self.assertEqual(ids("SET lock_timeout = '2s'; ALTER TABLE t ALTER COLUMN x SET NOT NULL;"), ["PG013"])

    def test_validated_check_is_not_null_proof(self) -> None:
        sql = """
SET lock_timeout = '2s';
ALTER TABLE users ADD CONSTRAINT users_email_nn CHECK (email IS NOT NULL) NOT VALID;
ALTER TABLE users VALIDATE CONSTRAINT users_email_nn;
ALTER TABLE users ALTER COLUMN email SET NOT NULL;
"""
        self.assertEqual(ids(sql), [])

    def test_not_null_table_constraint_requires_not_valid(self) -> None:
        self.assertEqual(
            ids("SET lock_timeout = '2s'; ALTER TABLE t ADD CONSTRAINT t_nn NOT NULL c;"),
            ["PG002"],
        )
        self.assertEqual(
            ids("SET lock_timeout = '2s'; ALTER TABLE t ADD CONSTRAINT t_nn NOT NULL c NOT VALID;"),
            [],
        )

    def test_serial_and_stored_generated_columns_rewrite(self) -> None:
        self.assertEqual(ids("SET lock_timeout = '2s'; ALTER TABLE t ADD COLUMN seq SERIAL;"), ["PG007"])
        self.assertEqual(
            ids("SET lock_timeout = '2s'; ALTER TABLE t ADD COLUMN d int GENERATED ALWAYS AS (id * 2) STORED;"),
            ["PG007"],
        )

    def test_maintenance_rules(self) -> None:
        self.assertEqual(ids("REINDEX TABLE t;"), ["PG014"])
        self.assertEqual(ids("REINDEX TABLE CONCURRENTLY t;"), [])
        self.assertEqual(ids("VACUUM FULL t;"), ["PG015"])
        self.assertEqual(ids("VACUUM t;"), [])
        self.assertEqual(ids("CLUSTER t USING idx;"), ["PG015"])

    def test_fresh_table_is_exempt(self) -> None:
        sql = """
CREATE TABLE fresh (id bigint PRIMARY KEY, c text);
CREATE INDEX idx_fresh_c ON fresh (c);
ALTER TABLE fresh ADD COLUMN n int NOT NULL;
ALTER TABLE fresh ALTER COLUMN c SET NOT NULL;
ALTER TABLE fresh DROP COLUMN c;
"""
        self.assertEqual(ids(sql), [])

    def test_inline_suppression_requires_reason(self) -> None:
        with_reason = "-- pg-migration-skill: ignore-next-line PG001 reason: table is recreated nightly\nCREATE INDEX i ON t (c);"
        self.assertEqual(ids(with_reason), [])
        without_reason = "-- pg-migration-skill: ignore-next-line PG001\nCREATE INDEX i ON t (c);"
        self.assertEqual(ids(without_reason), ["PG001"])

    def test_assume_transaction_flags_concurrently(self) -> None:
        sql = "CREATE INDEX CONCURRENTLY i ON t (c);"
        self.assertEqual(ids(sql), [])
        self.assertEqual(ids(sql, assume_transaction=True), ["PG006"])

    def test_ignore_rules_argument(self) -> None:
        self.assertEqual(ids("DROP INDEX i;", ignore_rules=["PG004"]), [])


class AnalyzerCliTests(unittest.TestCase):
    def run_cli(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ANALYZER), *args],
            input=stdin, text=True, encoding="utf-8", capture_output=True,
        )

    def test_list_rules(self) -> None:
        proc = self.run_cli("--list-rules", "--format", "json")
        self.assertEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertEqual(data["version"], "0.3.0")
        self.assertEqual([r["rule_id"] for r in data["rules"]], [f"PG{i:03d}" for i in range(1, 16)])

    def test_directory_scan_and_sarif(self) -> None:
        proc = self.run_cli(str(ROOT / "evals" / "cases"), "--format", "json", "--fail-on", "never")
        self.assertEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertEqual(data["files_scanned"], 40)
        self.assertEqual(data["total_findings"], 34)
        self.assertFalse(data["safe"])
        proc = self.run_cli(str(ROOT / "evals" / "cases" / "10-drop-index.sql"), "--format", "sarif", "--fail-on", "never")
        sarif = json.loads(proc.stdout)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"][0]["tool"]["driver"]["rules"]), 15)
        self.assertEqual(sarif["runs"][0]["results"][0]["ruleId"], "PG004")

    def test_fail_on_thresholds_and_stdin(self) -> None:
        fixture = str(ROOT / "evals" / "cases" / "10-drop-index.sql")
        self.assertEqual(self.run_cli(fixture).returncode, 0)
        self.assertEqual(self.run_cli(fixture, "--fail-on", "high").returncode, 1)
        self.assertEqual(self.run_cli(fixture, "--fail-on", "never").returncode, 0)
        proc = self.run_cli("-", "--format", "json", stdin="CREATE INDEX i ON t (c);")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(json.loads(proc.stdout)["findings"][0]["rule_id"], "PG001")

    def test_config_ignore_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.json"
            cfg.write_text(json.dumps({"ignore": ["PG004"], "fail_on": "never"}), encoding="utf-8")
            fixture = str(ROOT / "evals" / "cases" / "10-drop-index.sql")
            proc = self.run_cli(fixture, "--config", str(cfg), "--format", "markdown")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("PASS: 0 findings.", proc.stdout)
            bad = Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(self.run_cli(fixture, "--config", str(bad)).returncode, 2)


if __name__ == "__main__":
    unittest.main()
