#!/usr/bin/env python3
"""Verify a blueprint bundle against the app it was extracted from.

    python3 check.py --source <app> --bundle <blueprint>

Writes coverage.md and traceability.md in the bundle. Exit code 1 if there are errors. Standard library only.
It proves that nothing found was dropped without a reason and that every link resolves. It cannot prove that
the wording of a spec is right; that needs a reader.
"""
import argparse
import collections
import json
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from scan import CODE, files, is_secret, scan  # noqa: E402

NEEDS = {"workflow": ["ref", "spec"], "screen": ["mock"], "state": ["mock"], "action": ["mock", "spec"],
         "rule": ["spec"], "role": ["spec"], "job": ["spec"], "integration": ["spec", "ref"],
         "api": ["spec", "ref"], "entity": ["ref"], "operation": ["ref"], "asset": ["ref"],
         "defect": ["dec"]}
MAX_RANGE = 80
TEXT = {".md", ".html", ".css", ".json", ".yaml", ".yml", ".py", ".sql", ".txt", ".js", ".ts", ".toml"}
KEY_SHAPES = re.compile(r"sk-[A-Za-z0-9_-]{20,}|AIza[\w-]{30,}|gh[pousr]_\w{30,}|AKIA[A-Z0-9]{16}|"
                        r"xox[abpr]-[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
SECRET_NAME = re.compile(r"KEY|SECRET|PASSWORD|PASSWD|TOKEN|DSN|CREDENTIAL|_URL$|EMAIL", re.I)

errors, warnings = [], []


def err(area, text):
    errors.append((area, text))


def warn(area, text):
    warnings.append((area, text))


def slug(text):
    return re.sub(r"[\s]+", "-", re.sub(r"[^\w\s-]", "", text.strip().lower()))


def no_fences(text):
    return re.sub(r"^```.*?^```[^\n]*$", "", text, flags=re.M | re.S)


def parse_spec(path, delta=False):
    """{requirement name: scenario names}, checking the format rules newer OpenSpec versions enforce."""
    where = str(path)
    text = no_fences(path.read_text(encoding="utf-8"))
    names, scenarios = [], {}
    parts = re.split(r"^## +(.+?)\s*$", text, flags=re.M)
    sections = dict(zip(parts[1::2], parts[2::2]))
    allowed = {"Purpose", "ADDED Requirements", "MODIFIED Requirements", "REMOVED Requirements",
               "RENAMED Requirements"} if delta else {"Purpose", "Requirements"}
    for extra in set(sections) - allowed:
        err("spec format", f"{where}: unexpected section '## {extra}'")
    if not delta and len(sections.get("Purpose", "").strip()) < 50:
        err("spec format", f"{where}: Purpose missing or under 50 characters")
    for title, body in sections.items():
        if title in ("Purpose", "REMOVED Requirements", "RENAMED Requirements"):
            continue
        blocks = re.split(r"^### +Requirement: *(.+?)\s*$", body, flags=re.M)
        if blocks[0].strip():
            err("spec format", f"{where}: text before the first requirement in '## {title}' (OpenSpec drops it)")
        for name, block in zip(blocks[1::2], blocks[2::2]):
            names.append(name)
            steps = re.split(r"^#### +Scenario: *(.+?)\s*$", block, flags=re.M)
            statement = steps[0].strip()
            if not re.search(r"\b(SHALL|MUST)\b", statement):
                err("spec format", f"{where}: '{name}' has no SHALL or MUST")
            if len(statement) > 500:
                err("spec format", f"{where}: '{name}' is {len(statement)} characters (limit 500), split it")
            scenarios[name] = steps[1::2]
            if len(steps) < 3:
                err("spec format", f"{where}: '{name}' has no scenario")
            for scenario, body_ in zip(steps[1::2], steps[2::2]):
                if not re.search(r"\b(WHEN|GIVEN)\b", body_) or not re.search(r"\bTHEN\b", body_):
                    err("spec format", f"{where}: scenario '{scenario}' needs WHEN and THEN")
    for name, n in collections.Counter(names).items():
        if n > 1:
            err("spec format", f"{where}: requirement '{name}' appears {n} times")
    if not names and not delta:
        err("spec format", f"{where}: no requirements")
    return scenarios


def parse_source(ref):
    m = re.fullmatch(r"(.+?)(?::(\d+)(?:-(\d+))?)?", ref)
    start = int(m[2]) if m[2] else None
    return m[1], start, int(m[3]) if m[3] else start


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True)
    ap.add_argument("--bundle", required=True)
    args = ap.parse_args()
    src, out = pathlib.Path(args.source).resolve(), pathlib.Path(args.bundle).resolve()

    try:
        inv = json.loads((out / "inventory.json").read_text(encoding="utf-8"))
        items = inv["items"]
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"cannot read inventory.json: {exc!r}")

    # --- what the bundle contains
    specs = {}
    for path in sorted((out / "openspec/specs").glob("**/spec.md")):
        specs[path.parent.relative_to(out / "openspec/specs").as_posix()] = parse_spec(path)
    if not specs:
        err("specs", "no baseline specs in openspec/specs")
    mocks = {p.name for p in (out / "ui/mocks").glob("*.html")}

    decisions = out / "decisions.md"
    dec_ids = set(re.findall(r"^## +(DEC-\d+)", decisions.read_text(encoding="utf-8"), re.M)) if decisions.is_file() else set()

    # --- inventory
    line_counts, used_reqs, used_mocks, covered_lines = {}, set(), set(), collections.defaultdict(set)

    def lines_in(rel):
        if rel not in line_counts:
            path = src / rel
            line_counts[rel] = len(path.read_bytes().splitlines()) if path.is_file() else -1
        return line_counts[rel]

    def check_source(owner, ref):
        rel, a, b = parse_source(ref)
        n = lines_in(rel)
        if n < 0:
            err("inventory", f"{owner}: source file not found: {rel}")
        elif a and (a > b or b > n):
            err("inventory", f"{owner}: bad line range {ref} (file has {n} lines)")
        else:
            return rel, a, b
        return None

    for item_id, n in collections.Counter(i.get("id") for i in items).items():
        if n > 1 or not item_id:
            err("inventory", f"id {item_id!r} used {n} times")
    for item in items:
        me = item.get("id", "?")
        kind = item.get("kind")
        if kind not in NEEDS:
            err("inventory", f"{me}: unknown kind {kind!r}")
            continue
        for field in ("title", "detail", "sources", "evidence"):
            if not item.get(field):
                err("inventory", f"{me}: missing {field}")
        for ref in item.get("sources", []):
            hit = check_source(me, ref)
            if hit and hit[1] and hit[2] - hit[1] < MAX_RANGE:
                covered_lines[hit[0]].update(range(hit[1], hit[2] + 1))
        if item.get("excluded"):
            continue
        have = set()
        for ref in item.get("covered_by", []):
            how, _, target = ref.partition(":")
            name, _, anchor = target.partition("#")
            if how == "spec":
                if name not in specs:
                    err("coverage", f"{me}: no spec '{name}'")
                elif anchor not in specs[name]:
                    err("coverage", f"{me}: spec '{name}' has no requirement '{anchor}'")
                else:
                    have.add("spec")
                    used_reqs.add((name, anchor))
            elif how == "mock":
                if target in mocks:
                    have.add("mock")
                    used_mocks.add(target)
                else:
                    err("coverage", f"{me}: no mock '{target}'")
            elif how == "ref":
                path = out / name
                if not path.is_file():
                    err("coverage", f"{me}: no file '{name}'")
                elif anchor and slug(anchor) not in {
                        slug(h) for h in re.findall(r"^#+ +(.+?)\s*$", path.read_text(encoding="utf-8"), re.M)}:
                    err("coverage", f"{me}: '{name}' has no heading '{anchor}'")
                else:
                    have.add("ref")
            elif how == "dec":
                if target in dec_ids:
                    have.add("dec")
                else:
                    err("coverage", f"{me}: no decision '{target}'")
            else:
                err("coverage", f"{me}: cannot read reference '{ref}'")
        for need in NEEDS[kind]:
            if need not in have:
                err("coverage", f"{me} ({kind}: {item.get('title')}) has no {need}")

    # --- nothing the scanner saw is unaccounted for
    ignored = []
    for entry in inv.get("ignored", []):
        hit = check_source("ignored", entry.get("source", ""))
        if not entry.get("reason"):
            err("inventory", f"ignored {entry.get('source')}: no reason")
        if hit and not hit[1] and not entry.get("candidate_kinds"):
            err("inventory", f"ignored {hit[0]}: a whole file needs candidate_kinds")
        elif hit:
            ignored.append((*hit, set(entry.get("candidate_kinds") or [])))
    result = scan(src, out)
    missing, n_ignored = [], 0
    for c in result["candidates"]:
        if c["line"] in covered_lines[c["file"]]:
            continue
        if any(rel == c["file"] and (not a or a <= c["line"] <= b) and (not kinds or c["kind"] in kinds)
               for rel, a, b, kinds in ignored):
            n_ignored += 1
            continue
        missing.append(c)
        err("scan", f"{c['file']}:{c['line']} [{c['kind']}] not in the inventory: {c['text'][:90]}")
    mentioned = {parse_source(r)[0] for i in items for r in i.get("sources", [])} | {i[0] for i in ignored}
    for f in result["files"]:
        if f["file"] not in mentioned and f["lines"] > 5:
            warn("scan", f"no item cites {f['file']} ({f['lines']} lines): was it read?")

    # --- and nothing was invented
    for cap, names in specs.items():
        for name in names:
            if (cap, name) not in used_reqs:
                err("trace", f"requirement '{cap}#{name}' is not backed by any inventory item")
    for name in sorted(mocks - used_mocks):
        err("trace", f"mock '{name}' is not backed by any inventory item")

    # --- mocks stand alone
    for name in sorted(mocks):
        html = (out / "ui/mocks" / name).read_text(encoding="utf-8", errors="replace")
        if re.search(r"<(script|link|img|iframe|source|video)\b[^>]*\b(src|href)\s*=\s*[\"']?(https?:)?//", html, re.I) \
                or re.search(r"(@import|url\()\s*[\"']?https?://", html, re.I):
            err("mocks", f"{name} loads something from the network")
        for ref in re.findall(r"<(?:img|script|link|source)\b[^>]*?\b(?:src|href)\s*=\s*[\"']([^\"'#]+)", html, re.I):
            if not re.match(r"(data:|https?:|//|blob:)", ref) and not (out / "ui/mocks" / ref).is_file():
                err("mocks", f"{name} refers to a missing file: {ref}")
    if mocks:
        for need in ("index.html", "screens.json", "screens.md", "tokens.css"):
            if not (out / "ui" / need).is_file():
                err("mocks", f"ui/{need} is missing")
    else:
        warn("mocks", "no mocks: right only if the app has no user interface")

    # --- workflows: every reference in the text resolves
    if not any(i.get("kind") == "workflow" and not i.get("excluded") for i in items):
        err("workflows", "the inventory has no workflow")
    flows = out / "workflows.md"
    flow_text = flows.read_text(encoding="utf-8") if flows.is_file() else ""
    headings = {ref.partition("#")[2] for i in items if i.get("kind") == "workflow" and not i.get("excluded")
                for ref in i.get("covered_by", []) if ref.startswith("ref:workflows.md#")}
    for title, body in re.findall(r"^## +(.+?)\s*$(.*?)(?=^## |\Z)", flow_text, re.M | re.S):
        if slug(title) in {slug(h) for h in headings}:
            if "`spec:" not in body or not re.search(r"^1\. ", body, re.M):
                err("workflows", f"'{title}' needs numbered steps and at least one `spec:` reference")
            if "went wrong" not in body.lower() and "go wrong" not in body.lower():
                warn("workflows", f"'{title}' does not say what happens when things go wrong")
    for how, target in re.findall(r"`(spec|mock):([^`]+)`", flow_text):
        if "..." in target:                     # explaining the notation
            continue
        cap, _, name = target.partition("#")
        if (how == "mock" and target not in mocks) or (how == "spec" and name not in specs.get(cap, {})):
            err("workflows", f"workflows.md refers to {how}:{target}, which does not exist")

    # --- requirements, not implementation
    for path in (p for p in (out / "reference").glob("**/*") if p.is_file()):
        rel = path.relative_to(out).as_posix()
        if path.suffix.lower() in CODE or path.name in ("Dockerfile", "Makefile"):
            err("scope", f"{rel} is source code; describe what it does for people instead")
    prose = [*(out / "openspec").glob("**/spec.md"), *(out / "reference").glob("*.md"), *(out / "rebuild").glob("*/*.md"), *([flows] if flows.is_file() else [])]
    for path in prose:
        rel, text = path.relative_to(out).as_posix(), path.read_text(encoding="utf-8")
        if re.search(r"^```(python|py|sql|js|ts|jsx|tsx|javascript|typescript|java|go|ruby|php|c#|cs|kotlin|swift)\b", text, re.M):
            err("scope", f"{rel} contains a block of source code")
        if rel == "reference/api.md":
            continue
        plain = re.sub(r"`(spec|mock|ref):[^`]+`", "", text)
        hits = re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|\b\w+\(\)|(?<![\w/])/api/[\w/{}-]+|"
                          r"\b(?:HTTP|status|responds|response is) [1-5]\d\d\b", plain)
        if hits:
            warn("scope", f"{rel} reads like implementation: {', '.join(list(dict.fromkeys(hits))[:8])}")

    # --- rebuild plan and changes
    try:
        steps = json.loads((out / "rebuild/plan.json").read_text(encoding="utf-8"))["steps"]
    except (OSError, ValueError, KeyError) as exc:
        steps = []
        err("rebuild", f"cannot read rebuild/plan.json: {exc!r}")
    placed = collections.Counter(c for s in steps for c in s.get("capabilities", []))
    for cap in specs:
        if placed[cap] != 1:
            err("rebuild", f"capability '{cap}' is in {placed[cap]} steps, expected 1")
    for cap in set(placed) - set(specs):
        err("rebuild", f"plan names unknown capability '{cap}'")
    for step in steps:
        if not step.get("capabilities"):
            err("rebuild", f"step {step.get('id')} has no capability")
        for need in ("proposal.md", "design.md", "tasks.md"):
            if not (out / "rebuild" / str(step.get("id")) / need).is_file():
                err("rebuild", f"rebuild/{step.get('id')}/{need} is missing")
    modified = collections.defaultdict(list)
    for path in sorted((out / "openspec/changes").glob("*/specs/**/spec.md")):
        change = path.relative_to(out / "openspec/changes").parts[0]
        if change == "archive":
            continue
        cap = path.parent.relative_to(out / "openspec/changes" / change / "specs").as_posix()
        delta = parse_spec(path, delta=True)
        body = no_fences(path.read_text(encoding="utf-8"))
        m = re.search(r"^## MODIFIED Requirements\s*$(.*?)(?=^## |\Z)", body, re.M | re.S)
        for name in re.findall(r"^### +Requirement: *(.+?)\s*$", m[1] if m else "", re.M):
            modified[(cap, name)].append(change)
            if name not in specs.get(cap, {}):
                err("changes", f"{change}: modifies '{cap}#{name}', which is not in the baseline")
            for lost in set(specs.get(cap, {}).get(name, [])) - set(delta.get(name, [])):
                err("changes", f"{change}: '{cap}#{name}' drops the baseline scenario '{lost}'")
        m = re.search(r"^## ADDED Requirements\s*$(.*?)(?=^## |\Z)", body, re.M | re.S)
        for name in re.findall(r"^### +Requirement: *(.+?)\s*$", m[1] if m else "", re.M):
            if name in specs.get(cap, {}):
                err("changes", f"{change}: adds '{cap}#{name}', which the baseline already has")
    for (cap, name), who in modified.items():
        if len(who) > 1:
            err("changes", f"'{cap}#{name}' is modified by {', '.join(who)}; the last archived would undo the others")

    # --- secrets (values are compared, never printed)
    secret_values = {}
    public = "\n".join(p.read_text(encoding="utf-8", errors="replace") for r, p in files(src, out)
                       if not is_secret(p.name) and p.suffix.lower() in TEXT | {".example"} and p.stat().st_size < 1e6)
    for rel, path in files(src, out):
        if path.name.startswith(".env") and is_secret(path.name):
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                key, eq, value = line.strip().partition("=")
                value = value.strip().strip("\"'")
                if eq and len(value) >= 8 and SECRET_NAME.search(key) and value not in public:
                    secret_values[value] = f"{key.replace('export ', '')} from {rel}"
    for path in (p for p in out.glob("**/*") if p.is_file() and p.suffix.lower() in TEXT):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(out).as_posix()
        for value, label in secret_values.items():
            if value in text:
                err("secrets", f"{rel} contains the value of {label}")
        if KEY_SHAPES.search(text):
            err("secrets", f"{rel} contains something shaped like a real key")

    # --- leftovers
    for need in ("START-HERE.md", "workflows.md", "decisions.md", "bootstrap.py", "openspec/config.yaml"):
        if not (out / need).is_file():
            err("bundle", f"{need} is missing")
    for path in [*out.glob("*.md"), *out.glob("ui/*.md"), *out.glob("reference/*.md"), *out.glob("rebuild/**/*.md"),
                 *out.glob("openspec/**/*.md")]:
        if path.name != "coverage.md" and re.search(r"\b(TBD|FIXME|lorem ipsum)\b", path.read_text(encoding="utf-8"), re.I):
            warn("bundle", f"{path.relative_to(out)} has placeholder text (TBD, FIXME or lorem ipsum)")

    # --- OpenSpec's own opinion
    cli = shutil.which("openspec")
    if cli:
        run = subprocess.run([cli, "--no-color", "validate", "--all", "--strict", "--no-interactive"], cwd=out,
                             capture_output=True, text=True)
        text = (run.stdout + run.stderr).strip()
        version = subprocess.run([cli, "--version"], capture_output=True, text=True).stdout.strip()
        validation = ("passed" if run.returncode == 0 else "FAILED") + f" (OpenSpec {version})"
        if run.returncode:
            err("openspec", "validate --strict failed:\n" + text[-3000:])
    else:
        validation = "NOT RUN (openspec CLI not installed)"
        warn("openspec", validation)

    # --- which source lines stand behind each requirement
    behind = collections.defaultdict(list)
    for item in items:
        for ref in item.get("covered_by", []):
            if ref.startswith("spec:") and not item.get("excluded"):
                behind[ref[5:]].append(item)
    trace = ["# Traceability", "", "Written by `check.py`; do not edit. Source paths refer to the original app."]
    for cap, names in specs.items():
        trace += ["", f"## {cap}", "", "| Requirement | Items | Evidence | Source |", "|---|---|---|---|"]
        for name in names:
            who = behind[f"{cap}#{name}"]
            trace.append(f"| {name.replace('|', '/')} | {', '.join(i.get('id', '?') for i in who)} | "
                         f"{', '.join(sorted({str(i.get('evidence')) for i in who}))} | "
                         f"{', '.join(f'`{s}`' for s in dict.fromkeys(s for i in who for s in i.get('sources', [])))} |")
    (out / "traceability.md").write_text("\n".join(trace) + "\n", encoding="utf-8")

    # --- report
    kinds = collections.Counter(i.get("kind") for i in items)
    excluded = [i for i in items if i.get("excluded")]
    rep = ["# Coverage report", "", "Written by `check.py`; do not edit.", "",
           f"**Result: {'PASS' if not errors else f'{len(errors)} ERRORS'}**, {len(warnings)} warnings", "",
           "| | |", "|---|---|",
           f"| Inventory items | {len(items)} ({len(excluded)} excluded) |",
           f"| Workflows | {sum(i.get('kind') == 'workflow' for i in items)} |",
           f"| Requirements | {sum(map(len, specs.values()))} in {len(specs)} capabilities |",
           f"| Mocks | {len(mocks)} |",
           f"| Scan candidates | {len(result['candidates'])}: {len(missing)} unaccounted for, {n_ignored} ignored with a reason |",
           f"| `openspec validate --all --strict` | {validation} |", "",
           "Items by kind: " + ", ".join(f"{k} {n}" for k, n in kinds.most_common()), ""]
    for title, rows in (("Errors", errors), ("Warnings", warnings)):
        if rows:
            rep += [f"## {title}", ""] + [f"- **{a}**: {t}" for a, t in rows] + [""]
    if excluded:
        rep += ["## Excluded items", ""] + [f"- {i['id']} {i.get('title')}: {i['excluded']}" for i in excluded] + [""]
    if inv.get("ignored"):
        rep += ["## Ignored scan candidates", ""] + [
            f"- `{i.get('source')}` {', '.join(i.get('candidate_kinds') or [])}: {i.get('reason')}" for i in inv["ignored"]] + [""]
    inferred = [i for i in items if i.get("evidence") == "inferred"]
    if inferred:
        rep += ["## Inferred, not seen in code", ""] + [f"- {i['id']} {i.get('title')}" for i in inferred] + [""]
    (out / "coverage.md").write_text("\n".join(rep), encoding="utf-8")

    print("\n".join(rep[4:14]))
    for label, rows in (("ERROR", errors), ("warn", warnings)):
        for area, text in rows[:60]:
            print(f"{label} [{area}] {text}")
        if len(rows) > 60:
            print(f"... {len(rows) - 60} more, see coverage.md")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
