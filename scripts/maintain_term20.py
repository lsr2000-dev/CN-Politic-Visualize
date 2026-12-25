"""Manage bounded supplements through a staged, reproducible central rebuild."""
from __future__ import annotations

import argparse
import ast
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from pprint import pformat
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

if __package__:
    from .atomic_json import write_bytes_atomic, write_json_atomic
else:
    from atomic_json import write_bytes_atomic, write_json_atomic

ROOT = Path(__file__).resolve().parents[1]
SEED = "scripts/central_seed.py"
CENTRAL = "backend/app/data/central.json"
DATA = "backend/app/data/dataset.json"
FILES = (SEED, CENTRAL, DATA)
START = b"# BEGIN TERM20 SUPPLEMENTS"
END = b"# END TERM20 SUPPLEMENTS"
SECTIONS = ("organization_changes", "organization_relations", "successions", "resume_entries",
            "position_changes", "committee_terms", "committee_actions", "field_evidence", "source_entries")
COMMON = {"id", "source_id", "locator", "verified"}
FIELDS = {
    "source_entries": {"publisher", "title", "url", "published_at", "retrieved_at", "source_type"},
    "field_evidence": {"subject", "subject_id", "field", "value", "stance", "supersedes", "reason"},
    "committee_terms": {"organization_id", "ordinal", "start_date", "end_date", "end_source_id"},
    "committee_actions": {"term_id", "mandate_id", "kind", "effective_on", "role", "reason",
                          "officer_id", "replaces_id"},
    "organization_changes": {"organization_id", "kind", "effective_on", "fields"},
    "position_changes": {"position_id", "kind", "effective_on", "fields"},
    "organization_relations": {"from_org", "to_org", "scope", "kind", "start_date", "end_date",
                               "start_basis"},
    "successions": {"from_org", "to_org", "scope", "effective_on", "kind", "change_id"},
    "resume_entries": {"officer_id", "organization_id", "reported_text", "kind", "start_date",
                       "end_date", "start_precision", "end_precision", "end_state", "school",
                       "program", "degree", "education_level", "in_service", "rank_system", "rank_code",
                       "tenure_ids", "mapping", "unmapped_text"},
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_seed(raw):
    require(raw.count(START) == raw.count(END) == 1, "missing supplement markers")
    before, rest = raw.split(START)
    body, after = rest.split(END)
    literal = body.decode().strip().removeprefix("TERM20_FACTS = ")
    facts = ast.literal_eval(literal)
    facts.setdefault("source_entries", [])
    return before + START, facts, END + after


def render(raw, facts):
    head, _, tail = read_seed(raw)
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    # Render only JSON values as Python literals. Never insert raw patch text.
    # Preserve the original bytes of seeds predating the optional registry.
    payload = {k: v for k, v in facts.items() if k != "source_entries" or v}
    text = "TERM20_FACTS = " + pformat(payload, sort_dicts=False, width=95)
    return head + newline + text.encode().replace(b"\n", newline) + newline + tail


def rows(facts):
    require(set(facts) == set(SECTIONS), "use export to obtain all supplement sections")
    index = {}
    for section, records in facts.items():
        require(isinstance(records, list), f"invalid section: {section}")
        for r in records:
            require(isinstance(r, dict) and set(r) <= COMMON | FIELDS[section], "unknown field")
            require(type(r["source_id"]) is int and isinstance(r["id"], str) and r["id"].strip(),
                    "invalid source or fact ID")
            require(r["id"] not in index, "duplicate supplement ID")
            index[r["id"]] = (section, r)
    return index


def diff(original, updated):
    a, b = rows(original), rows(updated)
    result = []
    for key in sorted(a.keys() | b.keys()):
        if key in a and key in b:
            require(a[key][0] == b[key][0], f"changed fact type: {key}")
        if json.dumps(a.get(key), sort_keys=True) != json.dumps(b.get(key), sort_keys=True):
            result.append({"id": key, "before": a.get(key), "after": b.get(key)})
    return result


def digest(files):
    return {k: sha256(v).hexdigest() for k, v in files.items()}


def snapshot(root):
    return {k: (root / k).read_bytes() for k in FILES}


@contextmanager
def staging(root):
    scratch = root / ".scrape"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="term20-", dir=scratch) as folder:
        target = Path(folder)
        for name in (*FILES, "backend/app/data/vocabulary.json", "scripts/central_committee_roster.json"):
            (target / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(root / name, target / name)
        for name in ("atomic_json", "provincial_seed", "build_central", "import_central_officers",
                     "validate_all", "validate_schema", "validate_central", "validate_dataset", "validate_profiles"):
            shutil.copyfile(root / f"scripts/{name}.py", target / f"scripts/{name}.py")
        shutil.copytree(root / "backend/app/temporal", target / "backend/app/temporal",
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "backend/app/__init__.py", target / "backend/app/__init__.py")
        (target / "infra/initdb").mkdir(parents=True)
        yield target


def candidate(root, old, facts):
    with staging(root) as stage:
        write_bytes_atomic(stage / SEED, render(old[SEED], facts))
        for command in ("build_central", "import_central_officers", "validate_all"):
            proc = subprocess.run([sys.executable, "-X", "utf8", f"scripts/{command}.py"], cwd=stage,
                                  capture_output=True, encoding="utf-8", errors="replace")
            require(proc.returncode == 0, (proc.stdout + proc.stderr)[-1600:])
        result = snapshot(stage)
        for file in (DATA, CENTRAL):
            left, right = json.loads(old[file]), json.loads(result[file])
            key = "term20_sources" if file == CENTRAL else "sources"
            for obj in (left, right):
                obj[key] = [s for s in obj[key] if "term20_registry_id" not in s]
            if file == CENTRAL:
                left.pop("term20_facts")
                right.pop("term20_facts")
            else:
                for section in SECTIONS:
                    left["temporal"].pop(section, None)
                    right["temporal"].pop(section, None)
            require(left == right, f"rebuild changes unrelated data: {file}")
        return result


def process(root, action, request, *, expected_result=None, record_receipt=None):
    old = snapshot(root)
    _, current, _ = read_seed(old[SEED])
    require(request["base"] == digest(old), "snapshot changed, export again")
    facts = dict(request["facts"])
    facts.setdefault("source_entries", [])
    changes = diff(current, facts)
    if action != "rollback":
        registered = current["source_entries"]
        require(json.dumps(facts["source_entries"][:len(registered)], sort_keys=True) ==
                json.dumps(registered, sort_keys=True), "source registry is append-only")
        prior = current["field_evidence"]
        require(json.dumps(facts["field_evidence"][:len(prior)], sort_keys=True) ==
                json.dumps(prior, sort_keys=True),
                "field evidence is append-only; add a correction or withdrawal")
    if not changes:
        return {"changes": []}
    new = candidate(root, old, facts)
    report = {"changes": changes, "result": digest(new)}
    if action == "preview":
        return report
    require(action in ("apply", "rollback"), "unknown operation")
    if expected_result is not None:
        require(report["result"] == expected_result, "reviewed build changed, preview again")
    if action == "rollback":
        require(report["result"] == request["restore"], "rebuild would not restore original bytes")
    archive = root / ".scrape/term20-history"
    archive.mkdir(exist_ok=True, parents=True)
    receipt = archive / f"{uuid4().hex}.json"
    lock = archive / "publish.lock"
    with lock.open("x"):
        pass
    try:
        require(snapshot(root) == old, "concurrent changes detected")
        write_json_atomic(receipt, {"base": digest(new), "facts": current, "restore": digest(old)})
        written = []
        try:
            for name in FILES:  # dataset is the sole runtime publication point
                write_bytes_atomic(root / name, new[name])
                written.append(name)
            if record_receipt:
                record_receipt(receipt.name)
        except BaseException:
            for name in reversed(written):
                write_bytes_atomic(root / name, old[name])
            raise
    finally:
        lock.unlink(missing_ok=True)
    report["receipt"] = str(receipt)
    return report


def export(root):
    files = snapshot(root)
    return {"base": digest(files), "facts": read_seed(files[SEED])[1]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "preview", "apply", "rollback"))
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "export":
            with args.file.open("x", encoding="utf-8") as f:
                json.dump(export(ROOT), f, ensure_ascii=False, indent=2)
            return
        request = json.loads(args.file.read_bytes())
        print(json.dumps(process(ROOT, args.action, request), ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
