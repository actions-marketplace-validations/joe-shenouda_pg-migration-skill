#!/usr/bin/env python3
"""Validate SKILL.md frontmatter, size budget, references and zero-network gate.

Stdlib only. Used locally and by CI.
"""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "skills"
SKILL_DIR = SKILLS_DIR / "pg-migration-skill"
SKILL_MD = SKILL_DIR / "SKILL.md"
NETWORK_GATE = re.compile(r"(curl |wget |requests\.|urllib\.request|http\.client|fetch\()")
LOCAL_REF = re.compile(r"(?:scripts|references|assets)/[A-Za-z0-9._/-]+")


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not m:
        fail("SKILL.md is missing YAML frontmatter delimited by ---")
    raw = m.group(1)
    data: dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            fail(f"Unsupported frontmatter line: {line!r}")
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip()
    return data, raw


def main() -> int:
    if not SKILL_MD.is_file():
        fail(f"Missing {SKILL_MD}")

    text = SKILL_MD.read_text(encoding="utf-8")
    lines = text.splitlines()
    frontmatter, raw_frontmatter = parse_frontmatter(text)

    missing = {"name", "description"} - set(frontmatter)
    if missing:
        fail(f"Frontmatter missing keys: {sorted(missing)}")
    extra = set(frontmatter) - {"name", "description"}
    if extra:
        fail(f"Keep cross-agent frontmatter to name + description only; found {sorted(extra)}")

    name = frontmatter["name"]
    description = frontmatter["description"]
    if name != SKILL_DIR.name:
        fail(f"Skill name {name!r} must match folder {SKILL_DIR.name!r}")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        fail(f"Skill name must be kebab-case: {name!r}")
    if not description:
        fail("Description must not be empty")
    if len(description) > 1024:
        fail(f"Description is too long ({len(description)} chars; max 1024)")
    if len(raw_frontmatter) >= 600:
        fail(f"Frontmatter too long ({len(raw_frontmatter)} chars) - bloats startup context")
    if len(lines) >= 300:
        fail(f"SKILL.md is too long ({len(lines)} lines; keep under 300)")

    # Every local helper referenced by SKILL.md must exist.
    refs = sorted(set(LOCAL_REF.findall(text)))
    for ref in refs:
        if not (SKILL_DIR / ref).exists():
            fail(f"SKILL.md references a missing file: {ref}")

    # Zero-network gate over every file in skills/.
    scanned = 0
    for path in sorted(SKILLS_DIR.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            fail(f"Non-text file inside skills/: {path}")
        scanned += 1
        for lineno, line in enumerate(content.splitlines(), start=1):
            m = NETWORK_GATE.search(line)
            if m:
                fail(f"Network gate matched in {path.relative_to(ROOT)}:{lineno}: {m.group(0)!r}")

    footprint = len(f"name: {name}\ndescription: {description}")
    tokens = math.ceil(footprint / 4)
    print("SKILL.md frontmatter OK")
    print(f"Skill: {name} | lines: {len(lines)} | frontmatter chars: {len(raw_frontmatter)}")
    print(f"Startup footprint: ~{tokens} tokens (name + description only)")
    print(f"Local references verified: {len(refs)}")
    print(f"Security scan passed: {scanned} files in skills/, zero outbound network patterns")
    return 0


if __name__ == "__main__":
    sys.exit(main())
