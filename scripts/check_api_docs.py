"""Compare FastAPI routes with the endpoint tables in docs/api.md.

Default mode reports differences and exits 0 (warning only). Use --strict to exit 1.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_API = ROOT / "docs" / "api.md"
PREFIX = "/api/v1"
# Framework or non-/api/v1 routes documented in prose rather than the endpoint tables.
IGNORED_ROUTES = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc", "/", "/healthz"}
TABLE_ROW_RE = re.compile(r"^\|\s*(GET|POST|PUT|DELETE|PATCH)\s*\|\s*`([^`]+)`\s*\|", re.I)


def load_app_routes() -> set[tuple[str, str]]:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import app  # type: ignore

    routes: set[tuple[str, str]] = set()
    for path, operations in app.openapi().get("paths", {}).items():
        if path in IGNORED_ROUTES or not path.startswith(PREFIX + "/"):
            continue
        rel = path[len(PREFIX):]
        for method in operations:
            upper = method.upper()
            if upper in {"GET", "POST", "PUT", "DELETE", "PATCH"}:
                routes.add((upper, rel))
    return routes


def load_doc_routes() -> set[tuple[str, str]]:
    routes: set[tuple[str, str]] = set()
    for line in DOCS_API.read_text(encoding="utf-8").splitlines():
        match = TABLE_ROW_RE.match(line)
        if not match:
            continue
        method = match.group(1).upper()
        raw_path = match.group(2).split("?", 1)[0].strip()
        if not raw_path.startswith("/"):
            continue
        routes.add((method, raw_path))
    return routes


def normalize_path(path: str) -> list[str]:
    return [segment for segment in path.strip("/").split("/") if segment != ""]


def matches(doc_path: str, app_path: str) -> bool:
    doc_segments = normalize_path(doc_path)
    app_segments = normalize_path(app_path)
    if len(doc_segments) != len(app_segments):
        return False
    for doc, actual in zip(doc_segments, app_segments):
        doc_param = doc.startswith("{") and doc.endswith("}")
        app_param = actual.startswith("{") and actual.endswith("}")
        if doc_param and app_param:
            continue
        if doc_param or app_param:
            # Path parameter names may differ, and constrained actions may appear
            # as a parameter in the router while documented as literal values.
            continue
        if doc != actual:
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="exit 1 when differences are found")
    args = parser.parse_args()

    app_routes = load_app_routes()
    doc_routes = load_doc_routes()

    missing_in_docs = sorted(
        (method, path)
        for method, path in app_routes
        if not any(method == dm and matches(dp, path) for dm, dp in doc_routes)
    )
    stale_in_docs = sorted(
        (method, path)
        for method, path in doc_routes
        if not any(method == am and matches(path, ap) for am, ap in app_routes)
    )

    if missing_in_docs or stale_in_docs:
        print(
            f"API docs differences: {len(missing_in_docs)} app route(s) missing in docs, "
            f"{len(stale_in_docs)} documented route(s) not in app"
        )
        for method, path in missing_in_docs:
            print(f" - missing in api.md: {method} {path}")
        for method, path in stale_in_docs:
            print(f" - not in app: {method} {path}")
        return 1 if args.strict else 0
    print(
        f"API docs route check passed: {len(app_routes)} app routes, "
        f"{len(doc_routes)} documented routes"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
