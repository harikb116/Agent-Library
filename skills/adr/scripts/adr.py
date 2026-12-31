#!/usr/bin/env python3
"""Create, accept and check decision records in docs/decisions/.

    adr.py new TITLE [--supersedes ADR-004] [--change NAME]
    adr.py accept ADR-014 --by WHO
    adr.py check

All take --project PATH (default: the current folder). `check` writes docs/decisions/README.md and exits 1 on errors.
"""
import argparse
import datetime
import pathlib
import re
import sys

STATUSES = ["proposed", "accepted", "deferred", "superseded"]
TEMPLATE = """---
id: {id}
title: {title}
status: proposed
decided_by:
date: {date}
{extra}---

## Need
<what forces a decision, with the requirement or measurement>

## Options
| Option | For | Against |
|---|---|---|
| <one> | | |
| <two> | | |

## Decision
<what will be done, then why>

## Consequences
- <what gets harder, what must be done now, when to look again>

## Sources
- <link> (read {date}): <the fact taken from it>
"""


def folder(project):
    return project / "docs/decisions"


def load(project, errors):
    records = []
    for path in sorted(folder(project).glob("ADR-*.md")):
        match = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), flags=re.S)
        if not match:
            errors.append(f"{path.name} has no header")
            continue
        fields = dict(re.findall(r"^([a-z_]+):[ \t]*(.*?)[ \t]*$", match[1], flags=re.M))
        fields.update(file=path.name, body=match[2])
        records.append(fields)
    return records


def items(value, sep=","):
    return [v.strip() for v in (value or "").split(sep) if v.strip()]


def check_structure(records, errors, warnings):
    ids = [r.get("id", "") for r in records]
    for name in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"{name} is used by more than one record")
    by_id = {r.get("id"): r for r in records}
    for r in records:
        name, status = r["file"], r.get("status")
        for key in ("id", "title", "status", "date"):
            if not r.get(key):
                errors.append(f"{name} has no {key}")
        if r.get("id") and not re.match(re.escape(r["id"]) + r"\b", name):
            errors.append(f"{name} does not start with its id {r['id']}")
        if status and status not in STATUSES:
            errors.append(f"{name}: unknown status {status}")
        if status == "accepted" and not r.get("decided_by"):
            errors.append(f"{name} is accepted but does not say who decided")
        if status == "deferred" and not r.get("decide_before"):
            errors.append(f"{name} is deferred without decide_before")
        for section in ("Need", "Options", "Decision", "Consequences"):
            if not re.search(rf"^## {section}\s*\n+(?!## )\S", r["body"], flags=re.M):
                (warnings if status in ("deferred", "superseded") else errors).append(f"{name}: {section} is missing or empty")
        if re.search(r"^(?:- |\| )?<[a-z][^<>\n]*>", r["body"], flags=re.M):
            errors.append(f"{name} still contains template text")
        for word in sorted(set(re.findall(r"\b(?:TODO|TBD|FIXME)\b", r["body"]))):
            errors.append(f"{name} contains {word}")
        for old in items(r.get("supersedes")):
            if old not in by_id:
                errors.append(f"{name} supersedes {old}, which does not exist")
            elif status == "accepted" and by_id[old].get("status") != "superseded":
                errors.append(f"{name} supersedes {old}, but {old} is still {by_id[old].get('status')}")
        for new in items(r.get("superseded_by")):
            if new not in by_id:
                errors.append(f"{name} is superseded by {new}, which does not exist")


def write_index(project, records):
    def row(r):
        note = {"deferred": f", before `{r.get('decide_before')}`", "superseded": f" by {r['superseded_by']}"
                if r.get("superseded_by") else ""}.get(r.get("status"), "")
        return (f"| [{r.get('id')}]({r['file']}) | {r.get('title')} | {r.get('status')}{note} | {r.get('decided_by') or ''} "
                f"| {r.get('date') or ''} | {r.get('blueprint') or ''} |")
    text = ("# Decisions\n\nWritten by a script; do not edit. One file for each decision. To change an accepted one, add a new record\n"
            "that supersedes it.\n\n| | Decision | Status | Decided by | Date | Blueprint |\n|---|---|---|---|---|---|\n")
    folder(project).mkdir(parents=True, exist_ok=True)
    (folder(project) / "README.md").write_text(text + "".join(row(r) + "\n" for r in records), encoding="utf-8")


