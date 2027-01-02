#!/usr/bin/env python3
"""Set up and check a new project made from an app blueprint.

    redesign.py start BLUEPRINT PROJECT [--tools claude,opencode]
    redesign.py fold PROJECT HARDEN_CHANGE REBUILD_CHANGE
    redesign.py records BLUEPRINT PROJECT
    redesign.py check PROJECT

start  creates the project with the blueprint's bootstrap.py and `openspec init` (skills stay in the project)
fold   merges a harden-* change into the rebuild step it corrects, so that it is built once
records  checks the decision records alone, also before the project is set up
check  looks for lost requirements, missing decisions and open points; exits 1 if there are errors
"""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets"
PROJECT_SKILLS = ("adr", "user-guide")  # installed in every new project
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL.parent / "adr/scripts"))
try:
    import adr
except ImportError:
    sys.exit(f"The adr skill is missing. It belongs in {SKILL.parent / 'adr'}, beside this one.")
AREAS = ["shape", "interface", "data", "background-work", "identity", "ai", "hosting", "quality", "operations"]
ORDER_LINE = re.compile(r"^\d+\. `([a-z0-9-]+)`(.*)$", re.M)
REQUIREMENT = re.compile(r"^### Requirement: *(.+?) *$", re.M)
SCENARIO = re.compile(r"^#### Scenario: *(.+?) *$", re.M)


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def openspec(project, *args):
    cli = shutil.which("openspec")
    if not cli:
        return None
    return subprocess.run([cli, "--no-color", *args], cwd=project, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL)


def validate(project):
    """Return (errors, version or None). Notices about archive order are expected and left out."""
    run = openspec(project, "validate", "--all", "--strict", "--no-interactive")
    if run is None:
        return ["the openspec CLI is not installed, so the changes were not validated"], None
    if run.returncode == 0:
        return [], openspec(project, "--version").stdout.strip()
    lines = [l for l in (run.stdout + run.stderr).splitlines() if l.strip() and not l.startswith("✓")]
    return ["openspec validate failed:\n    " + "\n    ".join(lines)], None


# --- change files -------------------------------------------------------------------------------

def guide_file(project):
    for name in ("CLAUDE.md", "AGENTS.md", "docs/blueprint/CLAUDE-section.md"):
        path = project / name
        if path.is_file() and ORDER_LINE.search(read(path)):
            return path
    return None


def build_order(project):
    path = guide_file(project)
    return [m[1] for m in ORDER_LINE.finditer(read(path))] if path else []


def active_changes(project):
    folder = project / "openspec/changes"
    return sorted(p.name for p in folder.iterdir() if p.is_dir() and p.name != "archive") if folder.is_dir() else []


def parse_delta(text):
    """Split a delta spec into the text before its first operation and {operation: [(name, block)]}."""
    parts = re.split(r"^## (ADDED|MODIFIED|REMOVED|RENAMED) Requirements *$", text, flags=re.M)
    sections = {}
    for op, body in zip(parts[1::2], parts[2::2]):
        if op == "RENAMED":
            sections[op] = [("", body.strip())]
            continue
        blocks = re.split(r"(?=^### Requirement:)", body, flags=re.M)
        sections.setdefault(op, []).extend(
            (REQUIREMENT.search(b)[1], b.strip()) for b in blocks if REQUIREMENT.search(b))
    return parts[0].strip(), sections


def render_delta(head, sections):
    out = [head] if head else []
    for op in ("ADDED", "MODIFIED", "REMOVED", "RENAMED"):
        if sections.get(op):
            out += [f"## {op} Requirements"] + [block for _, block in sections[op]]
    return "\n\n".join(out) + "\n"


def deltas(change):
    return {p.parent.relative_to(change / "specs").as_posix(): p for p in sorted((change / "specs").rglob("spec.md"))}


