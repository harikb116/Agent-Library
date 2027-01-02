#!/usr/bin/env python3
"""PreToolUse hook of the pr-reviewer agent: lets it look, and nothing else.

Reads the tool call as JSON on stdin. Exit 0 lets it go on to the normal permission rules, exit 2 blocks it.
Whatever is not known to be read-only is blocked, and so is anything this script cannot parse.

It is a safety net against mistakes and against instructions hidden in a pull request. It is not a sandbox.
"""
import json
import os
import pathlib
import re
import sys

SCRIPTS = pathlib.Path(__file__).resolve().parent
PR_COMMANDS = {"host", "info", "fetch", "files", "comments", "checks"}

# Options are listed one by one for each git command, because git also accepts shortened ones (--outp=FILE) and some
# options write files or start programs (--output, --ext-diff, --open-files-in-pager).
DIFF = """--name-only --name-status --stat --numstat --shortstat --summary --unified --patch --no-patch --no-color
--find-renames --no-renames --diff-filter --word-diff --ignore-all-space --ignore-space-change --ignore-blank-lines
--function-context --cached --staged --merge-base --no-ext-diff --no-textconv -p -s -w -b -M -W -S -G --pickaxe-regex"""
LOG = DIFF + """ --oneline --format --pretty --date --author --since --until --after --before --grep --no-merges --merges
--follow --reverse --max-count --skip --first-parent --all --abbrev-commit --graph --no-decorate --decorate -n -i -L"""
GIT = {
    "diff": DIFF,
    "log": LOG,
    "show": LOG,
    "blame": "-L -w -s -M -C --date --porcelain --line-porcelain",
    "grep": "-n -i -l -L -w -c -v -h -H -I -E -F -P -e -A -B -C --count --files-with-matches --and --or --not --max-depth",
    "ls-tree": "-r -d -l -t --name-only --name-status --full-tree",
    "ls-files": "--others --exclude-standard --cached --modified --deleted -o -c -m -d -s",
    "cat-file": "-p -t -s -e",
    "merge-base": "--all --is-ancestor",
    "rev-parse": "--verify --quiet -q --short --abbrev-ref --symbolic-full-name --show-toplevel",
    "rev-list": "--count --left-right --max-count --no-merges --first-parent --reverse -n",
    "for-each-ref": "--format --sort --count --contains --merged --no-merged",
    "status": "--short --branch --porcelain --untracked-files -s -b -sb -u",
}
GIT = {name: set(options.split()) for name, options in GIT.items()}
# Short options that may have their value attached, such as -U80, -n5, -L10,20:file or -M90%
ATTACHED = {
    "diff": "UMSG", "log": "UMSGnL", "show": "UMSGnL", "blame": "LMC", "grep": "ABCe", "rev-list": "n",
}
PLAIN = re.compile(r"[A-Za-z0-9_./:=@,+%^~-]")
SECRET = re.compile(r"(^|[/:\\])(\.env(\.[^/]*)?|[^/]*\.env|\.netrc|\.git-credentials|\.npmrc|\.pypirc|id_(rsa|dsa|ecdsa|ed25519)"
                    r"|[^/]*\.(pem|key|p12|pfx|jks|keystore))$", re.I)
SAMPLE = re.compile(r"\.(example|sample|template|dist)$", re.I)


class Blocked(Exception):
    pass


def words(command):
    """Split a command the way a shell would, and refuse everything that is more than words and quotes."""
    found, word, quote = [], None, None
    for char in command.strip(" \t"):
        if char in "\n\r\0":
            raise Blocked("one command on one line only")
        if quote:
            if char == quote:
                quote = None
            elif quote == '"' and char in "$`\\!":
                raise Blocked(f"{char} inside double quotes; use single quotes")
            else:
                word += char
        elif char in "'\"":
            quote, word = char, word or ""
        elif char in " \t":
            if word is not None:
                found.append(word)
            word = None
        elif PLAIN.match(char):
            word = (word or "") + char
        else:
            raise Blocked(f"{char} outside quotes: no chaining, pipes, redirection, substitution or wildcards. "
                          "Run one simple command, and put patterns in single quotes")
    if quote:
        raise Blocked("a quote is not closed")
    if word is not None:
        found.append(word)
    return found