def set_fields(path, **fields):
    text = path.read_text(encoding="utf-8")
    head, rest = text[4:].split("\n---\n", 1)
    for key, value in fields.items():
        line = f"{key}: {value}"
        head, n = re.subn(rf"^{key}:.*$", lambda _: line, head, count=1, flags=re.M)
        if not n:
            head += "\n" + line
    path.write_text(f"---\n{head}\n---\n{rest}", encoding="utf-8")


def find(records, wanted):
    for r in records:
        if r.get("id") == wanted:
            return r
    sys.exit(f"There is no {wanted}.")


def new(args):
    records = load(args.project, [])
    extra = ""
    for old in items(args.supersedes):
        if find(records, old).get("status") == "superseded":
            sys.exit(f"{old} is already superseded by {find(records, old).get('superseded_by') or 'another record'}.")
    if args.supersedes:
        extra += f"supersedes: {', '.join(items(args.supersedes))}\n"
    if args.change:
        extra += f"change: {args.change}\n"
    # Counted from the file names, so that a file with a damaged header is never overwritten.
    used = [int(m[1]) for p in folder(args.project).glob("ADR-*.md") if (m := re.match(r"ADR-(\d+)", p.name))]
    name = f"ADR-{max(used, default=0) + 1:03d}"
    slug = "-".join(re.findall(r"[a-z0-9]+", args.title.lower())[:7])
    path = folder(args.project) / f"{name}{'-' + slug if slug else ''}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.format(id=name, title=args.title, date=datetime.date.today(), extra=extra), encoding="utf-8")
    print(path)


def accept(args):
    records = load(args.project, [])
    record = find(records, args.id)
    if record.get("status") not in ("proposed", "deferred"):
        sys.exit(f"{args.id} is {record.get('status')}; add a new record instead.")
    today = str(datetime.date.today())
    trial, errors = dict(record, status="accepted", decided_by=args.by, date=today, supersedes=""), []
    check_structure([trial], errors, [])
    if errors:
        sys.exit("Nothing was changed:\n- " + "\n- ".join(errors))
    old = [find(records, name) for name in items(record.get("supersedes"))]
    set_fields(folder(args.project) / record["file"], status="accepted", decided_by=args.by, date=today)
    for r in old:
        set_fields(folder(args.project) / r["file"], status="superseded", superseded_by=args.id, date=today)
    write_index(args.project, load(args.project, []))
    print(f"{args.id} is accepted" + (f"; superseded: {', '.join(r['id'] for r in old)}" if old else ""))


def check(args):
    errors, warnings = [], []
    records = load(args.project, errors)
    check_structure(records, errors, warnings)
    warnings += [f"{r['file']} waits for a decision: {r.get('title')}" for r in records if r.get("status") == "proposed"]
    write_index(args.project, records)
    for label, found in (("ERROR", errors), ("warning", warnings)):
        for line in found:
            print(f"{label}: {line}")
    print(f"{len(records)} records: {len(errors)} errors, {len(warnings)} warnings")
    sys.exit(bool(errors))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True, metavar="command")
    for name, run in (("new", new), ("accept", accept), ("check", check)):
        p = sub.add_parser(name)
        p.add_argument("--project", type=lambda v: pathlib.Path(v).expanduser().resolve(), default=pathlib.Path.cwd())
        p.set_defaults(run=run)
        if name == "new":
            p.add_argument("title")
            p.add_argument("--supersedes")
            p.add_argument("--change")
        if name == "accept":
            p.add_argument("id")
            p.add_argument("--by", required=True)
    args = ap.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