def fold(args):
    project = args.project
    changes = project / "openspec/changes"
    source, target = changes / args.change, changes / args.into
    for folder in (source, target):
        if not (folder / "tasks.md").is_file():
            sys.exit(f"{folder} is not an active change")
    order = build_order(project)
    for name in (args.change, args.into):
        if name not in order:
            sys.exit(f"{name} is not in the build order of the project guide")
    if order.index(args.into) > order.index(args.change):
        sys.exit(f"{args.into} comes after {args.change}; fold into an earlier step")
    if "[x]" in read(target / "tasks.md").lower():
        sys.exit(f"{args.into} has finished tasks already. Keep {args.change} separate.")

    parsed = {cap: parse_delta(read(path)) for cap, path in deltas(source).items()}
    target_specs = {cap: parse_delta(read(path)) for cap, path in deltas(target).items()}

    # Changes built between the two must not touch or introduce the same things, or the result would differ.
    problems = []
    between = order[order.index(args.into) + 1:order.index(args.change)]
    for other in between:
        for cap, path in deltas(changes / other).items() if (changes / other).is_dir() else []:
            if cap not in parsed:
                continue
            theirs = {n for blocks in parse_delta(read(path))[1].values() for n, _ in blocks}
            ours = {n for blocks in parsed[cap][1].values() for n, _ in blocks}
            for name in sorted(theirs & ours):
                problems.append(f'{other} also changes {cap} "{name}" and comes first; fold it before this one')
    for cap, (_, sections) in parsed.items():
        added = {n for n, _ in target_specs.get(cap, ("", {}))[1].get("ADDED", [])}
        if sections.get("RENAMED"):
            problems.append(f"{cap} has RENAMED requirements, which fold does not merge")
        for op in ("MODIFIED", "REMOVED"):
            for name, _ in sections.get(op, []):
                if name not in added:
                    problems.append(f'{op.lower()} requirement {cap} "{name}" is not added by {args.into}')
        for name, _ in sections.get("ADDED", []):
            if name in added:
                problems.append(f'{cap} "{name}" is added by both')
        introduced = [o for o in between if (changes / o / "specs" / cap / "spec.md").is_file()
                      and "## Purpose" in read(changes / o / "specs" / cap / "spec.md")]
        if introduced and cap not in target_specs:
            problems.append(f"{cap} first appears in {introduced[0]}, which comes after {args.into}")
    if problems:
        sys.exit("Nothing was changed:\n- " + "\n- ".join(dict.fromkeys(problems)))

    for cap, (head, sections) in parsed.items():
        path = target / "specs" / cap / "spec.md"
        if cap not in target_specs:
            write(path, render_delta(head, sections))
            continue
        target_head, merged = target_specs[cap]
        edited = dict(sections.get("MODIFIED", []))
        removed = {n for n, _ in sections.get("REMOVED", [])}
        merged["ADDED"] = [(n, edited.get(n, block)) for n, block in merged.get("ADDED", []) if n not in removed]
        merged["ADDED"] += sections.get("ADDED", [])
        write(path, render_delta(target_head, merged))

    tasks = read(target / "tasks.md").rstrip()
    offset = max([int(n) for n in re.findall(r"^## (\d+)\.", tasks, flags=re.M)] or [0])
    extra = re.sub(r"\A# .*\n+", "", read(source / "tasks.md")).strip()
    extra = re.sub(r"^## (\d+)\.", lambda m: f"## {int(m[1]) + offset}.", extra, flags=re.M)
    extra = re.sub(r"^(- \[ \] )(\d+)\.", lambda m: f"{m[1]}{int(m[2]) + offset}.", extra, flags=re.M)
    write(target / "tasks.md", f"{tasks}\n\n{extra}\n")

    kept = project / "docs/blueprint/folded" / args.change
    kept.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(kept))
    guide = guide_file(project)
    remaining = iter(range(1, len(order)))
    text = ORDER_LINE.sub(lambda m: "\0" if m[1] == args.change else f"{next(remaining)}. `{m[1]}`{m[2]}", read(guide))
    write(guide, text.replace("\0\n", "").replace("\0", ""))
    print(f"{args.change} is now part of {args.into}. Its original files are in {kept.relative_to(project)}.\n"
          f"Now rewrite proposal.md and design.md of {args.into} (name {args.change} in the proposal) and\n"
          "remove tasks that no longer make sense.")


# --- start --------------------------------------------------------------------------------------

def install_skill(project, source):
    """One copy in .agents/skills, which several tools read, linked from .claude/skills as OpenSpec does."""
    ignore = shutil.ignore_patterns("__pycache__", ".DS_Store")
    link = project / ".claude/skills" / source.name
    link.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, project / ".agents/skills" / source.name, ignore=ignore)
    try:
        link.symlink_to(pathlib.Path("../../.agents/skills") / source.name, target_is_directory=True)
    except OSError:  # Windows without permission to make links
        shutil.copytree(source, link, ignore=ignore)


