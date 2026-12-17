import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const sourceDir = path.resolve(here, "..", "..", "skills", "pg-migration-skill", "scripts");
const outDir = path.resolve(here, "..", "dist");
const scripts = ["analyze_migration.py", "rewrite_migration.py", "migrate.py", "find_migrations.py"];

mkdirSync(outDir, { recursive: true });
for (const name of scripts) {
  const source = path.join(sourceDir, name);
  if (!existsSync(source)) {
    throw new Error("Cannot bundle " + name + "; source not found: " + source);
  }
  const destination = path.join(outDir, name);
  copyFileSync(source, destination);
  process.stdout.write("[build] bundled " + name + " -> " + path.relative(process.cwd(), destination) + "\n");
}
