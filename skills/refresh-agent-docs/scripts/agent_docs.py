#!/usr/bin/env python3
"""Find the documents that steer coding agents in a repository, and what they name that is not there.

    agent_docs.py list               the documents, when each last changed, and how much its folder changed since
    agent_docs.py check [DOC ...]    paths, links, imports, npm scripts and make targets that do not exist

check covers all listed documents, or only the ones given. It exits with 1 if it found something. Its results are
candidates: a document may name a file on purpose that is not there. --unclear also shows what it could not judge.
Run it in the repository, or add --project PATH. It changes nothing.
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

DOCS = re.compile(r"""(^|/)(AGENTS(\.override)?\.md|CLAUDE(\.local)?\.md|GEMINI\.md|CONVENTIONS\.md|\.cursorrules|\.windsurfrules|\.clinerules
    |\.github/copilot-instructions\.md|\.github/instructions/.+\.md|\.cursor/rules/.+\.mdc?|\.clinerules/.+\.md|\.claude/rules/.+\.md
    |openspec/config\.ya?ml|openspec/project\.md)$""", re.X)
MANIFESTS = {"package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml", "pom.xml", "build.gradle", "build.gradle.kts",
             "Gemfile", "composer.json", "pubspec.yaml", "Package.swift", "mix.exs", "setup.py", "Makefile"}
SKIP = {".git", "node_modules", ".venv", "venv", "vendor", "dist", "build", "target", "__pycache__", "Pods"}
EXTENSIONS = set("""md mdx mdc txt rst json jsonc yaml yml toml ini cfg conf xml html css scss sass less js jsx mjs cjs ts tsx mts cts vue svelte
    py pyi ipynb rb go rs java kt kts swift m c h cc cpp hpp cs php ex exs scala sql prisma graphql proto sh bash zsh ps1 tf lock gradle
    properties csv svg png env dockerfile""".split())
PATH = re.compile(r"(?:\.{1,2}/)*[\w.@+()\[\]-]+(?:/[\w.@+()\[\]-]+)*/?")
NPM_OWN = {"install", "i", "ci", "add", "remove", "exec", "dlx", "create", "init", "update", "upgrade", "publish", "audit", "outdated", "link",
           "why", "config", "cache", "version", "pack", "login", "ls", "list", "info", "global", "workspace", "workspaces", "import", "up", "set",
           "test", "start", "x", "pm", "build"}


def git(root, *args):
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.stdout if done.returncode == 0 else None


class Repo:
    def __init__(self, start):
        top = git(start, "rev-parse", "--show-toplevel")
        self.git = top is not None
        self.root = pathlib.Path(top.strip() if top else start).resolve()
        listed = git(self.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard") if self.git else None
        if listed is not None:
            names = listed.split("\0")
        else:
            names = []
            for folder, inside, files in os.walk(self.root):
                inside[:] = [d for d in inside if d not in SKIP]
                names += [(pathlib.Path(folder) / f).relative_to(self.root).as_posix() for f in files]
        self.files = sorted({n for n in names if n and os.path.lexists(self.root / n) and "node_modules" not in n.split("/")})
        self.folders = {str(p) for n in self.files for p in pathlib.PurePosixPath(n).parents}
        # Documents often give paths as seen from an app folder or its src/, so those count as places to start from.
        apps = {str(pathlib.PurePosixPath(n).parent) for n in self.files if n.rsplit("/", 1)[-1] in MANIFESTS}
        apps |= {f for f in self.folders if "/" not in f and not f.startswith(".")}
        self.apps = sorted(apps | {f"{a}/src" for a in apps if f"{a}/src" in self.folders})
        self.names = {}
        for n in self.files:
            self.names.setdefault(n.rsplit("/", 1)[-1], []).append(n)

    def elsewhere(self, target):
        """A file or folder that ends like the target, such as app/src/x.py for src/x.py."""
        tail = "/" + re.sub(r"^(\.{1,2}/)+", "", target).rstrip("/")
        return next((n for n in (*self.files, *sorted(self.folders)) if n.endswith(tail)), None)

    def documents(self):
        """Agent documents, and the Markdown files in this repository that those link to or import."""
        found = {n: "agent document" for n in self.files if DOCS.search(n)}
        for name in list(found):
            path = self.root / name
            if path.is_symlink():
                found[name] = f"link to {os.readlink(path)}"
                continue
            for _, kind, target in references(read(path), name):
                if kind in ("link", "import") and target.endswith(".md"):
                    other = self.resolve(target, name)
                    if other and other not in found:
                        found[other] = f"linked from {name}"
        return found

    def resolve(self, target, doc, strict=False):
        """The file or folder that a document means, as a path from the root, or None."""
        here = pathlib.PurePosixPath(doc).parent
        places = [here] if strict else [here, *here.parents, *map(pathlib.PurePosixPath, self.apps)]
        for place in places:
            full = os.path.normpath(self.root / place / target)
            if (full == str(self.root) or full.startswith(str(self.root) + os.sep)) and os.path.exists(full):
                return pathlib.Path(full).relative_to(self.root).as_posix()
        return None


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        sys.exit(f"cannot read {path}: {error.strerror}")


def references(text, name):
    """(line number, kind, target) for everything in a document that can be looked up."""
    fence, yaml = None, name.endswith((".yaml", ".yml"))
    for number, line in enumerate(text.splitlines(), 1):
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if mark and (fence is None or mark.group(1).startswith(fence)):
            fence = None if fence else mark.group(1)
            continue
        code = [line] if fence else re.findall(r"`([^`]+)`", line)
        for part in code:
            # "--prefix web" and "-w web" run a script elsewhere, and cannot be judged from here.
            for tool, script in re.findall(r"\b(npm run|pnpm run|yarn run|bun run|pnpm|yarn)\s+([a-z][\w:.-]*)", part):
                if tool.endswith("run") or script not in NPM_OWN:
                    yield number, "script", script
            for target in re.findall(r"(?:^|&&|;|\$)\s*make\s+([a-zA-Z][\w.-]*)(?![\w.=-])", part):
                yield number, "make", target
        if fence:
            continue  # the rest of a code block is an example or a drawing more often than a claim
        for target in re.findall(r"\]\(<?([^)>\s]+)>?(?:\s+\"[^\"]*\")?\)", line):
            if not re.match(r"[a-z][a-z0-9+.-]*:|#|//", target, re.I):
                yield number, "link", target.split("#")[0].split("?")[0]
        for part in code:
            yield from ((number, "path", p) for p in [part.strip()] if PATH.fullmatch(re.sub(r":\d+(-\d+)?$", "", p)))
        bare = re.sub(r"`[^`]*`|\]\([^)]*\)", " ", line)
        for target in re.findall(r"(?:^|\s)@((?:~/|\.{0,2}/)?[\w./-]+\.\w+)", bare):
            yield number, "import", target
        if yaml:
            for target in re.findall(r"(?<![\w./:@-])((?:[\w.-]+/)+[\w.-]*)", bare):
                yield number, "path", target.rstrip(".") if not target.endswith("/") else target


def scripts_near(repo, doc):
    """npm scripts from every package.json that the document could be about: above it, or anywhere below."""
    return near(repo, doc, "package.json", lambda text: set((json.loads(text).get("scripts") or {})))


def targets_near(repo, doc):
    return near(repo, doc, "Makefile", lambda text: set(re.findall(r"^([\w.-]+)\s*:(?!=)", text, re.M))
                | {t for row in re.findall(r"^\.PHONY\s*:(.*)", text, re.M) for t in row.split()})


def near(repo, doc, name, parse):
    here, found, seen = pathlib.PurePosixPath(doc).parent, set(), False
    for path in repo.names.get(name, []):
        folder = pathlib.PurePosixPath(path).parent
        if folder == here or folder in here.parents or here in folder.parents:
            try:
                found |= parse(read(repo.root / path))
                seen = True
            except (ValueError, AttributeError):
                return None
    return found if seen else None


def judge(repo, doc, kind, target):
    """None if all is well, else ("missing" or "unclear", explanation)."""
    if kind in ("script", "make"):
        known = (scripts_near if kind == "script" else targets_near)(repo, doc)
        where = "package.json" if kind == "script" else "Makefile"
        if known is None:
            return "unclear", f"no readable {where} near the document"
        return None if target in known else ("missing", f"not in any {where} near the document")
    target = re.sub(r":\d+(-\d+)?$", "", target)
    if not target or target.startswith(("/", "~")) or re.search(r"(^|/)\.env", target):
        return None  # a web address, a place outside the repository, or a file that is private on purpose
    if repo.resolve(target, doc, strict=kind in ("link", "import")):
        return None
    if kind == "link" and repo.resolve(target, doc):
        return "missing", f"the link must start from the document's folder; the file is {repo.resolve(target, doc)}"
    last = target.rstrip("/").rsplit("/", 1)[-1]
    elsewhere = repo.names.get(last, [])
    if kind == "path":
        first, ending = target.lstrip("./").split("/")[0], last.rsplit(".", 1)[-1].lower() if "." in last[1:] else ""
        if "/" not in target:
            if ending not in EXTENSIONS or elsewhere:
                return None  # a bare name such as `user.name`, or a file that exists somewhere
            return "unclear", "no file has this name"
        if repo.elsewhere(target):
            return "unclear", f"exists, but from another folder: {repo.elsewhere(target)}"
        if not (target.endswith("/") or ending in EXTENSIONS or first in repo.folders):
            return "unclear", "may not be a path"
    if repo.git and git(repo.root, "check-ignore", "-q", "--", os.path.normpath(target)) is not None and not target.startswith(".."):
        return "unclear", "git ignores it, so it may be made by a build"
    hint = f"; same name: {', '.join(elsewhere[:3])}" if elsewhere and last not in ("index.ts", "index.js", "__init__.py", "README.md") else ""
    return "missing", f"does not exist{hint}"


def command_list(repo, _args):
    found = repo.documents()
    if not found:
        print("No agent documents here.")
    for name, why in sorted(found.items()):
        note = ""
        if repo.git:
            last = (git(repo.root, "log", "-1", "--format=%h %cs", "--", name) or "").split()
            if last:
                folder = str(pathlib.PurePosixPath(name).parent)
                since = git(repo.root, "rev-list", "--count", f"{last[0]}..HEAD", "--", folder) or "?"
                note = f", last changed {last[1]} ({last[0]}), {since.strip()} commits in {'the repository' if folder == '.' else folder + '/'} since"
            else:
                note = ", not committed yet"
            if last and git(repo.root, "status", "--porcelain", "--", name):
                note += ", has uncommitted edits"
        print(f"{name}: {why}{note}")


def command_check(repo, args):
    if args.docs:
        names = []
        for given in args.docs:
            path = next((p for p in (pathlib.Path(given), repo.root / given) if p.is_file()), None)
            if not path or repo.root not in path.resolve().parents:
                sys.exit(f"{given} is not a file in {repo.root}")
            names.append(path.resolve().relative_to(repo.root).as_posix())
    else:
        names = [n for n, why in sorted(repo.documents().items()) if not why.startswith("link to")]
    missing = unclear = 0
    for name in names:
        seen = set()
        for number, kind, target in references(read(repo.root / name), name):
            verdict = judge(repo, name, kind, target)
            if not verdict or (number, target) in seen:
                continue
            seen.add((number, target))
            missing += verdict[0] == "missing"
            unclear += verdict[0] == "unclear"
            if verdict[0] == "missing" or args.unclear:
                label = {"script": "npm script ", "make": "make target "}.get(kind, "")
                print(f"{name}:{number}: {verdict[0]}: {label}{target} ({verdict[1]})")
    print(f"{len(names)} documents: {missing} missing, {unclear} unclear" + (" (--unclear shows them)" if unclear and not args.unclear else ""))
    sys.exit(bool(missing))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True, metavar="command")
    for name, command in (("list", command_list), ("check", command_check)):
        p = sub.add_parser(name)
        p.add_argument("--project", type=pathlib.Path, default=pathlib.Path.cwd())
        p.set_defaults(run=command)
        if name == "check":
            p.add_argument("docs", nargs="*", metavar="DOC")
            p.add_argument("--unclear", action="store_true")
    args = ap.parse_args()
    project = args.project.expanduser().resolve()
    if not project.is_dir():
        sys.exit(f"{project} is not a folder")
    args.run(Repo(project), args)


if __name__ == "__main__":
    main()
