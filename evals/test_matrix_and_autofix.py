"""Unit tests for Lock-Hazard Matrix, HTML Safety Dashboard, and upgraded Auto-Fix Rewriter."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "pg-migration-skill" / "scripts"
ANALYZE = SCRIPTS / "analyze_migration.py"
REWRITE = SCRIPTS / "rewrite_migration.py"


class MatrixAndAutoFixTests(unittest.TestCase):
    def test_matrix_and_html_formats(self) -> None:
        sql = (
            "CREATE INDEX idx_orders_user ON orders (user_id);\n"
            "ALTER TABLE orders ALTER COLUMN amount TYPE bigint;\n"
        )
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "001_hazards.sql"
            f.write_text(sql, encoding="utf-8")

            p_mat = subprocess.run([sys.executable, str(ANALYZE), str(f), "--format", "matrix", "--fail-on", "never"], capture_output=True, text=True)
            self.assertEqual(p_mat.returncode, 0, p_mat.stderr)
            self.assertIn("Lock-Hazard & Table-Rewrite Impact Matrix", p_mat.stdout)
            self.assertIn("PG001", p_mat.stdout)
            self.assertIn("PG003", p_mat.stdout)
            self.assertIn("Expand -> Backfill -> Contract", p_mat.stdout)

            p_html = subprocess.run([sys.executable, str(ANALYZE), str(f), "--format", "html", "--fail-on", "never"], capture_output=True, text=True)
            self.assertEqual(p_html.returncode, 0, p_html.stderr)
            self.assertIn("<!doctype html>", p_html.stdout)
            self.assertIn("Lock-Hazard Safety Dashboard", p_html.stdout)
            self.assertIn("REWRITE", p_html.stdout)

    def test_rewriter_pg014_statement_timeout_and_phase2_followup(self) -> None:
        sql = (
            "REINDEX INDEX idx_users_email;\n"
            "ALTER TABLE orders ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id);\n"
            "ALTER TABLE orders ADD CONSTRAINT chk_positive CHECK (total > 0);\n"
        )
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "002_unsafe.sql"
            followup_path = Path(td) / "003_validate.sql"
            f.write_text(sql, encoding="utf-8")

            p = subprocess.run(
                [
                    sys.executable, str(REWRITE), str(f),
                    "--statement-timeout", "30s",
                    "--emit-followup", str(followup_path),
                    "--format", "json",
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            data = json.loads(p.stdout)
            self.assertTrue(data["safe"])
            self.assertTrue(data["followup_written"])
            self.assertIn("REINDEX INDEX CONCURRENTLY idx_users_email;", data["rewritten_sql"])
            self.assertIn("SET lock_timeout = '2s';", data["rewritten_sql"])
            self.assertIn("SET statement_timeout = '30s';", data["rewritten_sql"])
            self.assertIn("ALTER TABLE orders VALIDATE CONSTRAINT fk_orders_user;", data["followup_sql"])
            self.assertIn("ALTER TABLE orders VALIDATE CONSTRAINT chk_positive;", data["followup_sql"])
            self.assertTrue(followup_path.is_file())
            self.assertIn("VALIDATE CONSTRAINT chk_positive", followup_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
