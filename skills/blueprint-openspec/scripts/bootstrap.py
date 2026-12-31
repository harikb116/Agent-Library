#!/usr/bin/env python3
"""Create a new project from this blueprint.

    python3 bootstrap.py <new-project-folder> [--tools claude] [--no-init]

The new project gets:
  openspec/changes/rebuild-*   the original app's behaviour, as changes to build in order
  openspec/changes/harden-*    what to change on the way to production; rebuild/plan.json says after which step
  docs/blueprint/              workflows, mocks, reference material, decisions, baseline specs
  CLAUDE.md                    tells Claude where everything is
If the openspec CLI is installed, it also runs `openspec init` and validates the result. From OpenSpec 2.1,
`init` may install or update OpenSpec's skills in your home folder; --no-init skips it.
"""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
GUIDE = """# Project guide

This project rebuilds an existing app from a blueprint. The original source is not here, so the
blueprint is the only record of what it did. Look there before inventing behaviour. It says what the app
must do; how to build it is for this project to decide.

- `docs/blueprint/START-HERE.md`: overview and open decisions
- `docs/blueprint/workflows.md`: how work flows from start to finish, for people and for the system
- `docs/blueprint/ui/index.html`: every screen and state; match these mocks
- `docs/blueprint/reference/`: the information kept, outside services, operation
- `docs/blueprint/decisions.md`: known defects and shortcuts in the original
- `docs/blueprint/baseline-specs/`: what the original does, for comparison. Do not edit.

## Order of work

Apply and archive one OpenSpec change at a time, in this order:

{order}

With the OpenSpec skills installed, that is `openspec-apply-change`, then `openspec-archive-change`.

Archive each change before starting the next: a `harden-*` change can edit a requirement only once
the rebuild step that adds it has been archived. Every scenario in a change needs a passing test.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--tools", default="claude", help="passed to `openspec init --tools` (default: claude)")
    ap.add_argument("--no-init", action="store_true", help="do not run `openspec init`")
    args = ap.parse_args()
    target = pathlib.Path(args.target).expanduser().resolve()
    if target == HERE or HERE in target.parents:
        sys.exit("Choose a folder outside the blueprint.")
    for taken in ("openspec", "docs/blueprint"):
        if (target / taken).exists():
            sys.exit(f"{target / taken} already exists; nothing was changed.")

    steps = json.loads((HERE / "rebuild/plan.json").read_text(encoding="utf-8"))["steps"]
    changes = target / "openspec/changes"
    (changes / "archive").mkdir(parents=True)
    (target / "openspec/specs").mkdir()
    shutil.copy(HERE / "openspec/config.yaml", target / "openspec/config.yaml")

    order = []
    for step in steps:
        change = changes / f"rebuild-{step['id']}"
        shutil.copytree(HERE / "rebuild" / step["id"], change)
        for cap in step["capabilities"]:
            text = (HERE / "openspec/specs" / cap / "spec.md").read_text(encoding="utf-8")
            text = re.sub(r"\A# .*$", f"# {cap} Spec Delta", text, count=1, flags=re.M)
            text, n = re.subn(r"^## Requirements\s*$", "## ADDED Requirements\n", text, count=1, flags=re.M)
            if n != 1:
                sys.exit(f"{cap}/spec.md has no '## Requirements' section")
            spec = change / "specs" / cap / "spec.md"
            spec.parent.mkdir(parents=True, exist_ok=True)
            spec.write_text(text, encoding="utf-8")
        order += [change.name, *step.get("followed_by", [])]
    source_changes = HERE / "openspec/changes"
    for change in sorted(source_changes.iterdir()) if source_changes.is_dir() else []:
        if change.is_dir() and change.name != "archive":
            shutil.copytree(change, changes / change.name)
            if change.name not in order:
                order.append(change.name)
    missing = [name for name in order if not (changes / name).is_dir()]
    if missing:
        sys.exit("rebuild/plan.json names changes that do not exist: " + ", ".join(missing))

    docs = target / "docs/blueprint"
    shutil.copytree(HERE, docs, ignore=lambda folder, names: [
        n for n in names if n == ".DS_Store" or (pathlib.Path(folder) == HERE and n in
                                                {"openspec", "rebuild", "bootstrap.py", "scan.json"})])
    shutil.copytree(HERE / "openspec/specs", docs / "baseline-specs")

    guide = target / "CLAUDE.md"
    text = GUIDE.format(order="\n".join(f"{i}. `{name}`" for i, name in enumerate(order, 1)))
    if guide.exists():
        guide = docs / "CLAUDE-section.md"
        print(f"CLAUDE.md already exists; add the contents of {guide} to it")
    guide.write_text(text, encoding="utf-8")

    print(f"Created {target}")
    print("Build order: " + ", ".join(order))
    cli = shutil.which("openspec")
    if not cli:
        print("The openspec CLI is not installed. Install it, then run in the new project:\n"
              f"  openspec init --tools {args.tools}\n  openspec validate --all --strict")
        return
    if not args.no_init:
        init = subprocess.run([cli, "init", "--tools", args.tools, "."], cwd=target, capture_output=True, text=True)
        if init.returncode:
            sys.exit("openspec init failed:\n" + init.stdout + init.stderr)
    check = subprocess.run([cli, "--no-color", "validate", "--all", "--strict", "--no-interactive"], cwd=target,
                           capture_output=True, text=True)
    lines = (check.stdout + check.stderr).strip().splitlines()
    print("\n".join(l for l in lines if "Archive would refuse" not in l))
    if "Archive would refuse" in check.stdout + check.stderr:
        print("\nFollow the build order. Until the rebuild steps before them are archived, OpenSpec cannot archive the harden-* changes,\n"
              "because they edit requirements that the rebuild adds.")
    sys.exit(check.returncode)


if __name__ == "__main__":
    main()
