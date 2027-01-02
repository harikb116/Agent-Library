#!/usr/bin/env python3
"""Install the agents and skills of this library.

    install.py PROJECT              into PROJECT/.claude
    install.py --global             into ~/.claude, for all projects
    install.py ... --only NAME...   only these (what they need is added)
    install.py ... --force          also replace files that differ from this library
    install.py --list               show what there is
"""
import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
NEEDS = {
    "app-blueprint": ["blueprint-inventory", "blueprint-ui-mocks", "blueprint-openspec"],
    "app-redesign": ["redesign-decisions", "redesign-setup"],
    "redesign-decisions": ["redesign-setup"],
    "redesign-setup": ["adr", "user-guide"],
    "pr-reviewer": ["pr-review"],
    "pr-review": ["pr-reviewer"],
}


def library():
    found = {p.stem: p for p in sorted((HERE / "agents").glob("*.md"))}
    found.update({p.name: p for p in sorted((HERE / "skills").iterdir()) if (p / "SKILL.md").is_file()})
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", type=lambda v: pathlib.Path(v).expanduser().resolve())
    ap.add_argument("--global", dest="everywhere", action="store_true")
    ap.add_argument("--only", nargs="+", metavar="NAME")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    parts = library()
    if args.list:
        for name, path in parts.items():
            needs = f" (with {', '.join(NEEDS[name])})" if name in NEEDS else ""
            print(f"{'agent' if path.is_file() else 'skill'}  {name}{needs}")
        return
    if bool(args.project) == args.everywhere:
        ap.error("give a project folder or --global")
    if args.project and not args.project.is_dir():
        ap.error(f"{args.project} is not a folder")

    wanted, queue = [], list(args.only or parts)
    while queue:
        name = queue.pop(0)
        if name not in parts:
            ap.error(f"there is no {name}; see --list")
        if name not in wanted:
            wanted.append(name)
            queue += NEEDS.get(name, [])

    target = (pathlib.Path.home() if args.everywhere else args.project) / ".claude"
    copied, differ = 0, []
    for name in wanted:
        source = parts[name]
        files = [source] if source.is_file() else [p for p in sorted(source.rglob("*")) if p.is_file()
                                                   and "__pycache__" not in p.parts and p.name != ".DS_Store"]
        for path in files:
            goal, data = target / path.relative_to(HERE), path.read_bytes()
            if goal.exists() and goal.read_bytes() == data:
                continue
            if goal.exists() and not args.force:
                differ.append(goal)
                continue
            goal.parent.mkdir(parents=True, exist_ok=True)
            goal.write_bytes(data)
            copied += 1
    print(f"{target}: {len(wanted)} parts, {copied} files written")
    if differ:
        print("Not replaced, because they differ from this library (use --force to replace them):")
        print("\n".join(f"  {p}" for p in differ))
        sys.exit(1)
    print("Start a new Claude Code session to use them.")


if __name__ == "__main__":
    main()
