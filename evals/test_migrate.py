#!/usr/bin/env python3
"""Unit tests for the safe migration runner (no live PostgreSQL required)."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "pg-migration-skill" / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("migrate", SCRIPTS / "migrate.py")
assert spec and spec.loader
migrate = importlib.util.module_from_spec(spec)
sys.modules["migrate"] = migrate
spec.loader.exec_module(migrate)


class MigrateTests(unittest.TestCase):
    def test_local_host_allowlist(self) -> None:
        self.assertTrue(migrate.is_local_database_url("postgresql://u:p@localhost:5432/db"))
        self.assertTrue(migrate.is_local_database_url("postgresql://u:p@127.0.0.1:5432/db"))
        self.assertFalse(migrate.is_local_database_url("postgresql://u:p@db.example.com:5432/db"))
        self.assertFalse(migrate.is_local_database_url("mysql://localhost/db"))

    def test_transaction_policy(self) -> None:
        self.assertEqual(migrate.transaction_policy("SELECT 1;", "auto"), "transaction")
        self.assertEqual(
            migrate.transaction_policy("CREATE INDEX CONCURRENTLY i ON t (c);", "auto"),
            "no-transaction",
        )
        self.assertEqual(migrate.transaction_policy("BEGIN; SELECT 1; COMMIT;", "auto"), "self-managed")
        self.assertEqual(migrate.transaction_policy("SELECT 1;", "never"), "no-transaction")
        self.assertEqual(migrate.transaction_policy("SELECT 1;", "always"), "transaction")
        with self.assertRaises(ValueError):
            migrate.transaction_policy("CREATE INDEX CONCURRENTLY i ON t (c);", "always")

    def test_status_and_drift(self) -> None:
        applied = {"001.sql": "aaa", "002.sql": "old", "999.sql": "zzz"}
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "001.sql").write_text("SELECT 1;\n", encoding="utf-8")
            (d / "002.sql").write_text("SELECT 2;\n", encoding="utf-8")
            (d / "003.sql").write_text("SELECT 3;\n", encoding="utf-8")
            (d / "node_modules").mkdir()
            (d / "node_modules" / "skip.sql").write_text("DROP TABLE x;\n", encoding="utf-8")
            files = migrate.discover_migrations(d)
            self.assertEqual([f.filename for f in files], ["001.sql", "002.sql", "003.sql"])
            rows = {r["filename"]: r["state"] for r in migrate.build_status(files, applied)}
            self.assertEqual(rows["001.sql"], "drift")  # checksum differs from 'aaa'
            self.assertEqual(rows["002.sql"], "drift")
            self.assertEqual(rows["003.sql"], "pending")
            self.assertEqual(rows["999.sql"], "missing")
            self.assertTrue(migrate.has_drift(migrate.build_status(files, applied)))
            clean_applied = {"001.sql": files[0].checksum}
            self.assertFalse(migrate.has_drift(migrate.build_status(files, clean_applied)))

    def test_build_apply_script_contains_lock_transaction_and_checksum(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            p1 = d / "001.sql"
            p1.write_text("SELECT 1;\n", encoding="utf-8")
            p2 = d / "002.sql"
            p2.write_text("CREATE INDEX CONCURRENTLY i ON t (c);\n", encoding="utf-8")
            files = migrate.discover_migrations(d)
            script = migrate.build_apply_script(
                [(files[0], "transaction"), (files[1], "no-transaction")],
                {"000.sql": "abc123"},
            )
            self.assertIn("pg_advisory_lock(hashtext('pg_migration_skill'))", script)
            self.assertIn("pg_advisory_unlock(hashtext('pg_migration_skill'))", script)
            self.assertIn("BEGIN;", script)
            self.assertIn("COMMIT;", script)
            self.assertEqual(script.count("\\i '"), 2)
            self.assertIn("INSERT INTO pg_migration_skill_migrations", script)
            self.assertIn("drift detected for 000.sql", script)

    def test_psql_connection_redacts_password_and_decodes_it(self) -> None:
        conninfo, password = migrate._psql_connection(
            "postgresql://alice:p%40ss%3Aword@localhost:5432/app?sslmode=require"
        )
        self.assertEqual(password, "p@ss:word")
        self.assertEqual(conninfo, "postgresql://alice@localhost:5432/app?sslmode=require")
        self.assertNotIn("p%40ss", conninfo)
        self.assertNotIn("word", conninfo)
        self.assertEqual(migrate._psql_connection("postgres://u@127.0.0.1/db"), ("postgres://u@127.0.0.1/db", None))

    def test_psql_passes_password_only_via_environment(self) -> None:
        calls = []

        def fake_run(args, **kwargs):
            calls.append((args, kwargs))
            return subprocess.CompletedProcess(args, 0, "ok", "")

        url = "postgresql://alice:p%40ss%3Aword@localhost:5432/app?sslmode=require"
        with mock.patch.dict(os.environ, {"PATH": os.environ.get("PATH", "")}, clear=True), mock.patch.object(
            migrate.subprocess, "run", side_effect=fake_run
        ):
            proc = migrate._psql("/usr/bin/psql", url, "SELECT 1;", tuples=True)

        self.assertEqual(proc.returncode, 0)
        args, kwargs = calls[0]
        joined = " ".join(args)
        self.assertNotIn("p@ss", joined)
        self.assertNotIn("p%40ss", joined)
        self.assertNotIn("word", joined)
        self.assertIn("postgresql://alice@localhost:5432/app?sslmode=require", args)
        self.assertEqual(kwargs["env"]["PGPASSWORD"], "p@ss:word")
        self.assertIn("-A", args)
        self.assertIn("-t", args)

    def test_psql_without_url_password_leaves_environment_unchanged(self) -> None:
        calls = []

        def fake_run(args, **kwargs):
            calls.append((args, kwargs))
            return subprocess.CompletedProcess(args, 0, "", "")

        with mock.patch.dict(os.environ, {"PATH": os.environ.get("PATH", "")}, clear=True), mock.patch.object(
            migrate.subprocess, "run", side_effect=fake_run
        ):
            migrate._psql("/usr/bin/psql", "postgres://u@127.0.0.1:5432/db", "SELECT 1;")

        args, kwargs = calls[0]
        self.assertIn("postgres://u@127.0.0.1:5432/db", args)
        self.assertNotIn("PGPASSWORD", kwargs["env"])

    def test_remote_url_refused_without_allow_remote(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "migrate.py"), "status", "--dir", str(ROOT / "evals" / "cases"),
             "--database", "postgresql://u:p@db.example.com:5432/x"],
            text=True, encoding="utf-8", capture_output=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--allow-remote", proc.stderr)


if __name__ == "__main__":
    unittest.main()