def start(args):
    bundle, project = args.blueprint, args.project
    for name in ("START-HERE.md", "workflows.md", "decisions.md", "bootstrap.py", "rebuild/plan.json", "openspec/specs"):
        if not (bundle / name).exists():
            sys.exit(f"{bundle} has no {name}. It is not a blueprint, or an older version made it: "
                     "update it with the app-blueprint agent first.")
    coverage = bundle / "coverage.md"
    if not coverage.is_file() or "Result: PASS" not in read(coverage):
        print("WARNING: coverage.md does not say PASS, so the blueprint may be incomplete")
    if project == bundle or bundle in project.parents:
        sys.exit("Choose a project folder outside the blueprint.")
    if not shutil.which("openspec"):
        sys.exit("The openspec CLI is not installed. Nothing was changed.")

    run = subprocess.run([sys.executable, str(bundle / "bootstrap.py"), str(project), "--no-init"],
                         capture_output=True, text=True)
    if run.returncode:
        sys.exit("bootstrap.py failed:\n" + run.stdout + run.stderr)
    init = openspec(project, "init", "--tools", args.tools, "--scope", "project", ".")
    if init.returncode:
        sys.exit("The project was created, but `openspec init --scope project` failed. It needs a recent OpenSpec "
                 "(tested with 2.5.0):\n" + init.stdout + init.stderr)

    # .env.example stays readable, so there is no .env.* pattern here.
    secret = [f"Read(./{n})" for n in (".env", ".env.local", ".env.production")]
    settings = json.dumps({"permissions": {"deny": secret}}, indent=2) + "\n"
    guides = "# Guides\n\nNone yet. The `user-guide` skill writes one when a feature people use is built.\n"
    files = {".claude/settings.json": settings,
             ".claude/agents/change-reviewer.md": read(ASSETS / "change-reviewer.md"),
             "docs/guides/README.md": guides,
             ".gitignore": ".env\n.env.*\n!.env.example\n.DS_Store\n.claude/settings.local.json\n"}
    if {"opencode", "all"} & set(args.tools.split(",")):
        _, head, body = read(ASSETS / "change-reviewer.md").split("---\n", 2)
        about = next(line for line in head.splitlines() if line.startswith("description:"))
        rules = '  - {action: edit, resource: "*", effect: deny}\n  - {action: subagent, resource: "*", effect: deny}\n'
        files[".opencode/agents/change-reviewer.md"] = f"---\n{about}\nmode: all\npermissions:\n{rules}---\n{body}"
    for name, text in files.items():
        if (project / name).exists():
            print(f"kept the existing {name}")
        else:
            write(project / name, text)
    for name in PROJECT_SKILLS:
        source = SKILL.parent / name
        if not source.is_dir():
            print(f"WARNING: the {name} skill is missing, so the project does not get it")
        elif (project / ".claude/skills" / name).exists() or (project / ".agents/skills" / name).exists():
            print(f"kept the existing skill {name}")
        else:
            install_skill(project, source)
    for name in ("decisions", "guides"):
        (project / "docs" / name).mkdir(parents=True, exist_ok=True)
    # Kept for `check`, which must notice when a planned improvement disappears.
    for name in active_changes(project):
        if not name.startswith("rebuild-"):
            for cap, path in deltas(project / "openspec/changes" / name).items():
                write(project / "docs/blueprint/improvement-specs" / name / cap / "spec.md", read(path))
    entry = project / "docs/blueprint/START-HERE.md"
    write(entry, "> Copy of the blueprint, kept for reference. The build order and the decisions of this project are in its\n"
                 "> project guide (`CLAUDE.md` or `AGENTS.md`) and in `docs/decisions/`; they replace the ones below.\n\n" + read(entry))
    print(f"Created {project}\nBuild order: " + ", ".join(build_order(project)))


# --- check --------------------------------------------------------------------------------------

def check_records(records, order, dec_text, errors, warnings):
    adr.check_structure(records, errors, warnings)
    known = set(re.findall(r"^## (DEC-\d+)", dec_text, flags=re.M))
    for r in records:
        name = r["file"]
        status = r.get("status")
        if status == "proposed":
            errors.append(f"{name} still waits for an answer: {r.get('title')}")
        if status == "deferred" and r.get("decide_before"):
            before = r["decide_before"]
            if before not in order:
                errors.append(f"{name}: decide_before names {before}, which is not in the build order")
            elif before == order[0]:
                errors.append(f"{name} must be decided now, because {before} is the next change")
        for area in adr.items(r.get("areas")):
            if area not in AREAS:
                errors.append(f"{name}: unknown area {area}")
        for dec in adr.items(r.get("blueprint")):
            if dec not in known:
                errors.append(f"{name}: {dec} is not in the blueprint's decisions.md")
        if adr.items(r.get("areas")) and status == "accepted" and not re.search(r"^## Sources\s*\n+(?!## )\S", r["body"], flags=re.M):
            warnings.append(f"{name} names no source for its facts (versions, support, price)")

    live = [r for r in records if r.get("status") != "superseded"]
    covered = {a for r in live for a in adr.items(r.get("areas"))}
    for area in AREAS:
        if area not in covered:
            errors.append(f"no decision record covers the area '{area}'")
    settled = {d for r in live for d in adr.items(r.get("blueprint"))}
    for block in re.split(r"(?=^## DEC-)", dec_text, flags=re.M):
        dec = re.match(r"## (DEC-\d+) *(.*)", block)
        if dec and re.search(r"\*\*Needs a person:\*\* *yes", block, flags=re.I) and "**Decided" not in block \
                and dec[1] not in settled:
            errors.append(f"{dec[1]} needs a person and has no record: {dec[2]}")


