import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const source = path.resolve(here, "..", "..", "skills", "pg-migration-skill", "scripts", "analyze_migration.py");
const outDir = path.resolve(here, "..", "dist");
const destination = path.join(outDir, "analyze_migration.py");

if (!existsSync(source)) {
  throw new Error(`Cannot bundle analyzer; source not found: ${source}`);
}
mkdirSync(outDir, { recursive: true });
copyFileSync(source, destination);
process.stdout.write(`[build] bundled analyzer -> ${path.relative(process.cwd(), destination)}\n`);
