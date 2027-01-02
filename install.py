#!/usr/bin/env python3
"""Install the agents and skills of this library.

    install.py PROJECT              into PROJECT/.claude
    install.py --global             into ~/.claude, for all projects
    install.py ... --for opencode   for OpenCode 2 instead: PROJECT/.opencode or ~/.config/opencode
    install.py ... --for both       for Claude Code and OpenCode
    install.py ... --only NAME...   only these (what they need is added)
    install.py ... --force          also replace files that differ from this library
    install.py --list               show what there is
"""
import argparse
import json
import pathlib
import re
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

# What OpenCode needs to know about an agent beyond the file for Claude Code. Agents that are not listed get OpenCode's usual permissions.
# The reviewer may run one shell command, which its guard always blocks: that is how it finds out whether the guard runs. Everything else in the shell is
# denied here, and allowed by the guard's plugin one command at a time.
PERMISSIONS = {
    "pr-reviewer": [
        ("*", "*", "deny"), ("read", "*", "allow"), ("read", "*.env", "deny"), ("read", "*.env.*", "deny"), ("read", "*.env.example", "allow"),
        ("glob", "*", "allow"), ("grep", "*", "allow"), ("skill", "*", "deny"), ("skill", "pr-review", "allow"),
        ("shell", "*", "deny"), ("shell", "git status --guard-check", "allow"),
    ],
}
PLUGINS = {"pr-reviewer": "pr-reviewer-guard.js"}


def split(text):
    _, head, body = text.split("---\n", 2)
    return head, body


def opencode_agent(name, text):
    """The same agent in OpenCode's format. Hooks become a plugin; skills cannot be loaded beforehand there, so the agent is told to."""
    head, body = split(text)
    skills = re.search(r"^skills:\n((?:  - .+\n)+)", head, re.M)
    lines = [re.search(r"^description: .+$", head, re.M).group(0), "mode: all"]
    if name in PERMISSIONS:
        lines += ["permissions:"] + [f"  - {{action: {json.dumps(a)}, resource: {json.dumps(r)}, effect: {e}}}" for a, r, e in PERMISSIONS[name]]
    note = ""
    if skills:
        names = ", ".join(f"`{s}`" for s in re.findall(r"- (\S+)", skills.group(1)))
        note = f"\nYour skills: {names}. Load each with the skill tool when its part of the work begins, before you do anything in that part.\n"
    return "---\n" + "\n".join(lines) + "\n---\n" + note + body


def opencode_skill(text):
    if "${CLAUDE_SKILL_DIR}" not in text:
        return text
    head, body = split(text)
    return (f"---\n{head}---\n\nIn this skill `${{CLAUDE_SKILL_DIR}}` stands for its base directory, which OpenCode names when it loads the skill. It is not a "
            f"variable: write the path itself into commands.\n{body}")


def files_for(tool, name, source):
    """(path below the target folder, content) for everything that belongs to one agent or skill."""
    if source.is_file():
        data = source.read_bytes()
        yield source.relative_to(HERE), opencode_agent(name, data.decode()).encode() if tool == "opencode" else data
        if tool == "opencode" and name in PLUGINS:
            yield pathlib.Path("plugins") / PLUGINS[name], (HERE / "opencode" / PLUGINS[name]).read_bytes()
        return
    for path in sorted(source.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
            data = path.read_bytes()
            if tool == "opencode" and path == source / "SKILL.md":
                data = opencode_skill(data.decode()).encode()
            yield path.relative_to(HERE), data


def library():
    found = {p.stem: p for p in sorted((HERE / "agents").glob("*.md"))}
    found.update({p.name: p for p in sorted((HERE / "skills").iterdir()) if (p / "SKILL.md").is_file()})
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", type=lambda v: pathlib.Path(v).expanduser().resolve())
    ap.add_argument("--global", dest="everywhere", action="store_true")
    ap.add_argument("--only", nargs="+", metavar="NAME")
    ap.add_argument("--for", dest="tool", choices=("claude", "opencode", "both"), default="claude")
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

    home, differ = pathlib.Path.home(), []
    for tool in ("claude", "opencode") if args.tool == "both" else (args.tool,):
        if args.everywhere:
            target = home / (".claude" if tool == "claude" else ".config/opencode")
        else:
            target = args.project / f".{tool}"
        copied = 0
        for path, data in (entry for name in wanted for entry in files_for(tool, name, parts[name])):
            goal = target / path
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
    print("Start a new " + {"claude": "Claude Code", "opencode": "OpenCode", "both": "Claude Code or OpenCode"}[args.tool] + " session to use them.")


if __name__ == "__main__":
    main()