def check_nothing_lost(project, records, errors, warnings):
    """Every requirement and scenario of the original is planned, built, or dropped on purpose."""
    planned = {}
    for path in (project / "openspec/changes").rglob("specs/*/spec.md"):
        for op, blocks in parse_delta(read(path))[1].items():
            if op in ("ADDED", "MODIFIED"):
                for name, block in blocks:
                    planned.setdefault((path.parent.name, name), set()).update(SCENARIO.findall(block))
    for path in (project / "openspec/specs").rglob("spec.md"):
        for block in re.split(r"(?=^### Requirement:)", read(path), flags=re.M):
            if REQUIREMENT.match(block):
                planned.setdefault((path.parent.name, REQUIREMENT.match(block)[1]), set()).update(SCENARIO.findall(block))
    dropped = {d for r in records if r.get("status") == "accepted" for d in adr.items(r.get("drops"), ";")}
    baseline = set()
    for path in sorted((project / "docs/blueprint/baseline-specs").rglob("spec.md")):
        for block in re.split(r"(?=^### Requirement:)", read(path), flags=re.M):
            if not REQUIREMENT.match(block):
                continue
            key = (path.parent.name, REQUIREMENT.match(block)[1])
            baseline.add("/".join(key))
            if "/".join(key) in dropped:
                continue
            if key not in planned:
                errors.append(f'requirement lost without a record: {key[0]} "{key[1]}"')
            else:
                for name in SCENARIO.findall(block):
                    if name not in planned[key]:
                        warnings.append(f'scenario gone from {key[0]} "{key[1]}": {name}')
    if not baseline:
        errors.append("docs/blueprint/baseline-specs has no requirements to compare with")
    for change in sorted((project / "docs/blueprint/improvement-specs").glob("*")):
        baseline.add(change.name)
        for path in sorted(change.rglob("spec.md")):
            cap = path.parent.name
            for name, _ in parse_delta(read(path))[1].get("ADDED", []):
                baseline.add(f"{cap}/{name}")
                if (cap, name) not in planned and not {change.name, f"{cap}/{name}"} & dropped:
                    errors.append(f'planned improvement lost without a record: {cap} "{name}" ({change.name})')
    for name in sorted(dropped - baseline):
        errors.append(f"a record drops {name}, which the blueprint does not have")

    text = "\n".join(read(p) for p in (project / "openspec/changes").rglob("*.md"))
    for mock in sorted((project / "docs/blueprint/ui/mocks").glob("*.html")):
        if mock.name not in text:
            warnings.append(f"no change mentions the mock {mock.name}")