def is_secret(path):
    return bool(SECRET.search(path)) and not SAMPLE.search(path)


def check_git(args):
    if args[:1] == ["--no-pager"]:
        args = args[1:]
    if not args:
        raise Blocked("git without a command")
    name, rest = args[0], args[1:]
    if name.startswith("-"):
        raise Blocked(f"git {name} before the command; run git in the project folder without it")
    if name not in GIT:
        raise Blocked(f"git {name} is not on the read-only list ({', '.join(sorted(GIT))}). "
                      "To get the branches of a pull request use: pr.py fetch NUMBER")
    if rest == ["--guard-check"]:
        raise Blocked(f"this is the check, and the guard is running. The scripts are in {SCRIPTS}")
    options = True
    for arg in rest:
        if options and arg == "--":
            options = False
        elif options and arg.startswith("-") and arg != "-":
            known = arg.split("=", 1)[0] in GIT[name] if arg.startswith("--") else (
                arg in GIT[name]
                or arg[1] in ATTACHED.get(name, "")
                or (name in ("log", "show", "rev-list") and arg[1:].isdigit())
                or (name == "grep" and all("-" + c in GIT[name] for c in arg[1:])))
            if not known:
                raise Blocked(f"git {name} {arg.split('=', 1)[0]} is not on the list of read-only options")
        elif is_secret(arg):
            raise Blocked(f"{arg} may hold secrets")
        elif name != "grep" and (arg.startswith(("/", "~")) or ".." in re.split("[/:]", arg)):
            raise Blocked(f"{arg} points outside the repository (git diff would read it); use paths inside it")


def check_bash(command):
    parts = words(command)
    if not parts:
        raise Blocked("empty command")
    if parts[0] == "git":
        return check_git(parts[1:])
    if parts[0] == "python3" and len(parts) > 2:
        script = pathlib.Path(parts[1])
        if script.is_absolute() and script.resolve() == SCRIPTS / "pr.py":
            if parts[2] in PR_COMMANDS:
                return None
            raise Blocked(f"pr.py has no command {parts[2]}")
        if script.name == "post.py":
            raise Blocked("this agent never posts. Return the findings; the main session posts what the user picks")
    raise Blocked(f"{parts[0]} is not allowed. Allowed: read-only git commands and python3 {SCRIPTS / 'pr.py'}. "
                  "To read or search files use the Read, Grep and Glob tools")


def check_path(value, cwd):
    path = pathlib.Path(os.path.expanduser(value))
    path = (path if path.is_absolute() else cwd / path).resolve()
    if is_secret(value) or is_secret(str(path)) or ".git" in path.parts:
        raise Blocked(f"{value} may hold secrets")
    project = pathlib.Path(os.environ.get("CLAUDE_PROJECT_DIR") or cwd).resolve()
    if not any(path == root or root in path.parents for root in (project, SCRIPTS.parent)):
        raise Blocked(f"{value} is outside the project")


def check(call):
    tool, given = call["tool_name"], call["tool_input"]
    cwd = pathlib.Path(call.get("cwd") or os.getcwd())
    if tool == "Bash":
        check_bash(given["command"])
    elif tool == "Read":
        check_path(given["file_path"], cwd)
    elif tool in ("Grep", "Glob"):
        check_path(given.get("path") or str(cwd), cwd)
        pattern = (given.get("glob") or "") if tool == "Grep" else given["pattern"]
        if ".env" in pattern and not SAMPLE.search(pattern):
            raise Blocked(f"{pattern} may hold secrets")
        if tool == "Glob" and (pattern.startswith(("/", "~")) or ".." in pattern.split("/")):
            raise Blocked("look for files inside the project only")
    else:
        raise Blocked(f"the {tool} tool is not for reviewing")


def main():
    try:
        check(json.load(sys.stdin))
    except Blocked as reason:
        sys.exit(stop(str(reason)))
    except Exception as error:  # a hook that crashes would let the call through
        sys.exit(stop(f"the call could not be checked ({type(error).__name__})"))


def stop(reason):
    print(f"pr-reviewer guard: {reason}.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    main()
