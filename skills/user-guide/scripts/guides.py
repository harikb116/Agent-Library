#!/usr/bin/env python3
"""Index and check the user guides in docs/guides/.

    guides.py check                 missing, outdated and broken guides; writes README.md; exits 1 on errors
    guides.py checked GUIDE...      note that these guides were followed and are right today;
                                    --change NAME if the change they describe is not archived yet

Both take --project PATH (default: the current folder) and --dir PATH (default: docs/guides).
"""
import argparse
import datetime
import hashlib
import pathlib
import re
import sys
import urllib.parse


def requirements(project, change=None):
    """{capability/Requirement name: {fingerprints}} from the specs and the changes not archived yet.

    With change, only from that change; with change="none", only from the specs. Also returns the names in the specs."""
    root, found, current = project / "openspec", {}, set()
    paths = [(p, True) for p in (root / "specs").glob("*/spec.md")]
    paths += [(p, False) for p in (root / "changes").glob("*/specs/*/spec.md") if p.parts[-4] != "archive"]
    if change:
        paths = [(p, c) for p, c in paths if (c if change == "none" else not c and p.parts[-4] == change)]
    for path, is_current in paths:
        operation = "ADDED"
        for block in re.split(r"(?=^##+ (?:Requirement:|(?:ADDED|MODIFIED|REMOVED|RENAMED) Requirements))", path.read_text(encoding="utf-8"), flags=re.M):
            section = re.match(r"## (ADDED|MODIFIED|REMOVED|RENAMED) Requirements", block)
            if section:
                operation = section[1]
            name = re.match(r"### Requirement: *(.+?) *$", block, flags=re.M)
            if name and operation in ("ADDED", "MODIFIED"):
                key = f"{path.parent.name}/{name[1]}"
                digest = hashlib.sha256(" ".join(block.split()).encode()).hexdigest()[:8]
                found.setdefault(key, set()).add(digest)
                if is_current:
                    current.add(key)
    return found, current


def load(path):
    match = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), flags=re.S)
    if not match:
        return None
    fields = dict(re.findall(r"^([a-z_]+):[ \t]*(.*?)[ \t]*$", match[1], flags=re.M))
    return dict(fields, body=match[2], covers=[c.strip() for c in fields.get("covers", "").split(";") if c.strip()])


def check(args):
    errors, warnings, rows = [], [], []
    found, current = requirements(args.project)
    explained = set()
    for path in sorted(p for p in args.dir.rglob("*.md") if p.name != "README.md"):
        name, guide = path.relative_to(args.dir).as_posix(), load(path)
        if not guide:
            errors.append(f"{name} has no header")
            continue
        for key in ("title", "reader"):
            if not guide.get(key):
                errors.append(f"{name} has no {key}")
        body = re.sub(r"^(```|~~~).*?^\1", "", guide["body"], flags=re.S | re.M)
        body = re.sub(r"`[^`\n]*`", "", body)
        for mark, target in re.findall(r"(!?)\[[^\]]*\]\(<?([^)>\s]+)", body):
            if re.match(r"[a-z][a-z0-9+.-]*:|#|/", target):
                continue
            if not (path.parent / urllib.parse.unquote(target.split("#")[0])).exists():
                errors.append(f"{name}: {'picture' if mark else 'link'} {target} does not exist")
        if re.search(r"!\[\s*\]\(", body):
            warnings.append(f"{name} has a picture without a description")
        for word in sorted(set(re.findall(r"\b(?:TODO|TBD|FIXME)\b", body))):
            errors.append(f"{name} contains {word}")
        seen = dict(p.rsplit("=", 1) for p in guide.get("seen", "").split("; ") if "=" in p)
        for item in guide["covers"]:
            explained.add(item)
            if item not in found:
                errors.append(f'{name} covers "{item}", which is in no spec; it was removed or renamed')
            elif guide.get("checked") and seen.get(item) not in found[item]:
                warnings.append(f'{name} is outdated: "{item}" changed since {guide["checked"]}')
        if not guide.get("checked"):
            warnings.append(f"{name} was never followed from start to finish")
        rows.append((guide.get("reader", ""), guide.get("title", ""), name, guide.get("checked") or "no"))

    capabilities = {}
    for item in current:
        capabilities.setdefault(item.split("/")[0], []).append(item)
    for capability, names in sorted(capabilities.items()):
        if not explained & set(names):
            warnings.append(f"no guide explains anything of {capability} ({len(names)} requirements); fine if nobody uses it directly")

    text = "# Guides\n\nWritten by a script; do not edit.\n"
    for reader in sorted({r[0] for r in rows}):
        text += f"\n## For {reader or 'unknown readers'}\n\n| Guide | Last checked |\n|---|---|\n"
        text += "".join(f"| [{title}](<{name}>) | {when} |\n" for who, title, name, when in rows if who == reader)
    args.dir.mkdir(parents=True, exist_ok=True)
    (args.dir / "README.md").write_text(text, encoding="utf-8")
    for label, lines in (("ERROR", errors), ("warning", warnings)):
        for line in lines:
            print(f"{label}: {line}")
    print(f"{len(rows)} guides: {len(errors)} errors, {len(warnings)} warnings")
    sys.exit(bool(errors))


def checked(args):
    found, _ = requirements(args.project)
    for given in args.guides:
        path = next((p for p in (pathlib.Path(given), args.project / given, args.dir / given) if p.is_file()), None)
        guide = load(path) if path else None
        if not guide:
            sys.exit(f"{given} is not a guide with a header")
        seen = []
        for item in guide["covers"]:
            versions = found.get(item)
            if not versions:
                sys.exit(f'{given} covers "{item}", which is in no spec')
            if len(versions) > 1 and not args.change:
                sys.exit(f'"{item}" is being changed. Say which version you followed: --change NAME, or --change none')
            if len(versions) > 1:
                versions = requirements(args.project, args.change)[0].get(item) \
                    or requirements(args.project, "none")[0].get(item) or versions
            seen.append(f"{item}={sorted(versions)[0]}")
        head, rest = path.read_text(encoding="utf-8")[4:].split("\n---\n", 1)
        lines = [l for l in head.splitlines() if not re.match(r"(checked|seen):", l)]
        lines += [f"checked: {datetime.date.today()}"] + ([f"seen: {'; '.join(seen)}"] if seen else [])
        path.write_text("---\n" + "\n".join(lines) + f"\n---\n{rest}", encoding="utf-8")
        print(f"{given}: checked today")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True, metavar="command")
    for name, run in (("check", check), ("checked", checked)):
        p = sub.add_parser(name)
        p.add_argument("--project", type=pathlib.Path, default=pathlib.Path.cwd())
        p.add_argument("--dir", type=pathlib.Path)
        p.set_defaults(run=run)
        if name == "checked":
            p.add_argument("guides", nargs="+")
            p.add_argument("--change", help="the OpenSpec change whose version you followed, or none")
    args = ap.parse_args()
    args.project = args.project.expanduser().resolve()
    args.dir = args.project / (args.dir or "docs/guides")
    args.run(args)


if __name__ == "__main__":
    main()
