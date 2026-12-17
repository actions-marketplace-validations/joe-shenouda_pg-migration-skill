#!/usr/bin/env python3
"""Tests for the deterministic rewriter."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "pg-migration-skill" / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("rewrite_migration", SCRIPTS / "rewrite_migration.py")
assert spec and spec.loader
rewriter = importlib.util.module_from_spec(spec)
sys.modules["rewrite_migration"] = rewriter
spec.loader.exec_module(rewriter)


class RewriterTests(unittest.TestCase):
    def test_unsafe_example_becomes_clean(self) -> None:
        sql = "CREATE INDEX idx_orders_user_id ON orders (user_id);\nALTER TABLE orders ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id);\n"
        result = rewriter.rewrite_sql(sql)
        self.assertTrue(result["changed"])
        self.assertEqual(result["remaining_count"], 0)
        self.assertTrue(result["safe"])
        fixed = result["rewritten_sql"]
        self.assertIn("SET lock_timeout = '2s';", fixed)
        self.assertIn("CREATE INDEX CONCURRENTLY idx_orders_user_id", fixed)
        self.assertIn("NOT VALID;", fixed)

    def test_multiple_constraints_both_get_not_valid(self) -> None:
        sql = "ALTER TABLE s ADD CONSTRAINT c1 CHECK (x > 0), ADD CONSTRAINT c2 FOREIGN KEY (y) REFERENCES t(id);"
        result = rewriter.rewrite_sql(sql)
        self.assertEqual(result["rewritten_sql"].count("NOT VALID"), 2)
        self.assertEqual(result["remaining_count"], 0)

    def test_unfixable_transaction_concurrently_remains(self) -> None:
        sql = "BEGIN;\nCREATE INDEX CONCURRENTLY i ON t (c);\nCOMMIT;\n"
        result = rewriter.rewrite_sql(sql)
        self.assertFalse(result["safe"])
        self.assertEqual([f["rule_id"] for f in result["remaining_findings"]], ["PG006"])
        self.assertFalse(result["changed"])

    def test_no_alter_means_no_timeout_header(self) -> None:
        sql = "CREATE INDEX i ON t (c);\n"
        result = rewriter.rewrite_sql(sql)
        self.assertNotIn("lock_timeout", result["rewritten_sql"])
        self.assertIn("CONCURRENTLY", result["rewritten_sql"])


if __name__ == "__main__":
    unittest.main()