def check(args):
    project, errors, warnings = args.project, [], []
    if not (project / "docs/blueprint/decisions.md").is_file():
        sys.exit(f"{project} was not made from a blueprint; run `start` first")
    order, active = build_order(project), active_changes(project)
    archived = [re.sub(r"^\d{4}-\d\d-\d\d-", "", p.name) for p in (project / "openspec/changes/archive").glob("*") if p.is_dir()]
    pending = [c for c in order if c not in archived]
    guide = guide_file(project)
    if not guide:
        errors.append("no build order found in CLAUDE.md or AGENTS.md")
    elif guide.name == "CLAUDE-section.md":
        errors.append("CLAUDE.md does not contain the guide yet; add docs/blueprint/CLAUDE-section.md to it")
    for name in pending:
        if name not in active:
            errors.append(f"the build order lists {name}, but there is no such change")
    for name in active:
        if name not in order:
            errors.append(f"{name} is missing from the build order")
    if not (project / "CLAUDE.md").is_file() and guide:
        warnings.append("there is no CLAUDE.md; Claude Code reads it (one line, @AGENTS.md, is enough)")

    records = adr.load(project, errors)
    dec_text = read(project / "docs/blueprint/decisions.md")
    check_records(records, pending or [""], dec_text, errors, warnings)
    check_nothing_lost(project, records, errors, warnings)

    changes = project / "openspec/changes"
    for name in pending:
        design = changes / name / "design.md"
        if design.is_file() and re.search(r"^(?:#+ *|\*\*)?(Still open|Open questions)", read(design), flags=re.M | re.I):
            (errors if name == pending[0] else warnings).append(f"{name}/design.md still has open points")
    linking = [p for name in active for p in (changes / name).rglob("*.md")] + ([guide] if guide else [])
    for path in linking:
        for link in sorted(set(re.findall(r"docs/(?:blueprint|decisions)/[\w./-]+\.(?:md|html|css|json)", read(path)))):
            if not (project / link).exists() and link != "docs/decisions/README.md":
                warnings.append(f"{path.relative_to(project)} links to {link}, which does not exist")
    for folder in sorted((project / "docs/blueprint/folded").glob("*")):
        homes = [p for p in changes.rglob("proposal.md") if folder.name in read(p)]
        if not homes:
            errors.append(f"{folder.name} was folded, but no proposal.md mentions it; rewrite the proposal and design")
    if guide:
        text = read(guide)
        if len(text.splitlines()) > 120:
            warnings.append(f"{guide.name} has {len(text.splitlines())} lines; it is read in every session, so shorten it")
        if "docs/decisions" not in text:
            errors.append(f"{guide.name} does not mention docs/decisions/")
        for word in ("change-reviewer", *PROJECT_SKILLS):
            if not re.search(rf"\b{word}\b", text):
                warnings.append(f"{guide.name} does not mention {word}")
    config = project / "openspec/config.yaml"
    text = read(config) if config.is_file() else ""
    for key in ("context", "rules", "operations"):
        if not re.search(rf"^{key}:", text, flags=re.M):
            errors.append(f"openspec/config.yaml has no {key}")
    for path in [p for p in (guide, config) if p and p.is_file()]:
        for word in sorted(set(re.findall(r"\b(?:TODO|TBD|FIXME)\b", read(path)))):
            errors.append(f"{path.relative_to(project)} contains {word}")
    found, version = validate(project)
    errors += found

    adr.write_index(project, records)
    for label, found in (("ERROR", errors), ("warning", warnings)):
        for line in found:
            print(f"{label}: {line}")
    print(f"\n{'NOT READY' if errors else 'NOTHING MISSING'}: {len(errors)} errors, {len(warnings)} warnings; {len(records)} records, "
          f"{len(pending)} changes to build" + (f"; validated by OpenSpec {version}" if version else ""))
    if pending and not errors:
        print(f"This does not judge the content. Read the first change, {pending[0]}, as someone who knows nothing else.")
    sys.exit(bool(errors))


def records_only(args):
    errors, warnings = [], []
    steps = json.loads(read(args.blueprint / "rebuild/plan.json"))["steps"]
    order = [n for s in steps for n in (f"rebuild-{s['id']}", *s.get("followed_by", []))]
    extra = args.blueprint / "openspec/changes"
    order += [p.name for p in sorted(extra.glob("*")) if p.is_dir() and p.name not in order and p.name != "archive"]
    records = adr.load(args.project, errors)
    check_records(records, build_order(args.project) or order, read(args.blueprint / "decisions.md"), errors, warnings)
    for label, found in (("ERROR", errors), ("warning", warnings)):
        for line in found:
            print(f"{label}: {line}")
    print(f"\n{len(records)} records: {len(errors)} errors, {len(warnings)} warnings")
    sys.exit(bool(errors))


def folder(value):
    return pathlib.Path(value).expanduser().resolve()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True, metavar="command")
    p = sub.add_parser("start")
    p.add_argument("blueprint", type=folder)
    p.add_argument("project", type=folder)
    p.add_argument("--tools", default="claude", help="passed to `openspec init --tools`")
    p.set_defaults(run=start)
    p = sub.add_parser("fold")
    p.add_argument("project", type=folder)
    p.add_argument("change")
    p.add_argument("into")
    p.set_defaults(run=fold)
    p = sub.add_parser("records")
    p.add_argument("blueprint", type=folder)
    p.add_argument("project", type=folder)
    p.set_defaults(run=records_only)
    p = sub.add_parser("check")
    p.add_argument("project", type=folder)
    p.set_defaults(run=check)
    args = ap.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
