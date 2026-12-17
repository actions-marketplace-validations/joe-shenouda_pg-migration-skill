#!/usr/bin/env python3
"""Deterministic tests for find_migrations.py using temporary directories."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "pg-migration-skill"
    / "scripts"
    / "find_migrations.py"
)

spec = importlib.util.spec_from_file_location("find_migrations", SCRIPT_PATH)
assert spec and spec.loader
find_migrations_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(find_migrations_mod)


class FindMigrationsTests(unittest.TestCase):
    def test_detects_prisma_and_drizzle_sorted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prisma_sql = root / "prisma" / "migrations" / "20260101_init" / "migration.sql"
            drizzle_sql = root / "drizzle" / "0001_users.sql"
            secret_sql = root / "prisma" / "migrations" / ".env.sql"

            for path in (prisma_sql, drizzle_sql, secret_sql):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("SELECT 1;\n", encoding="utf-8")

            result = find_migrations_mod.find_migrations(root)

            self.assertEqual(result["tools"], ["drizzle", "prisma"])
            self.assertEqual(result["count"], 2)
            self.assertEqual(
                result["migrations"],
                [
                    {"path": "drizzle/0001_users.sql", "tool": "drizzle"},
                    {
                        "path": "prisma/migrations/20260101_init/migration.sql",
                        "tool": "prisma",
                    },
                ],
            )

    def test_empty_project_returns_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = find_migrations_mod.find_migrations(Path(tmp))
            self.assertEqual(result["tools"], [])
            self.assertEqual(result["count"], 0)
            self.assertEqual(result["migrations"], [])


if __name__ == "__main__":
    unittest.main()
