"""Check repository Markdown links, status headers, archive/reference banners, and key paths."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SKIP_DIRS = {".venv", "node_modules", ".git", ".tmp-military", "dist", "build"}
LINK_RE = re.compile(r"(!?)\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"```.*?```", re.S)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")

GENERATED_DOCS = {"term20-profile-audit.md"}
ACTIVE_DOC_EXEMPT = {"README.md"} | GENERATED_DOCS

KEY_PATHS = [
    "backend/app/data/dataset.json",
    "backend/app/data/central.json",
    "backend/app/data/vocabulary.json",
    "docs/README.md",
    "docs/status.md",
    "docs/roadmap.md",
    "docs/deployment.md",
    "docs/launch-checklist.md",
    "docs/glossary.md",
    "docs/adr/README.md",
    "docs/term20-current.json",
    "docs/term20-profile-audit.md",
    "docs/temporal-model.sql",
    "docs/archive/README.md",
    "docs/reference/国务院组织结构与下属机构分类.md",
]


def iter_markdown() -> list[Path]:
    files = []
    for path in ROOT.rglob("*.md"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def strip_code(text: str) -> str:
    text = FENCE_RE.sub("", text)
    return INLINE_CODE_RE.sub("", text)


def check_links(path: Path, text: str) -> list[str]:
    issues: list[str] = []
    for match in LINK_RE.finditer(strip_code(text)):
        target = match.group(2).strip()
        if not target or target.startswith(("http://", "https://", "mailto:", "#", "data:", "tel:", "javascript:")):
            continue
        core = target[1:-1] if target.startswith("<") and target.endswith(">") else target
        path_part = core.split("#", 1)[0].strip()
        if not path_part or path_part.startswith("/"):
            continue
        dest = (path.parent / unquote(path_part)).resolve()
        if not dest.exists():
            issues.append(f"broken link in {path.relative_to(ROOT)}: {match.group(0)[:160]}")
    return issues


def check_headers(path: Path, text: str) -> list[str]:
    issues: list[str] = []
    head = "\n".join(text.splitlines()[:25])
    rel = path.relative_to(ROOT)

    if path.parent == DOCS and path.suffix == ".md":
        if path.name in GENERATED_DOCS:
            if "本文件由脚本生成" not in head or "禁止手改" not in head:
                issues.append(f"generated doc missing generated marker: {rel}")
            return issues
        if path.name in ACTIVE_DOC_EXEMPT:
            return issues
        if "**状态**" not in head:
            issues.append(f"active doc missing **状态** header: {rel}")
        if "**审阅日期**" not in head:
            issues.append(f"active doc missing **审阅日期** header: {rel}")

    if path.parent == DOCS / "archive" and path.name != "README.md":
        if "**状态**：归档" not in head:
            issues.append(f"archive doc missing archive banner: {rel}")

    if path.parent == DOCS / "reference":
        if "**状态**：专题参考" not in head:
            issues.append(f"reference doc missing reference banner: {rel}")

    if path.parent == DOCS / "adr" and path.name != "README.md":
        if "**状态**" not in head or "**日期**" not in head:
            issues.append(f"ADR missing 状态/日期 header: {rel}")

    return issues


def check_key_paths() -> list[str]:
    issues = []
    for rel in KEY_PATHS:
        if not (ROOT / rel).exists():
            issues.append(f"missing key path: {rel}")
    return issues


def main() -> int:
    files = iter_markdown()
    issues: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        issues.extend(check_links(path, text))
        issues.extend(check_headers(path, text))
    issues.extend(check_key_paths())

    if issues:
        print(f"documentation issues: {len(issues)}")
        for item in issues:
            print(f" - {item}")
        return 1
    print(
        f"documentation checks passed: {len(files)} markdown files, "
        f"{len(KEY_PATHS)} key paths, links/headers/banners ok"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
